# ADR 0001: Admission control with Kyverno CEL policies and Pod Security Admission

## Status

Accepted

## Context

CI checks only protect what goes through CI. Anyone with cluster access can still create a pod by hand, with any image and any settings. The cluster itself must refuse what the pipeline would have refused.

Kyverno 1.20 deprecates its historical `ClusterPolicy` format in favour of CEL-based policy types (`ValidatingPolicy`, `ImageValidatingPolicy`), which use the same expression language as native Kubernetes `ValidatingAdmissionPolicy`.

## Decision

- Two Kyverno policies, written in CEL:
  - `hardened-pods` validates the pod specification;
  - `require-signed-images` verifies the Sigstore signature of every image from this registry.
- Both deny (they do not just audit), and skip only the system namespaces.
- The application namespace also enforces the native `restricted` Pod Security Standard, so a Kyverno outage does not remove every control.
- Policies are tested offline with `kyverno test` on every commit, with one compliant pod and one pod per rule it must break.

## Consequences

- A policy change that stops refusing a bad pod, or starts refusing a good one, fails the pipeline before it reaches a cluster.
- CEL policies are close to native admission policies, so moving to built-in Kubernetes features later is straightforward.
- Kyverno is in the request path: if it is down, pods in matched namespaces cannot be created (`failurePolicy: Fail` on the signature policy). This is the safe default for a security control, and it needs Kyverno to run with several replicas in production.
