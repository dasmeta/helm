## Introduction

This chart provides a base template helpers which can be used to develop new charts using [Helm](https://helm.sh) package manager.

## Prerequisites

- Kubernetes 1.18+
- Helm 3.7.1

### commands
```bash
# minimal setup
helm repo add dasmeta https://dasmeta.github.io/helm # adds dasmeta helm chart into helm repos list
helm upgrade --install -n default my-test-app dasmeta/base --version 0.3.11 -f ./my-test-app.values.yaml # create/change helm release, you have to have ./my-test-app.values.yaml created, check examples to know how to create/configure it

# to get diff and debug check what will be created/changed on apply
helm plugin install https://github.com/databus23/helm-diff # to install helm diff plugin
helm diff upgrade --install -n default my-test-app dasmeta/base --version 0.3.11 -f ./my-test-app.values.yaml # shows diff of what will be create/changed

# for case you have the chart as dependency
helm dependency update # in case you added `dasmeta/base` in helm chart Chart.yaml as dependency this command will pull/update dependency
helm upgrade --install my-app . # allows to run current directory helm chart
```

### The default values and related description/examples can be found in [./values.yaml](./values.yaml) file

### Key values

| Key | Description | Default / Example |
| --- | ----------- | ----------------- |
| `image.repository` | Main container image repository | set per app |
| `image.tag` | Image tag. Ignored when `image.digest` is set. Falls back to `Chart.appVersion` when empty | set per app |
| `image.digest` | Optional image digest. When non-empty, the main container is `repository@digest` and this takes precedence over `image.tag` | `""` |
| `initContainers[].image.digest` | Optional digest for one init container. When non-empty, that init container is `repository@digest` and this takes precedence over its `image.tag`. An empty or omitted digest keeps `repository:tag` | unset |
| `initContainers[].securityContext` | Optional Kubernetes container security context, rendered as supplied for each init container. Also supported in single-object format. Omitted, empty or null values omit the field; the main container's context is not copied | unset |
| `initContainers[].secrets` | Env vars for one init container. `{ENV: {from, key}}` reads a named Kubernetes Secret. With `secretsDefaultEngine: ExternalSecrets`, `ENV: KEY` or `KEY` reads KEY from the release's own ExternalSecret-managed Secret (the one the main container uses); keys not in top-level `secrets` are added to the ExternalSecret | unset |
| `job.secrets` | Env vars for the Job. `{ENV: {from, key}}` reads a named Kubernetes Secret. With `secretsDefaultEngine: ExternalSecrets`, `ENV: KEY` or `KEY` reads KEY through a separate ExternalSecret `<job name>-job-secrets` (a hook one weight before the Job when the Job is a hook) | unset |
| `optionalSecrets` | With `secretsDefaultEngine: ExternalSecrets`, keys that may be absent from the remote secret. Adds `dataFrom.extract` so a missing key does not fail the sync; `secrets` keys stay required | `[]` |
| `containerPort` | Main container port | set per app |
| `service.enabled` | Create Service | `true` |
| `service.type` | Service type | `ClusterIP` |
| `service.sessionAffinity` | Service session affinity (`None` or `ClientIP`) | unset / no affinity |
| `service.sessionAffinityConfig` | Optional `sessionAffinityConfig` (e.g. ClientIP timeout) | `{}` |
| `ingress.enabled` | Enable Ingress | `false` |
| `config` | Env vars for main container (map) | example in values.yaml |
| `externalSecretsApiVersion` | API version of the generated `ExternalSecret`. Set to `external-secrets.io/v1beta1` if the cluster's external secret operator does not serve `v1` | `external-secrets.io/v1` |
| `gatewayApi.enabled` | Enable Gateway API (subchart) | `false` |
| `pdb.enabled` | Create a PodDisruptionBudget. Leave unset for the safe default: created automatically when the effective replica floor is 2 or more, omitted below that. `true` at a floor below 2 is refused | unset (derived) |
| `pdb.maxUnavailable` | Ceiling on simultaneously-unavailable replicas. Absolute number or percentage string. Recommended form; can never become a zero-eviction budget | `"25%"` (applied by the template) |
| `pdb.minAvailable` | Floor on available replicas. Mutually exclusive with `maxUnavailable`. Must stay below the effective replica floor. Never set to `autoscaling.minReplicas` | unset |
| `pdb.allowZeroEvictions` | Allow a budget that permits zero voluntary evictions, for a workload rolled by hand that automation must never evict. Renders with a warning and an annotation rather than being refused | `false` |
| `pdb.selectorOverride` | Labels the budget selects on. Only needed where the chart cannot derive them — see Flagger below | unset (derived) |
| `pdb.pdbName` | Override the generated PodDisruptionBudget name | chart fullname |
| `terminationGracePeriodSeconds` | Time Kubernetes waits for the pod to shut down before killing it. Must exceed the `defaultLifecycle.preStop` sleep | unset (Kubernetes default `30`) |

## 0.5.0

The main container can be pinned by digest. Set `image.digest` to a full digest such as `sha256:<64 hex chars>`. The rendered image is `<repository>@<digest>`. When `image.digest` is empty, rendering is unchanged: `image.tag` is used, and an empty tag still falls back to `Chart.appVersion`. If both `image.digest` and `image.tag` are set, the digest wins.

```yaml
image:
  repository: my-registry/my-app
  digest: "sha256:<full-image-digest>"
```

See [examples/base/with-image-digest.yaml](../../examples/base/with-image-digest.yaml). This applies to the main application container. Extra containers still use their own image tag.

## 0.6.0

Each init container can be pinned by digest the same way. Set `initContainers[].image.digest`. That init container renders as `<repository>@<digest>`. When the digest is missing or empty, the init container still renders `repository:tag`. If both `image.digest` and `image.tag` are set on an init container, the digest wins. Other init container fields are unchanged.

```yaml
initContainers:
  - name: migrate
    image:
      repository: my-registry/migrate
      digest: "sha256:<full-image-digest>"
    command: ["/bin/sh", "-c"]
    args: ["echo migrated"]
```

See [examples/base/with-init-container-digest.yaml](../../examples/base/with-init-container-digest.yaml).

## 0.7.0

Init containers now support an optional `securityContext`. Each non-empty context is rendered as supplied, including nested fields and explicit `false` values. This works with both the list format and the legacy single-object `initContainers` format.

```yaml
initContainers:
  - name: migrator-service
    image:
      repository: example/migrator
      tag: example
      pullPolicy: IfNotPresent
    securityContext:
      runAsNonRoot: true
      runAsUser: 1002
      runAsGroup: 1001
      privileged: false
      allowPrivilegeEscalation: false
      capabilities:
        drop:
          - ALL
```

Omit `securityContext`, or set it to `{}` or `null`, to preserve the existing output without a container-level context. The chart does not copy the main container's `securityContext` to init containers. Pod-level settings remain controlled by `podSecurityContext`; Kubernetes applies overlapping settings according to its [security context rules](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/#set-the-security-context-for-a-container).

See [examples/base/with-init-container-security-context.yaml](../../examples/base/with-init-container-security-context.yaml). Run the regression cases with `./tests/run.sh base init-security-context`.

## Init containers reading the release's ExternalSecret

With `secretsDefaultEngine: ExternalSecrets`, init containers can read values from the same Secret the main container uses (the one the chart's `ExternalSecret` creates), without naming any Kubernetes Secret. Add items to `initContainers[].secrets`:

```yaml
secretsDefaultEngine: ExternalSecrets
secrets:
  - DB_URL
  - DB_USERNAME
  - DB_PASSWORD
initContainers:
  - name: liquibase
    image:
      repository: example/migrator
      tag: example
    secrets:
      - LIQUIBASE_COMMAND_URL: DB_URL           # env LIQUIBASE_COMMAND_URL <- key DB_URL
      - LIQUIBASE_COMMAND_USERNAME: DB_USERNAME
      - LIQUIBASE_COMMAND_PASSWORD: DB_PASSWORD
      - MIGRATION_TOKEN                          # env and key have the same name
```

- `ENV: KEY` sets env `ENV` from key `KEY`; a plain `KEY` uses the same name for both.
- A key referenced only by init containers (like `MIGRATION_TOKEN` above) is added to the `ExternalSecret` once, so it is synced from the same remote secret.
- The `{ENV: {from, key}}` form keeps reading the named Kubernetes Secret and is not added to the `ExternalSecret`. Both forms can be mixed.
- With any other `secretsDefaultEngine`, string items are ignored as before.
- Works with both the list format and the legacy single-object `initContainers` format.

This release also fixes the indentation of init container `secrets` items, which made the `{from, key}` form fail to render (`did not find expected key`).

See [examples/base/with-init-container-external-secrets.yaml](../../examples/base/with-init-container-external-secrets.yaml). Run the regression cases with `./tests/run.sh base init-external-secrets`.

## Behaviour changes in 0.9.0 for existing consumers

`secretsDefaultEngine` defaults to `ExternalSecrets`. Before 0.9.0, plain string items under `initContainers[].secrets` and `job.secrets` were ignored; now they are read through ExternalSecrets:

- `initContainers[].secrets: [KEY]` adds an env var to the init container **and a required key to the release's main `ExternalSecret`**. If KEY is missing from the remote secret, the whole sync fails, which also affects the Secret the running app uses.
- `job.secrets: [KEY]` adds an env var to the Job and creates a new `ExternalSecret` `<job name>-job-secrets`.
- With another engine, `ENV: KEY` items under these two settings now fail the render instead of being skipped.

**Before upgrading**, search your values for plain-string items under `initContainers[].secrets` and `job.secrets`. Either remove them, or make sure every such key exists in the release's remote secret.

## Jobs reading secrets through ExternalSecrets

A migration `job` usually runs as a `pre-install`/`pre-upgrade` hook. Helm runs hooks **before** it creates the release's regular resources, so the main `ExternalSecret` and its Secret don't exist yet when the Job starts. With `secretsDefaultEngine: ExternalSecrets`, `job.secrets` accepts the same `ENV: KEY` / `KEY` items as init containers, and the chart renders a separate `ExternalSecret` for the Job:

```yaml
secretsDefaultEngine: ExternalSecrets
secrets:
  - PG_PASSWORD
job:
  name: app-migrate
  annotations:
    helm.sh/hook: pre-install,pre-upgrade
    helm.sh/hook-weight: "-5"
  image:
    repository: example/app
    tag: example
  command: ["migrate"]
  secrets:
    - PG_PASSWORD
    - DATABASE_USER: PG_USER   # env DATABASE_USER <- key PG_USER
```

- The Job's `ExternalSecret` is named `<job name>-job-secrets` (an unusual suffix, so it doesn't clash with an existing `<release>-secrets` Secret), targets a Secret of the same name, follows `externalSecretsRefreshInterval` (default `1m`), and reads the same remote key as the main `ExternalSecret`.
- If the Job has a `helm.sh/hook` annotation, the `ExternalSecret` gets the same hook, weight one lower than the Job's (`-6` above), and `before-hook-creation` deletion. Helm creates it first. The Job's pod waits until the Secret is synced.
- Because it is separate, recreating it on every upgrade never touches the main Secret the Deployment uses.
- Job keys are not added to the main `ExternalSecret`. The `{ENV: {from, key}}` form is unchanged. With another engine a plain `KEY` item is ignored, and an `ENV: KEY` item fails the render with a clear message (it would otherwise be dropped silently).

See [examples/base/with-job-external-secrets.yaml](../../examples/base/with-job-external-secrets.yaml). Run the regression cases with `./tests/run.sh base job-external-secrets`.

## Optional ExternalSecret keys

An `ExternalSecret` fails the whole sync when a `data` key is missing from the remote secret, so keys that only exist sometimes (for example during a key rotation) can't go in `secrets`. List them in `optionalSecrets` instead:

```yaml
secretsDefaultEngine: ExternalSecrets
secrets:
  - DB_PASSWORD          # required
optionalSecrets:
  - API_KEY_PEPPER        # may be absent
  - API_KEY_OTHER_PEPPER
```

The chart then also adds `dataFrom: [{extract: {key: <remote key>}}]`, which copies every property of the remote secret into the Secret. A missing optional key is simply absent, and keys in `secrets` stay required. The main container reads the Secret through `envFrom`, as before. With `secretsEnvsBySecretKeyRef: true`, each optional key renders as a `secretKeyRef` with `optional: true`.

> **Warning:** `dataFrom.extract` copies **every** property of the remote secret into the Secret, including ones listed in neither setting. With the default `envFrom` they all become environment variables of the main container. Keep the remote secret limited to what this release should see: give the release its own remote key (the default `<product>/<env>/<full name>` already is one) and don't store unrelated values there.

Run the regression cases with `./tests/run.sh base optional-secrets`.

## Upgrading to 0.4.0

This release changes rendered output. Read this before bumping.

### PodDisruptionBudgets are now created by default

A budget is created automatically when the **effective replica floor** is 2 or
more, defaulting to `maxUnavailable: "25%"`. The effective replica floor is
`autoscaling.minReplicas` when autoscaling is enabled, and `replicaCount`
otherwise. Below a floor of 2 no budget is created, because a budget over a
single replica either blocks every drain or protects nothing.

Previously `pdb.enabled` defaulted to `false`, so most services had no budget at
all and a node drain could evict every replica at once, emptying the service's
endpoints for one to two minutes.

### Budgets that permit zero evictions are now refused

The chart now **fails to render** any budget that permits no voluntary eviction
at the replica floor. This is deliberate and it is the more important half of the
change.

Such a budget blocks every drain-based operation: node consolidation stalls,
reclaimed-capacity (spot) replacement stalls, and managed node group upgrades
fail on pod eviction. The reported symptom is that node scaling or the cluster
upgrade is stuck, which sends the investigation somewhere other than the service
that caused it.

Refused configurations:

| Configuration | Why |
| --- | --- |
| `minAvailable` >= effective replica floor | permits nothing |
| `maxUnavailable: 0` | permits nothing |
| a percentage resolving to 0 permitted evictions | only `"0%"` can, since budget percentages round **up** |
| a value outside the `IntOrString` domain | negative numbers, percentages above 100, and anything that is neither |
| both `minAvailable` and `maxUnavailable` set | the Kubernetes API accepts only one |
| `pdb.enabled: true` at a replica floor below 2 | no budget over a single replica is both safe and useful |

Every message above names `pdb.allowZeroEvictions` as the way through, so the escape hatch is discoverable
from the failure rather than from this document.

### When a zero-eviction budget is correct

Some workloads are rolled by hand, pod by pod, after cooling an internal process down first, and must never
be evicted by automation. For those, a budget permitting nothing is the right answer rather than a mistake:

```yaml
autoscaling:
  enabled: true
  minReplicas: 3
  maxReplicas: 3
pdb:
  enabled: true
  minAvailable: 3            # equals the floor, permits nothing -- deliberately
  allowZeroEvictions: true   # say so, and the chart renders it
podAnnotations:
  karpenter.sh/do-not-disrupt: "true"   # stop the autoscaler retrying a drain it cannot finish
```

The chart then renders the budget, annotates it `dasmeta.io/zero-evictions`, and prints a warning on every
install and upgrade. Nothing is silenced: node drains still block, node group upgrades still fail on
eviction, and the node stops receiving AMI patches until someone moves the workload. The flag records that
those consequences are intended, and the annotation is what tells whoever finds the stuck drain months later
that it was a decision.

### The default budget tracks the current replica count

`maxUnavailable` defaults to `"25%"` at every replica floor.

A **percentage** rather than a number computed by the chart, because Kubernetes resolves a percentage at
runtime against the *current* expected pod count, while a number is fixed at template time from the *floor*
and never moves. For a service with `minReplicas: 10, maxReplicas: 100`:

| running replicas | absolute `2` | `"25%"` |
| --- | --- | --- |
| 10 | 2 | 2 |
| 20 | 2 | **5** |
| 100 | 2 | **25** |

25% is not arbitrary: it is what a Deployment rollout already does by default, so draining paces at a rate
the service demonstrably tolerates every time it is deployed.

**Rounding.** The disruption controller resolves *both* `minAvailable` and `maxUnavailable` percentages
rounding **up**. That is not the same as a Deployment rolling update, where `maxUnavailable` rounds **down**
— so `"25%"` is 1 permitted eviction at a floor of 2 under budget rules and 0 under rollout rules. Only
`"0%"` can resolve to zero.

**This paces draining, not rollouts.** A Deployment rollout deletes pods directly and never uses the
Eviction API, so its speed comes from `strategy.rollingUpdate` (Kubernetes defaults to 25% unavailable /
25% surge) and a PodDisruptionBudget has no say in it. What the budget paces is node drains: consolidation,
reclaimed-capacity replacement, and cluster upgrades.

Override in either direction — an absolute number to pin it regardless of scale, or a different percentage.

### When the chart does NOT create a budget for you

Automatic creation needs the chart to own both the workload and the selector. It stands down where it does
not, because an unrequested budget there is wrong rather than merely useless:

| situation | why |
| --- | --- |
| `workloadType` is not `Deployment` | the workload template does not render, so the budget would select nothing |
| `selectorLabelsOverride` is set | the release points at *another* release's pods. Two budgets over one pod makes it un-evictable, because the eviction API refuses a pod covered by more than one |

Setting `pdb.enabled: true` still creates one in both cases — the author has taken ownership, and the
guards above only govern what happens *unasked*.

### Flagger

Under a Flagger `rolloutStrategy` the budget follows the **generated primary**, not the canary:

- with autoscaling **enabled**, the floor is `rolloutStrategy.configs.primaryScalerMinReplicas`, falling
  back to `autoscaling.minReplicas` exactly as Flagger does
- with autoscaling **disabled**, Flagger emits no `autoscalerRef` at all and the primary mirrors the
  Deployment, so the floor is `replicaCount`
- the selector is the **Deployment's full selector** — `selectorLabels` plus anything added through
  `matchLabels` — with **one key suffixed `-primary`**: the first of `app`, `name`,
  `app.kubernetes.io/name` that is present, which is how Flagger chooses it

Both matter. Flagger scales the canary Deployment to zero between rollouts, so a budget derived from the
canary would take its floor from a workload that is not serving and select pods that do not exist —
protection that looks present and is not. The bundled canary example has a canary floor of `1` and a primary
floor of `5`, so reading the canary would have rendered no budget at all.

Flagger walks its `-selector-labels` list **in order** and suffixes the first key it finds in the target's
selector, leaving the rest untouched. A release whose selector carries `app` therefore gets
`app=<value>-primary` while `app.kubernetes.io/name` is unchanged — assuming the last key is the suffixed
one produces a selector matching zero pods. Where the selector contains none of those keys the chart
refuses rather than guessing, because Flagger itself would refuse the canary.

That order is Flagger's `-selector-labels` default, and it is a **controller-wide flag** this chart does not
set — so there is deliberately no per-release option to change it here. One would alter only the budget
while Flagger kept its own order, which is the mismatch this is meant to prevent. If your
Flagger runs with a different set, confirm with:

```bash
kubectl get deploy <name>-primary -o jsonpath='{.spec.selector.matchLabels}'
```

and set `pdb.selectorOverride` to whatever it reports.

### Kubernetes version

`policy/v1` is served from Kubernetes 1.21. Below that the budget renders `policy/v1beta1`, so the 1.18+
support this chart documents still holds now that budgets are created without being asked for.

### The most common breakage

```yaml
autoscaling:
  enabled: true
  minReplicas: 1
pdb:
  enabled: true
  minAvailable: 1     # equals the replica floor -> permits zero evictions
```

This renders a drain-blocking budget on 0.3.x and is refused on 0.4.0. It was the
pattern in this repository's own examples, so it is widespread.

**Fix**: delete the `pdb` block. The chart now does the right thing on its own —
no budget at a floor of 1, and a safe one at 2 or more. If you genuinely need a
budget, raise the replica floor to 2 or more first.

To tune a budget deliberately, see `examples/base/with-pdb-tuned.yaml`.

### Opting out

`pdb.enabled: false` still disables the budget entirely and is never refused.

### Examples

Example values files live in [examples/base/](../../examples/base/) (e.g. `basic.yaml`). From the repo root: `helm template test charts/base -f examples/base/basic.yaml`.

## Problems

If you want your chart to have the name `my-app-base` you have to specify it in Chart.yaml file by passing it to `alias`. After everything has to be defined under the alias name(in this case under `my-app-base`) in your values.yaml file. Otherwise, it will get the name `base`. It's a problem that has no dynamic solution in helm. The same problem is with the version and appVersion. Your parent chart will receive `base`'s version if you do not change them by these 2 variables: `version`, `appVersion`. None of these is a mandatory value, so without them, you will have no problem in the process of running the chart.
Here are 2 examples about this:

### Example 1

**Alias is not specified, name, version and appVersion are not overridden by parent chart**
In this case, labels will be like this:\*\*

- `helm.sh/chart: base-0.1.36 `
- `app.kubernetes.io/name: base`
- `app.kubernetes.io/version: 0.1.36 `

Chart.yaml

```yaml
apiVersion: v2
name: my-application
description: My application service description
type: application
version: 0.1.0
appVersion: "0.1.0"

dependencies:
  - name: base
    version: 0.1.36
    repository: https://dasmeta.github.io/helm
```

values.yaml

These are mandatory values you should provide.

```yaml
base:
  image:
    repository: docker-image
    tag: 1.2.3
```

### Example 2

**Alias is specified/or name is overriden, also version and appVersion are overridden by parent chart**
Now if you prefer to change your chart's name and version, you can do it by the alias variable(passing a name to it in Chart.yaml) or you can override the `name` in values.yaml file. The result will be the same. About `version` and `appVersion`, they have to be changed in values.yaml.
The same labels, given above, now will be:

- `helm.sh/chart: my-app-base-0.1.0`
- `app.kubernetes.io/name: my-app-base`
- `app.kubernetes.io/version: 0.1.0`

**This is with the alias name.**

Chart.yaml

```yaml
apiVersion: v2
name: my-application
description: My application service description
type: application
version: 0.1.0
appVersion: "0.1.0"

dependencies:
  - name: base
    version: 0.1.36
    repository: https://dasmeta.github.io/helm
    alias: my-app-base
```

values.yaml

```yaml
my-app-base:
  version: 0.1.0
  appVersion: 0.1.0
  image:
    repository: docker-image
    tag: 1.2.3
```

**This is by overridding the `name`.**

Chart.yaml

```yaml
apiVersion: v2
name: my-application
description: My application service description
type: application
version: 0.1.0
appVersion: "0.1.0"

dependencies:
  - name: base
    version: 0.1.36
    repository: https://dasmeta.github.io/helm
```

values.yaml

```yaml
base:
  name: my-app-base
  version: 0.1.0
  appVersion: 0.1.0
  image:
    repository: docker-image
    tag: 1.2.3
```

## Examples for each component (for complete working examples look into [../../examples/base](../../examples/base)) folder

### How to use as dependency, basic example

```yaml
dependencies:
  - name: base
    version: 0.3.11
    repository: https://dasmeta.github.io/helm
```

### How to set ingress default backend

```yaml
# file values.yaml
...

ingress:
  enabled: true
  class: nginx
  annotations: {}
  defaultBackend:
    service:
      name: my-backend-service
      port:
        number: 80
  hosts:
    - host: my-domain.com
      paths:
        - backend:
            serviceName: my-backend-service
            servicePort: 80
          path: /*
...
```


### External secrets

This will produce external secrets which will ask secrets from store `my-app-production`.
Values in Secrets Manager should be put in `my-product/production/my-app` matching secret1, secret2, secret2.
You have to previously create a Secret Store. Check our `external-secret-store` module in Terraform Registry.

```yaml
my-app-base:
  ...
  product: my-product
  env: production
  secrets:
    - secret1
    - secret2
    - secret3
```

### Volumes

**The PVC has a specific name**

```yaml
my-app-base:
  ...
  volumes:
    - name: test-volume
      persistentVolumeClaim:
        claimName: volume-1
```

**The PVC has the name of the release**

```yaml
my-app-base:
  ...
  volumes:
    - name: test-volume
      persistentVolumeClaim:
        dynamicName: true
```

**Volume type is emptyDir**

```yaml
my-app-base:
  ...
  volumes:
    - name: dshm
      mountPath: /dev/shm
      emptyDir:
        medium: Memory
        sizeLimit: 2G
```

**share volume for main and extra containers into same mount path**
```yaml
volumes:
  - emptyDir:
      medium: Memory
      sizeLimit: 10Mi
    name: volume-main-and-extra-containers
    mountPath: /volume-shared
    container: [main-container-name, extra-container-name]
```

### PVC

By defining `storage` block in values.yaml file you can create a PVC resource.

```yaml
my-app-base:
  ...
  storage:
    className: aws-efs
    accessModes:
      - ReadWriteOnce
    requestedSize: 4Gi
```


### Ingress

By default ingress class is alb and chart attache alb ingress controller annotations.

#### Ingress Class ALB
Default ALB Annotations
```yaml
kubernetes.io/ingress.class: alb
alb.ingress.kubernetes.io/target-type: ip
alb.ingress.kubernetes.io/scheme: internet-facing
alb.ingress.kubernetes.io/group.order: 20
alb.ingress.kubernetes.io/healthcheck-path: /
alb.ingress.kubernetes.io/listen-ports: '[{"HTTP":80},{"HTTPS":443}]'
alb.ingress.kubernetes.io/success-codes: 200-399
```
You need add alb group.name. You can add more annotations or overwrite existing ones.
```yaml
  ingress:
    enabled: true
    class: alb
    annotations:
     alb.ingress.kubernetes.io/group.name: dev-orders-co
    hosts:
      - host: partners.dev.orders.co
        paths:
        - path: /
          pathType: Prefix
          backend:
            service:
              name: web-partners
              port: 80
```
#### Ingress Class Application Gateway
Default Application Gateway Annotations
```yaml
kubernetes.io/ingress.class: azure/application-gateway
external-dns.alpha.kubernetes.io/ttl: 60
appgw.ingress.kubernetes.io/backend-protocol: http
appgw.ingress.kubernetes.io/ssl-redirect: true
```
You can add more annotations or overwrite existing ones.
```yaml
  ingress:
    enabled: true
    class: application-gateway
    annotations: {}
    hosts:
      - host: partners.dev.orders.co
        paths:
        - path: /
          pathType: Prefix
          backend:
            service:
              name: web-partners
              port: 80
```

#### Ingress Class CCE
Default CCE Annotations
```yaml
kubernetes.io/ingress.class: cce
kubernetes.io/elb.port: 443
```
You can add more annotations or overwrite existing ones.
```yaml
  ingress:
    enabled: true
    class: cce
    annotations: {}
    hosts:
      - host: partners.dev.orders.co
        paths:
        - path: /
          pathType: Prefix
          backend:
            service:
              name: web-partners
              port: 80
```

#### Ingress Class Nginx
Default Nginx  Annotations
```yaml
kubernetes.io/ingress.class: nginx
```
You can add more annotations or overwrite existing ones.
```yaml
  ingress:
    enabled: true
    class: nginx
    annotations: {}
    hosts:
      - host: partners.dev.orders.co
        paths:
        - path: /
          pathType: Prefix
          backend:
            service:
              name: web-partners
              port: 80
```
### Health Checks

```yaml
livenessProbe: {}
  failureThreshold: 3
  httpGet:
    path: /
    port: 80
    scheme: HTTP
  initialDelaySeconds: 60
  periodSeconds: 5
  successThreshold: 1
  timeoutSeconds: 1

readinessProbe: {}
  httpGet:
    path: /
    port: http
  initialDelaySeconds: 60
  periodSeconds: 5
```

### Extra Container
If you have two or more containers in one deployment you can use extraContainer parameter.

#### single extra container by object config
```yaml
base:
  extraContainer:
    name: nginx
    containerPort: 80
    image:
      repository: nginx:1.22-alpine
      pullPolicy: IfNotPresent
      tag: latest
    resources:
      limits:
        cpu: 500m
        memory: 128Mi
      requests:
        cpu: 250m
        memory: 64Mi
    volumes:
      - name: config
        mountPath: /etc/nginx/conf.d/nginx.conf
        // Assign volumes on extra container
        container: extra
        configMap:
          name: config
    service:
      enabled: false
    configmap:
      name: config
      config:
        nginx.conf: |
          server {
            listen 80;
            server_name ********;
            resolver kube-dns.kube-system.svc.cluster.local valid=10s;
            location /healthcheck {
              return 200 'healthy\n';
            }
          }
```

#### multiple extra containers with list of objects config
```yaml
extraContainer:
  - name: extra-nginx
    image:
      repository: nginx
      tag: 1.19
    extraEnv:
      NGINX_PORT: 8081
  - name: second-extra-nginx
    containerPort: 8082
    service:
      enabled: true # to have container port definition in deployment
    image:
      repository: nginx
      tag: 1.19
    extraEnv:
      NGINX_PORT: 8082
```

#### Removing an env var with null
A later values file can drop an `extraEnv` entry defined in an earlier one by setting the key to `null`. The variable is then not rendered at all, for the main container, init containers and extra containers. This also works for the chart's predefined variables (`HELM_CHART_*`, `HELM_RELEASE_NAME`, `POD_IP`).

```yaml
# values.yaml
extraEnv:
  API_KEY_PEPPER:
    valueFrom:
      secretKeyRef: {name: api-key-pepper, key: pepper, optional: true}

# dev-values.yaml: read API_KEY_PEPPER from the release's ExternalSecret instead
optionalSecrets:
  - API_KEY_PEPPER
extraEnv:
  API_KEY_PEPPER: null
```

Before 0.9.1 a `null` key rendered as an env var with an empty value. That empty value took precedence over the same key loaded through `envFrom`, and in init containers it duplicated a `secrets` item of the same name. See [examples/base/with-extra-env-null-override.yaml](../../examples/base/with-extra-env-null-override.yaml). Run the regression cases with `./tests/run.sh base extra-env-null`.

#### extraEnv with fieldRef/valueFrom on all container types
```yaml
extraEnv:
  POD_IP:
    valueFrom:
      fieldRef:
        fieldPath: status.podIP

initContainers:
  - name: init
    image:
      repository: nginx
      tag: 1.19
      pullPolicy: IfNotPresent
    extraEnv:
      POD_IP:
        valueFrom:
          fieldRef:
            fieldPath: status.podIP

extraContainers:
  - name: sidecar
    image:
      repository: nginx
      tag: 1.19
      pullPolicy: IfNotPresent
    extraEnv:
      POD_IP:
        valueFrom:
          fieldRef:
            fieldPath: status.podIP
```

### If you want add pod extra label
```yaml
  base:
   labels:
     label1:
       name: "app-version"
       value: "v1.0.19"
```

### If you want add topologySpreadConstraints for your deployment. There is also default value for this starting from chart version "0.3.9". The default value allows to have preferred spread, it can be disabled by setting `spread.enabled=false`
```yaml
  topologySpreadConstraints:
    - labelSelector:
        matchLabels:
          app.kubernetes.io/name: base-fullname
      maxSkew: 1
      topologyKey: topology.kubernetes.io/zone
      whenUnsatisfiable: ScheduleAnyway
    - labelSelector:
        matchLabels:
          app.kubernetes.io/name: base-fullname
      maxSkew: 2
      topologyKey: kubernetes.io/hostname
      whenUnsatisfiable: ScheduleAnyway
```
### Connect to external configmap
```yaml
  externalConfigmap:
    name: docflow-config
```
### Init container
####  0.1.66 Version which support one init container
```yaml
initContainers:
  name: config
  args:
  - /config.json
  - /test/config.json
  secrets:
    - CLIENT_ID:
        from: client-market
        key: client_id
    - AUTH_TOKEN:
        from: auth-token
        key: token
  image:
    repository: nginx
    pullPolicy: IfNotPresent
    tag: latest
  volumes:
    - mountPath: /config.json
      name: config-json
      subPath: config.json
```
#### 0.2.0 version support multiple init containers
```yaml
initContainers:
  - name: config
    args:
    - /config.json
    - /test/config.json
    secrets:
      - CLIENT_ID:
          from: client-market
          key: client_id
      - AUTH_TOKEN:
          from: auth-token
          key: token
    image:
      repository: nginx
      pullPolicy: IfNotPresent
      tag: latest
    volumes:
      - mountPath: /config.json
        name: config-json
        subPath: config.json
```
#### the version 0.2.1 supports both new multiple/list and single-map/old initContainers config formats

### Job
```yaml
  job:
    name: db-commands
    annotations:
        "helm.sh/hook": pre-install,pre-upgrade
    image:
      repository: ********.dkr.ecr.eu-central-1.amazonaws.com/
      tag: latest
      pullPolicy: IfNotPresent
   labels:
     label1:
       name: "app-version"
       value: "v1.0.19"
    volumes:
    - name: storage
      mountPath: /opt/storage/
    envFrom:
        secret: api
    command:
      - "/bin/bash"
      - "-c"
      - |
        env > .env
```
### Deployment read full secret
```yaml
  envFrom:
    secret: site-stage
```
### Deployment add additional volume mount path for same pvc
```yaml
  volumes:
    - name: storage
      mountPath: /storage/aaaa
      subPath: aaaa
      persistentVolumeClaim:
        claimName: storage

  additionalVolumeMounts:
    - name: storage
      mountPath: /storage/bbbb
      subPath: bbbb
  ```
### Deployment send command and args
```yaml
  command:
    - "/bin/bash"
    - "-c"
  args:
    - |
      /test.sh
```

### Deployment use terminationGracePeriodSeconds parameter
```yaml
terminationGracePeriodSeconds: 65
```
### Deployment use chart-hooks
```yaml
annotations:
  "helm.sh/hook": pre-install,pre-upgrade
```

### If you want scale deployment depends on AWS SQS queue size
```yaml
autoscaling:
  enabled: true
  minReplicas: 1
  maxReplicas: 3
  trigger:
    type: aws-sqs-queue
    metadata:
      queueURL: https://sqs.eu-central-1.amazonaws.com/<account-id>/<sqs-name>
      queueLength: <aws-queue-length>
      awsRegion: <aws-region>
```

### custom rollout strategy(canary,blue/gree) configs by using flagger
```yaml
# This config allows to enable custom rollout strategies by using different providers/operators
# right now only flagger (https://flagger.app/) operator supported and tested for canary with nginx
## NOTE for flagger operator:
## - flagger supports several service meshes and ingresses as provider for traffic splitting, and by default we have using nginx here, so you have to check docs and have at least one used for you app
## - you need to have flagger tool/operator already installed to be able to use its crd, this can be done by installing flagger helm https://artifacthub.io/packages/helm/flagger/flagger
## - also there is need to have at least one metric server/provider enabled(it supports) like prometheus as it uses metrics for checking success rates, the flagger helm allows to install prometheus
## - with flagger enabled we disable native kubernetes service as flagger creates/overrides this service
## - with separate installed prometheus operator(not one that comes with flagger helm) the default `request-success-rate` and `request-duration` metrics templates may not work so you may need to create custom metric templates, the canary+nginx+prometheus metric template can be created by using `dasmeta/flagger-metric-template` chart
rolloutStrategy:
  enabled: true
  operator: flagger
  configs: # here are all supported flagger configs
    provider: nginx # the flagger ingress/service-mesh provider (default nginx)
    progressDeadlineSeconds: 61 # the maximum time in seconds for the canary deployment to make progress before it is rollback (default 600s)
    canaryReadyThreshold: 51 # minimum percentage of canary pods that must be ready before considering canary ready for traffic shifting (default 100)
    primaryReadyThreshold: 51 # minimum percentage of primary pods that must be ready before considering primary ready for traffic shifting (default 100)
    interval: 11s # schedule interval (default 60s)
    threshold: 11 # max number of failed metric checks before rollback (default 10)
    maxWeight: 31 # max traffic percentage (0-100) routed to canary (default 30)
    stepWeight: 11 # canary increment step percentage (0-100) (default 10)
    # min and max replicas count for primary hpa, default to main app hpa, the main app hpa values also being used for canary deploy hpa so we use this options to have custom values for primary hpa
    primaryScalerMinReplicas: 3
    primaryScalerMaxReplicas: 7
    metrics: # metrics template configs to use for identifying if canary deploy handles request normally, the `request-success-rate` and `request-duration` named ones are available by default, and you can create custom metric templates
      - name: request-success-rate
        # minimum req success rate (non 5xx responses) percentage (0-100)
        thresholdRange:
          min: 99
        interval: 1m
      - name: request-duration
        # maximum req duration P99, milliseconds
        thresholdRange:
          max: 500
        interval: 1m
      # - name: request-success-rate-nginx-custom
      #   interval: 1m
      #   templateRef:
      #     name: request-success-rate-nginx-custom
      #     namespace: ingress-nginx
      #   # minimum req success rate (non 5xx responses) percentage (0-100)
      #   thresholdRange:
      #     min: 99
      # - name: request-duration-nginx-custom
      #   interval: 1m
      #   templateRef:
      #     name: request-duration-nginx-custom
      #     namespace: ingress-nginx
      #   # maximum req duration P99, milliseconds
      #   thresholdRange:
      #     max: 500
    webhooks: # (optional) webhooks can be used for load testing before traffic switching to canaries by using `pre-rollout` type and also generating traffic
      - name: acceptance-test
        type: pre-rollout
        url: http://flagger-loadtester.localhost/
        timeout: 30s
        metadata:
          type: bash
          cmd: "curl -sd 'test' http://http-echo-canary/ping | grep ping"
      - name: load-test
        url: http://flagger-loadtester.localhost/
        timeout: 5s
        metadata:
          cmd: "hey -z 1m -q 3 -c 1 http://http-echo.localhost/ping"
    alerts: # (optional) alerts allow to setup custom alerting/notify based on flaggers alert provider crd(there is also option to set global alert config with flagger), for more info look https://docs.flagger.app/usage/alerting
      - name: "on-call Slack"
        severity: error
        providerRef:
          name: on-call
          namespace: ingress-nginx
```

## Deprecations and incompatible changes and release important notes

### Deprecations
 - 0.3.0: `deployment` option is deprecated and all underlying fields are now available as top level variables, so that `deployment.volumes` moved to `volumes`, `deployment.additionalvolumeMounts` to `additionalVolumeMounts` and `deployment.lifecycle` to `lifecycle`
 - 0.3.0: for mounting volume to extra container use `container: <extra-container-name>` or `container: [<extra-container-name>]` instead of `container: extra` config in new `volumes` listing.

### incompatible changes
 - 0.3.0: the `extraContainer.deployment.volumes` field have been removed, use `volumes` field with `container: <extra-container-name>` for having volume mounted to extra container

### release important notes
 - Version 0.3.8:
   This release introduces a new feature that enhances the robustness of pod termination by implementing a default preStop lifecycle hook.
    - Default preStop Hook: Version 0.3.8 introduces the `defaultLifecycle` variable, which, by default, automatically configures a preStop hook with a `sleep 5` command.
    - Graceful Pod Termination: This 5-second delay before container shutdown provides sufficient time for the pod's IP address to be unregistered from service target lists. This proactive measure minimizes the occurrence of failed HTTP requests during pod termination, leading to improved application stability and user experience.
    - sleep Command Dependency: While the absence of the sleep command within a container's operating system will prevent the 5-second delay from functioning, but will not produce any additional issues, it is strongly recommended to include or install the sleep utility in your container images to ensure the intended graceful termination behavior.
    - Custom preStop Configurations: If your containers already have custom `preStop` lifecycle configurations defined, these existing configurations will take precedence, effectively overriding the default configuration introduced in this release. However, to benefit from the graceful termination feature, it is advisable to incorporate a sleep 5 command within your custom `preStop` configurations.
    - Scope of Default Configuration: The default `preStop` configuration is applied uniformly to all containers within a pod, including the main application container and all extra containers.
    - Default Timeout Considerations: The default 5-second sleep duration has been determined through testing on standard web applications within an EKS cluster and is generally sufficient for facilitating a graceful shutdown. However, applications with longer request processing times (exceeding 2 seconds) may require an increased timeout value. You can adjust this by defining custom `preStop` configurations with a longer sleep duration.
    - Disabling the Default Configuration: The default `preStop` hook can be easily disabled by setting the Helm chart value `defaultLifecycle.enabled=false`.
 - Version 0.3.9:
   This release introduces default pod spreading rules based on the Kubernetes `topologySpreadConstraints` configuration for improved availability and resource utilization.
    - Default Pod Spreading Enabled: By default, this chart now configures pod spreading using `topologySpreadConstraints`. This aims to distribute pods of the same deployment across different nodes in your Kubernetes cluster.
    - Disabling Default Spreading: You can disable the default pod spreading behavior by setting the Helm value `spread.enabled` to `false`.
    - `spread.maxSkew` Configuration: A new configurable option `spread.maxSkew` has been introduced. It is set to `1` by default. This option defines the maximum allowed difference in the number of pods belonging to this deployment that can exist on any two nodes. A value of `1` encourages a relatively even distribution.
    - Default `whenUnsatisfiable` Behavior: The default spread rule comes with the `spread.whenUnsatisfiable` option set to `ScheduleAnyway`. This means the scheduler will prioritize spreading pods across different nodes. However, if it's not possible to satisfy the spreading constraint (e.g., due to insufficient nodes), the pod will still be scheduled on any available node.
    - Strict Spreading with `whenUnsatisfiable: DoNotSchedule`: If you require a strict spreading policy and want to prevent pods from being scheduled if the spreading constraints cannot be met, you can set `spread.whenUnsatisfiable` to `DoNotSchedule`.
    - Custom `topologySpreadConstraints` Concatenation: If you provide your own custom `topologySpreadConstraints` configuration within the `topologySpreadConstraints` value, these custom rules will be concatenated with the default spread rule generated by the chart. This allows you to add more specific spreading requirements while still benefiting from the default spreading behavior.
  - Version 0.3.10:
    This release introduced new ability to create PVs along side to PVCs, which can be used for example with csi drivers
  - Version 0.3.11:
    This release introduced new ability to
      - Create volume/file mountable config-maps/secrets config items beside standard env variable ones we had. The config/secret items which have prefix "/" in `configs`/`secrets` fields will be treated as mountable configs, check default values.yaml or examples for info how to use this.
      - We have introduced new `configs` field for passing config map data, the old `config` still supported
      - The external secret operator resource default `apiVersion` got changed from "external-secrets.io/v1alpha1" to "external-secrets.io/v1beta1", as `v1alpha1` got deprecated and we already support the new `v1beta1` in k8s/eks setups. It is is still possible to set old version via `externalSecretsApiVersion` config variable
      - the ingress class setting via `ingressClassName` field is default on. Before this it was set via "kubernetes.io/ingress.class" annotation, which is deprecated. It is still possible to switch ingress class setting from `ingressClassName` field back to "kubernetes.io/ingress.class" annotation via config variable `setIngressClassByField: false`
  - Version 0.3.32:
    The external secret operator resource default `apiVersion` got changed from "external-secrets.io/v1beta1" to the stable "external-secrets.io/v1", as `v1beta1` got deprecated and the operator versions installed by the dasmeta eks module serve `v1`.
      - This only changes the `apiVersion` of the generated `ExternalSecret`; its spec is unchanged, so no values need to be touched.
      - The target cluster must run an external secret operator that serves `external-secrets.io/v1`. If it does not, the `ExternalSecret` will be rejected on apply - keep the old version by setting `externalSecretsApiVersion: external-secrets.io/v1beta1`.
  - Version 0.3.33:
    Service `sessionAffinity` and `sessionAffinityConfig` can be set from values. Empty string / empty object omit the fields so existing consumers stay unchanged.

### Fixed On-Demand baseline with Spot overflow

Set `availability.spotOverflow.enabled: true` to render a fixed baseline and a
KEDA-managed Spot Deployment from shared application settings. Existing releases
keep their previous rendering when disabled. See the complete
[Generic availability example and Argo migration guide](../../examples/base/availability/README.md).
