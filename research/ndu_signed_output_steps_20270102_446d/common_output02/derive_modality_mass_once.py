"""One saved-aggregate derivation; no array, model, training or step selection."""
from pathlib import Path
from fractions import Fraction as Q
import datetime,hashlib,json,time
from exact_helpers import fraction,encode,require,write_once
ROOT=Path(__file__).resolve().parent
PIN='6b4324955ef34e117fb91ba0e91e6d2478478f6421a7ddcea997df97bb4e07e6'
out=ROOT/'MODALITY_MASS_RESULT.json'
require(not out.exists(),'derived result already present')
raw=(ROOT/'mixed_execution01/RESULT.json').read_bytes()
require(hashlib.sha256(raw).hexdigest()==PIN,'fixed actual result')
d=json.loads(raw);require(d['passed'] and len(d['group_bounds'])==4,'actual complete')
source=Path(__file__).read_bytes();t=time.perf_counter()
b=Q(3602879701896397,1<<55);K=1+4*b
alpha=fraction(d['alpha']);require(0<alpha<=1,'unchanged step')
rows=[]
for g in d['group_bounds']:
 dg,hg,qg,Rg=[2*fraction(g[k]) for k in ('d','h','q_exact','rounding_error')]
 gamma=min((1+th*mu)*dg-th*hg for th in (4*b/9,b) for mu in (Q(-4),Q(0)))
 rows.append({'name':g['name'],'conditional_d':dg,'conditional_h':hg,'conditional_q':qg,'conditional_R':Rg,'global_box_gamma':gamma})
gamma=min(x['global_box_gamma'] for x in rows);qmax=max(x['conditional_q'] for x in rows)
Rmax=max(x['conditional_R'] for x in rows);L=(1+8*b)*qmax
B=alpha*gamma-L*alpha*alpha/2-Rmax
result={'schema':'hepta.m02.fixed-output-modality-mass-bound.v1','source_result_sha256':PIN,
 'driver_sha256':hashlib.sha256(source).hexdigest(),'unchanged_alpha':alpha,'groups':rows,
 'conditional_gamma':gamma,'conditional_q_max':qmax,'conditional_R_max':Rmax,
 'conditional_net_F_lower':B,'positive_for_every_positive_speech_mass':B>0,
 'zero_speech_mass_gain_exactly_zero':True,'cost_lipschitz':K,
 'strict_expected_cost_upper_per_speech_mass':B/K if B>0 else None,
 'paid_execution_qualified':False,'fresh_source_adoption':False,
 'work':{'saved_group_corner_evaluations':16,'new_coordinate_products':0,'new_model_calls':0,
 'new_step_selection':0,'new_independent_experiment':False},
 'display':{'conditional_net_F_lower':format(float(B),'.17g'),'half_mass_F_lower':format(float(B/2),'.17g'),
 'conditional_cost_strict_upper':format(float(B/K),'.17g') if B>0 else None},
 'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'seconds':time.perf_counter()-t}
require((ROOT/'mixed_execution01/RESULT.json').read_bytes()==raw,'actual changed')
require(Path(__file__).read_bytes()==source,'driver changed')
write_once(out,result)
print(json.dumps({'positive':B>0,'display':result['display'],'seconds':result['seconds']}))
