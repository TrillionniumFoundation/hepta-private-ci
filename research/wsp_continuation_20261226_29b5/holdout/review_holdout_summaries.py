"""Independent arithmetic and binding review of frozen public holdout summaries.
Does not recompute PMFs or population concentration from private per-pair records.
"""
from pathlib import Path
from fractions import Fraction as F
import hashlib,json,sys
root=Path(sys.argv[1])
emp_raw=(root/'EMPIRICAL_POOLED_ENCLOSURES.json').read_bytes()
stat_raw=(root/'PAIRED_STATISTICS.json').read_bytes()
assert hashlib.sha256(emp_raw).hexdigest()=='e683e42b091cde89617464ba4453633bc5ac76399b0367b0eadb9430fb4cef9d'
assert hashlib.sha256(stat_raw).hexdigest()=='7f8d80ef16b28880bc4ba45a91be32093df72e684b417ac3d39963e08842ef2a'
emp,stat=json.loads(emp_raw),json.loads(stat_raw)
assert emp['pairs']==stat['pairs']==128
assert stat['counts']=={'iid':128,'ood':128,'pooled':128}
assert stat['interval_coordinates']==stat['binding']['family_size']==9090
assert F(stat['binding']['confidence_failure_alpha'])==F(1,20)
assert F(stat['binding']['CVaR_tail_mass'])==F(1,20)
assert stat['binding']['actual_pair_square_includes_cross_term'] is True
assert all(F(x['eta'])==1 for x in stat['binding']['etas'])
pins={'direct':'1b557abbd3826a8e280da9d60c33cc42a731413f8c9fb244335344a61b33f3c7',
      'adam':'a4179b70d98ea810404622f44bbd3e5a71aba0f20babbbdd59e320ef46ff9488'}
for k,h in pins.items():assert stat['binding']['candidate_bindings'][k]['sha256']==h
rows={(r['law'],r['cohort'],r['label']):r for r in emp['rows']}
assert len(rows)==18
checks=0
for r in rows.values():
 assert r['population_confidence_interval'] is False
 assert r['worlds']==(256 if r['cohort']=='pooled' else 128)
 for k in ['mean','risk','calls','J']:
  lo,hi=map(F,r[k]);assert lo<=hi;checks+=1
 m0,m1=map(F,r['mean']);r0,r1=map(F,r['risk']);c0,c1=map(F,r['calls'])
 assert list(map(F,r['J']))==[m0-r1/4-c1/100,m1-r0/4-c0/100]
diffs=[]
for d in emp['differences']:
 a=rows[(d['law'],d['cohort'],d['candidate'])]
 b=rows[(d['law'],d['cohort'],d['parent'])]
 calculated={}
 for k in ['mean','risk','calls','J']:
  a0,a1=map(F,a[k]);b0,b1=map(F,b[k])
  expected=[b0-a1,b1-a0] if k in ('risk','calls') else [a0-b1,a1-b0]
  identity=d['identity']['calls'] if k=='calls' else d['identity']['payoff'] if k in ('mean','risk') else all(d['identity'].values())
  if identity:expected=[F(),F()]
  actual=list(map(F,d['improvement_intervals'][k]))
  assert actual==expected,(d['cohort'],d['law'],d['candidate'],k)
  assert actual[0]<=actual[1];calculated[k]=actual;checks+=1
 empirical_gate=calculated['J'][0]>0 and all(calculated[k][0]>=0 for k in ('mean','risk','calls'))
 assert empirical_gate==d['empirical_joint_pass']
 # Uniform candidate-minus-parent convention, unlike input improvement convention.
 delta={}
 for k,value in calculated.items():
  interval=[-value[1],-value[0]] if k in ('risk','calls') else value
  delta[k]=[float(x) for x in interval]
 diffs.append({k:d[k] for k in ('law','cohort','candidate','parent')}|{'delta_candidate_minus_parent':delta,'empirical_joint_pass':empirical_gate})
stats=[]
for s in stat['summaries']:
 assert s['independent_observations']==128 and F(s['candidate_fixed_eta'])==1
 q={k:F(v) for k,v in s['lower_bounds'].items()}
 gate=q['J']>0 and all(q[k]>=0 for k in ('mean','risk','calls'))
 assert gate==s['finite_sample_inequalities_pass']
 stats.append({k:s[k] for k in ('law','cohort','candidate','parent')}|{'joint_gate':gate,'lower_bounds_display':{k:float(v) for k,v in q.items()}})
assert len(diffs)==len(stats)==18
assert not any(x['joint_gate'] for x in stats)
assert not emp['production_eligible'] and not stat['production_adoption'] and not stat['current_population_qualification']
result={'schema':'hepta.wsp.independent-holdout-summary-audit.v1','passed':True,
        'arithmetic_interval_checks':checks,'J_identity_rows':18,'difference_rows':18,'joint_gate_rows':18,
        'finite_sample_joint_passes':sum(x['joint_gate'] for x in stats),
        'empirical_joint_passes':sum(x['empirical_joint_pass'] for x in diffs),
        'interval_classes_separated':True,'pooled_worlds':256,'independent_paired_units':128,
        'model_bindings_match_frozen_endpoints':True,'differences':diffs,'statistics':stats,
        'empirical_source_sha256':hashlib.sha256(emp_raw).hexdigest(),
        'statistical_source_sha256':hashlib.sha256(stat_raw).hexdigest(),
        'scope':'Exact arithmetic, candidate bindings and stated gates only; no reexecution of private PMFs, fresh sampling, or paired concentration proof.',
        'new_training_or_model_calls':0,'model_updates':0,'production_eligible':False}
out=root/'INDEPENDENT_SUMMARY_REVIEW.json';out.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print(json.dumps({k:result[k] for k in ['passed','arithmetic_interval_checks','J_identity_rows','difference_rows','joint_gate_rows','finite_sample_joint_passes','empirical_joint_passes','model_bindings_match_frozen_endpoints']}))
print(json.dumps({'output':str(out),'sha256':hashlib.sha256(out.read_bytes()).hexdigest(),'bytes':out.stat().st_size}))
