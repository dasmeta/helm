# Shared base chart: On-Demand baseline and Spot overflow

Render the complete environment values file with release name `example-service`:

```sh
helm template example-service charts/base --namespace dev \
  -f examples/base/availability/values.dev.yaml
python3 tests/base/availability_test.py
```

This generic example demonstrates the shared chart interface. Adapt the image,
ports, probes, node pool labels and Prometheus address to your environment.
Use your normal application settings and secret references in the same values file.

The feature is enabled by `availability.spotOverflow.enabled`. Baseline replicas
come from `availability.onDemand.replicas`; Spot starts at zero, with KEDA managing
its configured min/max thereafter. Disable the old `autoscaling` and rollout
controllers. KEDA and Prometheus Operator CRDs/controllers must already exist.
The chart does not install these controllers or create node pools.

Both Deployments use the existing application renderer, ServiceAccount, ConfigMap
and secret references. Baseline name and selector remain unchanged; Spot uses
`<fullname>-spot` (suffix preserved for long names) and a different
`app.kubernetes.io/instance`. The existing selector must contain that instance
label, either through normal chart labels or existing `matchLabels`. The Service
retains its name and selects the other common labels. Ensure these labels identify
only this service within the namespace. Kubernetes routes to Ready endpoints by
default; maintain readiness probes. The PDB floor and selector protect only the
baseline. An explicit PDB selector must include the baseline instance label.

Built-in spread rules select each group independently; partial `spread` settings
retain the chart defaults. Explicit topology selectors remain caller-supplied.

Scheduling overrides (`nodeSelector`, `tolerations`, `affinity`, `spread`,
`topologySpreadConstraints`) can be set separately under each group. Spot clears
baseline affinity/spread by default and requires the Spot capacity label.
The baseline requires `karpenter.sh/capacity-type: on-demand`; its default
selector enforces that restriction even without a dedicated pool. Custom
On-Demand pool selectors must retain this capacity label. Nodes must carry
the corresponding Karpenter capacity labels. The
example retains `critical-on-demand`, zone spread, and hostname anti-affinity for
the baseline, and `cpu-intensive` plus its toleration for Spot.

## Metrics

The optional `availability.spotOverflow.podMonitor` scrapes Linkerd's injected
`linkerd-admin` port and retains inbound `request_total` for application port 8080.
Prometheus must discover this PodMonitor (set its `labels` for your installation's
selector). Linkerd injection must be active. The example preserves the tested job
name `dev/example-service-traffic`; changing namespace or monitor name requires
updating the query. Confirm the actual `job` label in your Prometheus installation.

The query measures both groups' request rate, subtracts the baseline allowance
of 5 requests/s, and clamps at zero. It uses baseline scrape health to remain
available at zero Spot replicas. The `or 0 * ...` branch represents a healthy
scrape with no request series, while the final health guard refuses to interpret
loss of baseline scraping as zero traffic. `ignoreNullValues=false` surfaces
missing telemetry as a scaler error. Do not replace this with a Spot-only signal.

Dev thresholds are deliberately low: threshold 15, activation 0, polling 15s,
cooldown 120s. KEDA uses AverageValue to distribute excess traffic among Spot
replicas. Tune these for authenticated production traffic. Cooldown governs return
to zero; HPA behavior also affects scaling above zero. To reuse an existing metric,
set `podMonitor.enabled=false` and supply your Prometheus `serverAddress`, `query`,
`threshold`, and `activationThreshold`. The query must return one value and remain
observable while Spot is zero.

## Argo CD ownership and handoff

Perform this as staged GitOps changes after publishing a reviewed chart version.
Upgrade testing must cover changes since your installed chart version.

1. Record live names, immutable Deployment selectors, PDB selector, resource UIDs,
   Argo tracking annotations, and the current manifests for rollback. Render the
   new chart with the same release name and namespace and compare selectors to
   live resources before syncing. The generic example uses
   instances `example-service` and `example-service-spot`. Preserve your own live selectors.
2. Suspend automated sync, self-heal and pruning for both Applications
   and their parent app(s) before changing resource ownership. Remove the old
   baseline HPA explicitly through a reviewed GitOps step while keeping the
   baseline at two replicas; otherwise it remains a competing replica owner.
3. Orphan resources from the old Spot Application: remove its resource deletion
   finalizer before deleting its Application object, or use Argo's non-cascading
   Application deletion. Ensure a parent app cannot recreate it. Never delete it
   with `resources-finalizer.argocd.argoproj.io` still attached. Keep the Spot
   Deployment and existing ScaledObject running during this handoff.
4. Update the baseline Application to the new chart and the single consolidated
   values file. Stop rendering any separately managed raw monitoring manifests and
   ScaledObject; the chart now owns both. Keep the PodMonitor and ScaledObject
   names from this example to adopt them. Resolve any existing Argo tracking
   metadata so the surviving Application owns the resources; do not allow two
   Applications to sync the same objects. Sync with pruning disabled. Inspect
   the diff first: no Deployment replacement, Service deletion, or secret deletion
   should be required. Do not use Force/Replace sync options.
5. Verify baseline readiness, Service endpoints for both groups under load, KEDA
   activity, scale-out and return to zero, and baseline-only PDB protection.
   Confirm resource UIDs stayed the same and the old HPA is gone. Only then restore
   automated sync/self-heal and pruning on the surviving app and its parent(s).
   Remove obsolete values/raw manifests after adoption is confirmed.

The surviving Application must ignore only Spot replica drift and respect that
ignore during sync:

```yaml
spec:
  ignoreDifferences:
    - group: apps
      kind: Deployment
      name: example-service-spot
      namespace: dev
      jsonPointers:
        - /spec/replicas
  syncPolicy:
    syncOptions:
      - RespectIgnoreDifferences=true
```

On initial creation Helm specifies zero; for an existing Deployment Argo preserves
KEDA's count. Keep baseline replicas managed by GitOps. For rollback, pause sync
and pruning again, orphan the adopted Spot resources before restoring their old
Application, restore the saved chart/values/manifests and replica ignore rule,
and verify single ownership before enabling automation. Do not simply disable
the feature with pruning enabled: that would prune the Spot Deployment/scaler.
