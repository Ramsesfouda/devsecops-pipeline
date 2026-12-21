# ADR 0003: Deployment tests in an ephemeral kind cluster

## Status

Accepted

## Context

Admission policies and deployment manifests can only be fully tested against a real API server. A permanent cluster costs money and drifts over time.

## Decision

Every push to `main` creates a kind cluster inside the GitHub Actions runner, installs a pinned Kyverno release, applies the policies, deploys the signed image and runs positive and negative admission tests. The cluster is destroyed with the runner.

## Consequences

- The whole deployment path is tested on every change, at no cost, from a clean state every time.
- The tests prove behaviour (what is accepted and what is refused), not just syntax.
- kind is not a production cluster: no load balancer, no cloud IAM, single node. Infrastructure concerns are covered in a separate project.
