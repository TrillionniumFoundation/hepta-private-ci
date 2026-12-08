"""Post-certificate exact diagnostic only; no optimizer, candidate or policy call."""
from fractions import Fraction as F
import gzip
import hashlib
import json
from pathlib import Path
import struct


def main():
    root=Path(__file__).resolve().parent
    plan=json.loads((root/'PLAN.json').read_bytes())
    data={}
    for k in ('belief_candidate','candidate','constraints'):
        pin=plan['inputs'][k];raw=Path(pin['path']).read_bytes()
        assert len(raw)==pin['bytes'] and hashlib.sha256(raw).hexdigest()==pin['sha256']
        data[k]=json.loads(gzip.decompress(raw) if k=='constraints' else raw)
    def h(model):
        return [F(v) for a in range(3) for v in model['network']['w2'][a]+[model['network']['b2'][a]]]
    delta=[a-b for a,b in zip(h(data['candidate']),h(data['belief_candidate']),strict=True)]
    rows=[{int(j):F(v) for j,v in r.items()} for r in data['constraints']['rows'][:651]]
    rhs=list(map(F,data['constraints']['final_rhs'][:651]))
    inner=list(map(F,data['constraints']['internal_rhs'][:651]))
    result=json.loads((root/'output/RESULT.json').read_bytes())
    witness=json.loads((root/'output/WITNESS.json').read_bytes())
    y=list(map(F,witness['selected_y']))
    s=list(map(F,result['selected_bound']['s']))
    weighted_final=sum((v*(b-sum((a*delta[j] for j,a in row.items()),F())) for row,b,v in zip(rows,rhs,y,strict=True)),F())
    weighted_internal=sum((v*(b-sum((a*delta[j] for j,a in row.items()),F())) for row,b,v in zip(rows,inner,y,strict=True)),F())
    conjugate=sum((abs(x)+a*x for a,x in zip(s,delta,strict=True)),F())+F(result['selected_bound']['penalty'])
    extra_margin=F(1,2**20)*sum(y,F())
    assert weighted_final==weighted_internal+extra_margin
    assert weighted_final>=0 and conjugate>=0
    assert weighted_final+conjugate==F(result['gap_upper'])
    out={'schema':'hepta-q147-l1-posthoc-gap-decomposition-v1',
         'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
         'primary_result_sha256':hashlib.sha256((root/'output/RESULT.json').read_bytes()).hexdigest(),
         'posthoc_diagnostic_not_predeclared_new_measurement':True,
         'new_optimizer_calls':0,'candidate_or_policy_changes':0,
         'internal_doubled_margin_feasible':False,
         'values':{k:{'exact':str(v),'display':float(v)} for k,v in {
             'gap':weighted_final+conjugate,'weighted_final_constraint_slack':weighted_final,
             'weighted_internal_constraint_slack':weighted_internal,
             'extra_margin_delta_times_sum_y':extra_margin,'box_conjugate_slack':conjugate}.items()}}
    with (root/'GAP_DECOMPOSITION.json').open('x') as f:
        json.dump(out,f,sort_keys=True,indent=2);f.write('\n')
    print(json.dumps(out,sort_keys=True))


if __name__=='__main__':
    main()
