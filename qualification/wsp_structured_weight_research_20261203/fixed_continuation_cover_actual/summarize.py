"""Descriptive arithmetic on all completed vectors; no policy/model selection."""
from pathlib import Path
from fractions import Fraction as F
import gzip
import hashlib
import json
import time

root=Path(__file__).parent
start=time.process_time(); wall=time.perf_counter()
raw=(root/'actual_v1/RESULT.json').read_bytes()
assert hashlib.sha256(raw).hexdigest()=='ef5543a1fd0165d52fd961f2b7e1c4f6c3919e902190ac2276c6a477ea79fe30'
r=json.loads(raw)
def val(x): return F(int(x['numerator_hex'],16),int(x['denominator_hex'],16))
def packed(x): return {'numerator_hex':format(x.numerator,'x'),'denominator_hex':format(x.denominator,'x'),'display':float(x)}
groups={k:{a:(packed(val(b)) if isinstance(b,dict) else b) for a,b in v.items()} for k,v in r['groups'].items()}
allgroup=r['groups']['ALL_SEEN'];stop=val(allgroup['free_stopping_root_space']);rank=val(allgroup['continuation_choice_root_space'])
defs=[];small_roots=[]
for w in r['worlds']:
 p=Path(w['vector_file']['path']); b=p.read_bytes()
 assert len(b)==w['vector_file']['bytes'] and hashlib.sha256(b).hexdigest()==w['vector_file']['sha256']
 data=json.loads(gzip.decompress(b))
 for entry in data['floor_deficits']:
  defs.append({'world':w['world'],'state':entry['state'],'in_M':entry['in_M'],'deficit':val(entry['deficit'])})
 if w['root_target_unattainable']:
  small_roots.append({'world':w['world'],'deficit':val(w['fixed_B_root_upper'])-val(w['restricted_root_upper'])})
out={'scope':'All completed old16 vectors, descriptive only; no new DP or model computation.','result_sha256':hashlib.sha256(raw).hexdigest(),
 'groups':groups,'free_stopping_share_of_equal_world_fixed_B_headroom':packed(stop/(stop+rank)),
 'additional_continuation_choice_share':packed(rank/(stop+rank)),
 'all_floor_unattainable_states':len(defs),'M_unattainable_states':sum(d['in_M'] for d in defs),
 'root_target_unattainable_worlds':len(small_roots),
 'free_stopping_positive_states':sum(w['free_stopping_positive_states'] for w in r['worlds']),
 'additional_continuation_choice_positive_states':sum(w['continuation_choice_positive_states'] for w in r['worlds']),
 'smallest_positive_floor_deficit':dict(min(defs,key=lambda d:d['deficit'])),
 'largest_floor_deficit':dict(max(defs,key=lambda d:d['deficit'])),
 'root_deficits':[{'world':d['world'],'deficit':packed(d['deficit'])} for d in small_roots],
 'no_global_full_weight_space_infeasibility_claim':True,'calibrated_teacher_six_arm_candidates_may_change_continuation_ranking':True}
for k in ['smallest_positive_floor_deficit','largest_floor_deficit']:out[k]['deficit']=packed(out[k]['deficit'])
out['descriptive_CPU_seconds_before_write']=time.process_time()-start;out['descriptive_wall_seconds_before_write']=time.perf_counter()-wall
with (root/'SUMMARY.json').open('x') as f:json.dump(out,f,ensure_ascii=False,sort_keys=True,indent=2);f.write('\n')
print(json.dumps({k:v for k,v in out.items() if k not in ('groups','root_deficits')},ensure_ascii=False))
