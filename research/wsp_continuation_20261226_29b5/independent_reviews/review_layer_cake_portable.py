"""Independent atom-based check of the same simultaneous tail envelope."""
from pathlib import Path
from fractions import Fraction as F
from collections import defaultdict
import hashlib,json,time
start=time.process_time()
import argparse
_parser=argparse.ArgumentParser(description=__doc__)
_parser.add_argument('--evidence-root',type=Path,required=True)
root=_parser.parse_args().evidence_root
def ident(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
parent_raw=(root/'STRUCTURAL_MODEL_BOUND.public.json').read_bytes()
result_raw=(root/'LAYER_CAKE_MODEL_BOUND.public.json').read_bytes()
assert ident(parent_raw)['sha256']=='a819d3b0eefc1cfaf9496e11777174bbab5220608b486216cc7591275a3accdc'
assert ident(result_raw)['sha256']=='ab7659fd97352844de02408a3aa0ffc254c04a7441f4e343b1b786f8c15b33f1'
parent,result=json.loads(parent_raw),json.loads(result_raw)
groups=defaultdict(list)
for row in parent['all_computed_bounds']:groups[row['candidate'],row['cohort']].append(row)
checks=[];means={}
for key,rows in groups.items():
    rows.sort(key=lambda r:r['j'])
    assert [r['j'] for r in rows]==list(range(21))
    atoms={};running=F()
    for row in rows:
        p=F(row['event_probability_lower']);tau=F(row['threshold'])
        increase=max(F(),p-running)
        if increase:atoms[tau]=increase
        running+=increase
    atoms[F()]=1-running
    assert sum(atoms.values(),F())==1
    assert all(p>=0 for p in atoms.values())
    for row in rows:
        tail=sum((p for x,p in atoms.items() if x>=F(row['threshold'])),F())
        assert tail>=F(row['event_probability_lower'])
    mean=sum((x*p for x,p in atoms.items()),F())
    r=next(r for r in result['cohort_bounds'] if (r['candidate'],r['cohort'])==key)
    assert mean==F(r['integrated_calls_saved_lower'])
    assert atoms=={F(a['value']):F(a['probability']) for a in r['sharp_finite_envelope_witness']}
    assert mean>=max(F(row['expected_task_calls_saved_lower']) for row in rows)
    assert mean/100==F(r['J_proxy_improvement_lower'])
    means[key]=mean;checks.append({'candidate':key[0],'cohort':key[1],'calls_lower':str(mean),'J_lower':str(mean/100),'tail_constraints_checked':21,'finite_constraint_minimum_attained':True})
pooled=[]
for arm in ('fosd_direct','fosd_adam'):
    mean=(means[arm,'iid']+means[arm,'ood'])/2
    r=next(r for r in result['pooled_bounds'] if r['candidate']==arm)
    assert F(r['integrated_calls_saved_lower'])==mean and F(r['J_proxy_improvement_lower'])==mean/100
    pooled.append({'candidate':arm,'calls_lower':str(mean),'J_lower':str(mean/100)})
assert result['same_simultaneous_event_as_parent_analysis'] and F(result['additional_failure_budget'])==0
assert result['combined_four_analysis_error_upper']==parent['combined_four_analysis_error_upper']
assert result['all_world_implementation_proof_completed'] is False and result['external_population_validity_verified'] is False
review={'schema':'hepta.wsp.independent-layer-cake-review.v1','passed':True,'parent_report':ident(parent_raw),'reviewed_result':ident(result_raw),'source':ident(Path(__file__).read_bytes()),'cohort_checks':checks,'pooled':pooled,'new_model_calls':0,'new_PMF_evaluations':0,'new_worlds':0,'additional_failure_budget':'0','scope':'same conditional own-model simultaneous event; no external population or deployment claim','CPU_seconds':time.process_time()-start}
path=Path(__file__).with_name('LAYER_CAKE_REVIEW.public.json')
assert not path.exists()
path.write_text(json.dumps(review,sort_keys=True,separators=(',',':'))+'\n')
print(json.dumps({'passed':True,'result':ident(path.read_bytes()),'pooled':pooled,'CPU_seconds':review['CPU_seconds']}))
