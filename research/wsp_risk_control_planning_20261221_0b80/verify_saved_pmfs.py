"""Independent CVaR variational check of saved PMFs; no Actor or DP."""
from pathlib import Path
from fractions import Fraction as F
import json,gzip,hashlib,time
root=Path(__file__).resolve().parent
start,cpu=time.monotonic(),time.process_time()
saved=json.loads((root/'Risk_Case_Exact.json').read_text())
summary=json.loads((root/'risk_case_inputs/SUMMARY.json').read_text())
assert saved['case']['ordinal']==summary['ordinal']==0
assert saved['case']['case_id']==summary['case_id']
checks=0
for law in ('learned','independent'):
 ds={}
 for arm in ('e6','joint_C'):
  name=arm+'_'+law+'_COMPLETE_PMF.json.gz'
  raw=(root/'risk_case_inputs'/name).read_bytes()
  pin=saved['inputs']['evaluation/development_000/'+name]
  assert len(raw)==pin['bytes'] and hashlib.sha256(raw).hexdigest()==pin['sha256']
  obj=json.loads(gzip.decompress(raw))
  ds[arm]={-F(v['payoff']):F(v['mass']) for v in obj['payoff']}
 for row in saved['laws'][law]['whole_episode_mixtures']:
  t=F(row['candidate_probability'])
  losses=set(ds['e6'])|set(ds['joint_C'])
  p={l:(1-t)*ds['e6'].get(l,F())+t*ds['joint_C'].get(l,F()) for l in losses}
  p={l:m for l,m in p.items() if m}
  assert sum(p.values(),F())==1
  risk=min(eta+20*sum((m*max(l-eta,F()) for l,m in p.items()),F()) for eta in p)
  mean=-sum((l*m for l,m in p.items()),F())
  assert risk==F(row['cvar95_loss']['exact'])
  assert mean==F(row['mean']['exact'])
  assert risk-F(row['concavity_lower_bound']['exact'])==F(row['concavity_gap']['exact'])>=0
  checks+=1
result={'schema':'saved-pmf-cvar-variational-verification-v1','cases':checks,'formula':'min_eta[eta+20 E[(L-eta)+]] over exact finite support','passed':True,'Actor_calls':0,'DP_calls':0,'new_policy_executions':0,'cpu_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-start}
(root/'Risk_Case_Variational_Verification.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
print(json.dumps(result,sort_keys=True))
