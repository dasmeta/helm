# Local verification — 2026-12-07

Initial verification: Helm v4.1.3; Python unittest with PyYAML. No cluster or GitOps mutations.

- `python3 tests/base/availability_test.py`: 4 tests PASS, including six rejected configurations.
- `helm template example-service charts/base -n dev -f examples/base/availability/values.dev.yaml`: PASS.
  Two Deployments (`example-service`: 2 replicas, `example-service-spot`: 0),
  one Service, one Ingress, one baseline PDB, one PodMonitor and one ScaledObject.
  ScaledObject targets only `example-service-spot`, min 0/max 3, polling 15/cooldown 120.
- Disabled semantic comparison against the chart copied before edits: PASS for
  defaults, fixed replicaCount=2, autoscaling minReplicas=2, and an existing
  service configuration. Compared parsed complete YAML documents,
  including selectors, names, config references and budgets.
- `helm lint charts/base -f examples/base/availability/values.dev.yaml --set ingress.enabled=false`: PASS.
- Full example lint: FAIL on a pre-existing `templates/ingress.yaml` document
  separator issue, also reproduced using the original chart. Full `helm template`
  succeeds, and its parsed output contains one Ingress. Left unchanged to keep
  disabled-release behavior stable.
- `git diff --check`: PASS.

Render checks establish resource structure, not live KEDA/Prometheus behavior.
No traffic exercise or cluster validation was performed.

## Review fixes

- Helm 3.15.2 (CI version): all 5 availability tests PASS.
- New spread regression failed before the fix and passes after it: both groups
  retain maxSkew/whenUnsatisfiable defaults and select their own pods.
- Default chart lint and example lint with Ingress disabled: PASS.
- Disabled semantic comparison: defaults, static replicas and autoscaling PASS
  against the pre-feature chart, normalizing chart-version metadata for 0.8.0.
- CI now explicitly installs PyYAML and runs the availability contract tests.
  The updated CI job itself has not been run remotely.

## Baseline capacity review fix

- Helm 3.15.2: all 6 render tests pass, including baseline On-Demand scheduling
  and rejection of an explicit Spot baseline selector.
- Both new regression cases failed before the fix.
- Default chart lint and example lint with Ingress disabled pass.
- Live node scheduling remains unverified.
