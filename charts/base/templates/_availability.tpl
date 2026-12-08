{{- define "base.availability.spotName" -}}
{{- printf "%s-spot" (include "base.fullname" . | trunc 58 | trimSuffix "-") -}}
{{- end -}}

{{- define "base.availability.serviceSelector" -}}
{{- $labels := include "base.selectorLabels" . | fromYaml -}}
{{- if .Values.availability.spotOverflow.enabled -}}
{{- $_ := unset $labels "app.kubernetes.io/instance" -}}
{{- end -}}
{{ toYaml $labels }}
{{- end -}}

{{- define "base.availability.validate" -}}
{{- $a := .Values.availability -}}
{{- if or (ne .Values.workloadType "Deployment") .Values.autoscaling.enabled .Values.rolloutStrategy.enabled -}}
{{- fail "availability requires workloadType=Deployment, autoscaling.enabled=false and rolloutStrategy.enabled=false" -}}
{{- end -}}
{{- $selector := include "base.pdb.targetSelector" . | fromYaml -}}
{{- if not (hasKey $selector "app.kubernetes.io/instance") -}}
{{- fail "availability requires app.kubernetes.io/instance in the existing Deployment selector (selectorLabelsOverride or matchLabels)" -}}
{{- end -}}
{{- if eq (get $selector "app.kubernetes.io/instance") (include "base.availability.spotName" .) -}}
{{- fail "availability baseline instance must differ from the Spot instance" -}}
{{- end -}}
{{- if not (include "base.availability.serviceSelector" . | fromYaml) -}}
{{- fail "availability requires a shared Service selector label besides app.kubernetes.io/instance" -}}
{{- end -}}
{{- range $key, $value := dict "onDemand.replicas" $a.onDemand.replicas "spotOverflow.minReplicas" $a.spotOverflow.minReplicas "spotOverflow.maxReplicas" $a.spotOverflow.maxReplicas "spotOverflow.pollingInterval" $a.spotOverflow.pollingInterval "spotOverflow.cooldownPeriod" $a.spotOverflow.cooldownPeriod -}}
{{- if not (regexMatch "^[0-9]+$" (toString $value)) -}}
{{- fail (printf "availability.%s must be a non-negative integer" $key) -}}
{{- end -}}
{{- end -}}
{{- if or (lt (int $a.onDemand.replicas) 1) (lt (int $a.spotOverflow.maxReplicas) 1) (gt (int $a.spotOverflow.minReplicas) (int $a.spotOverflow.maxReplicas)) (lt (int $a.spotOverflow.pollingInterval) 1) -}}
{{- fail "availability requires positive baseline/maxReplicas/pollingInterval and minReplicas <= maxReplicas" -}}
{{- end -}}
{{- if ne (get ($a.onDemand.nodeSelector | default dict) "karpenter.sh/capacity-type") "on-demand" -}}
{{- fail "availability.onDemand.nodeSelector must require karpenter.sh/capacity-type=on-demand" -}}
{{- end -}}
{{- if ne (get $a.spotOverflow.nodeSelector "karpenter.sh/capacity-type") "spot" -}}
{{- fail "availability.spotOverflow.nodeSelector must require karpenter.sh/capacity-type=spot" -}}
{{- end -}}
{{- if .Values.pdb.selectorOverride -}}
{{- if ne (get .Values.pdb.selectorOverride "app.kubernetes.io/instance") (get $selector "app.kubernetes.io/instance") -}}
{{- fail "availability pdb.selectorOverride must select the baseline app.kubernetes.io/instance" -}}
{{- end -}}
{{- end -}}
{{- end -}}
