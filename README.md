# DevSecOps Pipeline

A CI/CD pipeline where security is a set of gates, not a report: every stage can stop the release. It ends with a real deployment to an ephemeral Kubernetes cluster where admission control only accepts hardened pods running images signed by this pipeline.

Everything runs in GitHub Actions. No cloud account is needed, and every run leaves its evidence in the workflow logs: scan results, the SBOM, the signature verification and the admission tests.

> Personal lab. The application is a deliberately small JSON API; the subject is the pipeline around it.

## Pipeline

```mermaid
flowchart LR
    subgraph Checks [Parallel checks]
        secrets[Secrets<br/>Gitleaks]
        sast[SAST<br/>Semgrep, Bandit]
        sca[Dependencies<br/>pip-audit]
        config[Config<br/>Checkov, Kyverno tests]
        test[Unit tests]
    end

    Checks --> build[Build image]
    build --> trivy[Trivy gate<br/>HIGH/CRITICAL]
    trivy --> sbom[SBOM<br/>Syft, SPDX]
    sbom --> sign[Keyless signing<br/>cosign + Sigstore]
    sign --> dast[DAST<br/>OWASP ZAP]
    dast --> deploy[Deploy to kind]

    subgraph Cluster [Ephemeral kind cluster]
        deploy --> kyverno{Kyverno admission}
        kyverno -->|signed + hardened| ok[Pods running]
        kyverno -->|unsigned or insecure| no[Refused]
    end
```

| Stage | Tools | Blocks the release when |
|---|---|---|
| Secrets | Gitleaks, full Git history | a secret is found in any commit |
| SAST | Semgrep (Python and Flask rules), Bandit | a code finding is reported |
| Dependencies | pip-audit | a dependency has a known vulnerability |
| Configuration | Checkov (Kubernetes, Dockerfile), `kyverno test` | a manifest is insecure, or a policy does not accept and refuse what it should |
| Tests | unittest | a test fails, including the security header tests |
| Image | Docker Buildx, Trivy | the image has a fixable HIGH or CRITICAL vulnerability |
| Supply chain | Syft, cosign (keyless), Sigstore | signing or verification fails |
| DAST | OWASP ZAP baseline | a header rule marked FAIL in `.zap/rules.tsv` is broken |
| Deploy | kind, Kyverno, Pod Security Admission | the signature is invalid, the rollout fails, or an admission test does not behave as expected |

Pull requests run the checks, the build and the Trivy gate. Pushes to `main` also push, sign, scan with ZAP and deploy.

## What the deployment proves

On every push to `main`, the `deploy` job:

1. creates a kind cluster and installs Kyverno;
2. applies two admission policies:
   - [`hardened-pods`](policies/hardened-pods.yaml): image pinned by digest and from this registry, non-root, no privilege escalation, read-only root filesystem, all capabilities dropped, resource requests and limits;
   - [`require-signed-images`](policies/require-signed-images.yaml): the image must carry a keyless signature made by this workflow on `main`;
3. verifies the signature and the SBOM attestation with cosign;
4. deploys the image by digest, in a namespace that also enforces the `restricted` Pod Security Standard, behind a default-deny NetworkPolicy;
5. runs a smoke test;
6. **tries to break the rules and expects to be refused**: a root `nginx:latest` pod, then a fully hardened pod running an *unsigned copy of the same image*. If either is accepted, the pipeline fails.

## Repository layout

```
app/                    Flask API, tests, multi-stage Dockerfile (non-root)
k8s/                    Namespace (PSA restricted), Deployment, Service, NetworkPolicies, Kustomization
policies/               Kyverno admission policies (CEL)
policies/tests/         kyverno test cases: one compliant pod, one pod per broken rule
.zap/rules.tsv          ZAP rules that fail the pipeline
.github/workflows/      the pipeline
docs/adr/               design decisions
```

## Run it locally

```bash
# Application tests
pip install -r app/requirements.txt && (cd app && python -m unittest -v)

# Policy tests (Kyverno CLI)
kyverno test policies/tests

# Image
docker build -t devsecops-pipeline app && docker run --rm -p 8080:8080 devsecops-pipeline
curl -i "localhost:8080/api/hash?text=hello"
```

## Design decisions

- [ADR 0001: Admission control with Kyverno CEL policies and Pod Security Admission](docs/adr/0001-admission-control.md)
- [ADR 0002: Keyless signing with Sigstore](docs/adr/0002-keyless-signing.md)
- [ADR 0003: Deployment tests in an ephemeral kind cluster](docs/adr/0003-ephemeral-cluster.md)

## Known limits

- The kind cluster lives for the duration of the job: it proves the controls work, it is not an environment.
- ZAP runs a passive baseline scan. An authenticated active scan would be the next step for a real application.
- Keyless signatures are recorded in the public Sigstore transparency log, which reveals the repository and workflow names.
