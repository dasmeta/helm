"""Render contracts for baseline identity, shared app configuration and KEDA ownership."""
import pathlib
import subprocess
import unittest
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[2]
CHART = ROOT / 'charts/base'
EXAMPLE = ROOT / 'examples/base/availability/values.dev.yaml'

def render(*args):
    return [d for d in yaml.safe_load_all(subprocess.check_output(
        ['helm', 'template', 'example-service', str(CHART), '-n', 'dev', *args], text=True)) if d]

class Availability(unittest.TestCase):
    def test_enabled_contract(self):
        docs = render('-f', str(EXAMPLE))
        deployments = {d['metadata']['name']: d for d in docs if d['kind'] == 'Deployment'}
        self.assertEqual(set(deployments), {'example-service', 'example-service-spot'})
        baseline, spot = (deployments[k] for k in ['example-service', 'example-service-spot'])
        self.assertEqual(baseline['spec']['replicas'], 2)
        self.assertEqual(spot['spec']['replicas'], 0)
        services = [d for d in docs if d['kind'] == 'Service']
        self.assertEqual(len(services), 1)
        self.assertEqual(sum(d['kind'] == 'Ingress' for d in docs), 1)
        for dep in [baseline, spot]:
            labels = dep['spec']['template']['metadata']['labels']
            self.assertTrue(all(labels.get(k) == v for k,v in dep['spec']['selector']['matchLabels'].items()))
            self.assertTrue(all(labels.get(k) == v for k,v in services[0]['spec']['selector'].items()))
        for a,b in [(baseline,spot),(spot,baseline)]:
            self.assertFalse(all(b['spec']['template']['metadata']['labels'].get(k)==v for k,v in a['spec']['selector']['matchLabels'].items()))
        bp,sp = [d['spec']['template']['spec'] for d in [baseline,spot]]
        for field in ['containers','serviceAccountName','securityContext']:
            self.assertEqual(bp[field],sp[field])
        self.assertEqual(sp['nodeSelector']['karpenter.sh/capacity-type'], 'spot')
        pdb = next(d for d in docs if d['kind']=='PodDisruptionBudget')
        self.assertEqual(pdb['spec']['selector']['matchLabels'],baseline['spec']['selector']['matchLabels'])
        scaled = [d for d in docs if d['kind']=='ScaledObject']
        self.assertEqual(len(scaled),1)
        self.assertEqual(scaled[0]['spec']['scaleTargetRef']['name'],'example-service-spot')
        self.assertEqual(scaled[0]['spec']['minReplicaCount'],0)
        self.assertFalse(any(d['kind']=='HorizontalPodAutoscaler' for d in docs))
        monitor=next(d for d in docs if d['kind']=='PodMonitor')
        self.assertEqual(monitor['metadata']['name'],'example-service-traffic')

    def test_standard_selectors(self):
        docs = render('-f', str(EXAMPLE), '--set', 'selectorLabelsOverride=null',
                      '--set', 'matchLabels=null', '--set', 'pdb.selectorOverride=null')
        deps = [d for d in docs if d['kind']=='Deployment']
        self.assertEqual(len(deps),2)
        pdb = next(d for d in docs if d['kind']=='PodDisruptionBudget')
        self.assertEqual(pdb['spec']['selector']['matchLabels']['app.kubernetes.io/instance'],'example-service')

    def test_group_spread_uses_defaults_and_own_selector(self):
        docs = render('-f', str(EXAMPLE), '--set',
                      'availability.onDemand.spread.enabled=true,availability.spotOverflow.spread.enabled=true')
        for dep in (d for d in docs if d['kind'] == 'Deployment'):
            rule = dep['spec']['template']['spec']['topologySpreadConstraints'][0]
            self.assertEqual(rule['maxSkew'], 1)
            self.assertEqual(rule['whenUnsatisfiable'], 'ScheduleAnyway')
            self.assertEqual(rule['labelSelector']['matchLabels'],
                             dep['spec']['selector']['matchLabels'])

    def test_baseline_requires_on_demand_capacity(self):
        docs = render('--set', 'availability.spotOverflow.enabled=true',
                      '--set', 'availability.spotOverflow.prometheus.serverAddress=http://prometheus:9090',
                      '--set', 'availability.spotOverflow.prometheus.query=vector(1)')
        baseline = next(d for d in docs if d['kind'] == 'Deployment'
                        and d['metadata']['name'] == 'example-service')
        self.assertEqual(baseline['spec']['template']['spec']['nodeSelector']
                         ['karpenter.sh/capacity-type'], 'on-demand')

    def test_existing_metric(self):
        docs=render('-f',str(EXAMPLE),'--set','availability.spotOverflow.podMonitor.enabled=false')
        self.assertFalse(any(d['kind']=='PodMonitor' for d in docs))
        self.assertTrue(any(d['kind']=='ScaledObject' for d in docs))

    def test_rejects_conflicting_owners_and_invalid_capacity(self):
        for option in ['availability.onDemand.nodeSelector.karpenter\\.sh/capacity-type=spot',
                       'autoscaling.enabled=true','rolloutStrategy.enabled=true',
                       'workloadType=Job','availability.onDemand.replicas=0',
                       'availability.spotOverflow.minReplicas=4',
                       'availability.spotOverflow.nodeSelector.karpenter\\.sh/capacity-type=on-demand']:
            result=subprocess.run(['helm','template','example-service',str(CHART),'-f',str(EXAMPLE),'--set',option],capture_output=True,text=True)
            self.assertNotEqual(result.returncode,0,option)

if __name__=='__main__': unittest.main()
