# Base Spot overflow implementation plan

Goal: optional fixed baseline and KEDA Spot overflow, sharing application configuration.

Approved design: preserve baseline resource identity and selectors; reuse the Deployment renderer;
change the Spot instance selector and broaden Service to common labels. Keep PDB baseline-only.
Work remains local, uncommitted and unpushed per user instruction.

- [x] Extract Deployment renderer and add opt-in orchestration and validation.
- [x] Add baseline PDB floor, Spot ScaledObject and optional Linkerd PodMonitor.
- [x] Provide a generic shared-chart example without customer configuration.
- [x] Verify disabled render equivalence, selectors, shared settings, scaling and invalid combinations.
- [x] Document Argo replica ownership and non-pruning handoff.
