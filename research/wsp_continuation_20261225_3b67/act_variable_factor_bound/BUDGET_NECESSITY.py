"""Necessary radius bounds from saved affine envelopes; no candidate search."""
from pathlib import Path
from fractions import Fraction as F
from hashlib import sha256
import json, sys, time

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0,str(HERE/'reference'))


def q(x):
    return F(int(x['numerator']),int(x['denominator']))


def enc(x):
    if isinstance(x,F):return {'numerator':str(x.numerator),'denominator':str(x.denominator)}
    if isinstance(x,dict):return {k:enc(v) for k,v in x.items()}
    if isinstance(x,list):return [enc(v) for v in x]
    return x


start,cpu = time.perf_counter(),time.process_time()
p = json.loads((HERE/'BUDGET_NECESSITY_PROTOCOL.json').read_bytes())
def read(path,pin):
    raw=Path(path).read_bytes()
    assert len(raw)==pin['bytes'] and sha256(raw).hexdigest()==pin['sha256']
    return raw
read(__file__,p['source'])
read(HERE/'reference/bound.py',p['bound_source'])
import bound
g=json.loads(read(p['geometry_path'],p['geometry']))
e=json.loads(read(HERE/'EXACT.private.json',p['variable_factor_exact']))
threshold=q(g['ideal_threshold_interval'][0]);old_limit=q(g['limit'])
all_rows,summaries=[],[]
for geometry,extended in zip(g['cases'],e['cases']):
    assert geometry['reference']['name']==extended['reference']
    reference=geometry['reference'];radius=q(extended['merged_radius_upper'])
    norm=bound.sqrt_upper(q(reference['reference_squared']))
    displacement=bound.sqrt_upper(q(reference['reference_to_base_squared']))
    rows=[]
    for old,new in zip(geometry['rows'][32:],extended['rows'][32:]):
        machine=old['conditional_F32_unprotected_superset']
        leading=q(machine['terms']['rank_one_and_dot_relative'])
        rank_one=q(machine['exact_rank_one_norm_upper'])
        slope=leading/rank_one/(1-bound.U*(2+bound.U))
        assert slope>0 and norm>0
        intercept=q(new['max_margin_change'])-slope*radius
        assert intercept>=0
        gap=q(old['base_gap'])
        required_raw=max(F(),(gap-intercept-slope*displacement)/(slope*norm))
        required_v2=max(F(),(threshold-gap-intercept-slope*displacement)/(slope*norm))
        rows.append({'index':old['index'],'target':old['target'],
                     'raw_ESCALATE_necessary_L_strict_lower':required_raw,
                     'ideal_ACT_necessary_L_lower':required_v2})
    raw=[x['raw_ESCALATE_necessary_L_strict_lower'] for x in rows if x['target']==1]
    act=[x['ideal_ACT_necessary_L_lower'] for x in rows if x['target']==0]
    assert len(raw)==len(act)==20
    summaries.append({'reference':reference['name'],
                      'raw_any_wrong_repair_L_strict_lower_approx':float(min(raw)),
                      'raw_all_wrong_repair_L_strict_lower_approx':float(max(raw)),
                      'ideal_any_correct_ACT_recommendation_L_lower_approx':float(min(act)),
                      'ideal_all_correct_ACT_recommendations_L_lower_approx':float(max(act)),
                      'raw_any_repair_multiple_of_original_approx':float(min(raw)/old_limit),
                      'ideal_any_correct_ACT_multiple_of_original_approx':float(min(act)/old_limit)})
    all_rows.append({'reference':reference['name'],'rows':rows})
out={'schema':'hepta.act-budget-necessity.v1','status':'completed_necessary_bounds_only',
     'source':p['source'],'inputs':{k:p[k] for k in ('geometry','variable_factor_exact')},
     'original_layer_limit':old_limit,'summaries':summaries,'exact_rows':all_rows,
     'new_bound_head_decoder_optimizer_candidate_calls':0,
     'scope':p['scope'],'wall_seconds':time.perf_counter()-start,'CPU_seconds':time.process_time()-cpu}
with (HERE/'BUDGET_NECESSITY_RESULT.json').open('x') as f:
    json.dump(enc(out),f,indent=2,sort_keys=True);f.write('\n')
print(json.dumps({'summaries':summaries,'wall_seconds':out['wall_seconds'],'CPU_seconds':out['CPU_seconds']}))
