"""Verify portable publication algebra; private hidden inputs are not replayed."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    root=Path(__file__).resolve().parent
    manifest=json.loads((root/'MANIFEST.json').read_bytes())
    paths=[]
    for pin in manifest['files']:
        path=root/pin['path'];raw=path.read_bytes()
        assert len(raw)==pin['bytes'] and sha(raw)==pin['sha256'],pin['path']
        paths.append(pin['path'])
    assert len(paths)==len(set(paths))
    plan_raw=(root/'PLAN.json').read_bytes();plan=json.loads(plan_raw)
    for path,digest in plan['sources'].items():
        assert sha((root/path).read_bytes())==digest
    r=json.loads((root/'output/RESULT.json').read_bytes())
    w=json.loads((root/'output/WITNESS.json').read_bytes())
    a=json.loads((root/'INDEPENDENT_AUDIT.json').read_bytes())
    binding=json.loads((root/'VERIFY_BINDING.json').read_bytes())
    for path,pin in binding['outputs'].items():
        raw=(root/'output'/path).read_bytes();assert sha(raw)==pin['sha256'] and len(raw)==pin['bytes']
    assert r['plan_sha256']==w['plan_sha256']==a['plan_sha256']==sha(plan_raw)
    assert a['status']=='passed' and a['main_result_sha256']==sha((root/'output/RESULT.json').read_bytes())
    assert r['witness_sha256']==a['witness_sha256']==sha((root/'output/WITNESS.json').read_bytes())
    s=list(map(F,r['raw_bound']['s']));q=F(r['raw_bound']['nominal'])
    penalty=16*sum((max(F(),abs(v)-1) for v in s),F())
    assert penalty==F(r['raw_bound']['penalty']) and q-penalty==F(r['raw_bound']['lower'])
    raw_y=list(map(F,w['raw_y']));assert len(raw_y)==651 and all(v>=0 for v in raw_y)
    scales=sorted({F(),F(1)}|{1/abs(v) for v in s if v})
    trials=[{'scale':str(alpha),'lower':str(alpha*q-16*sum((max(F(),alpha*abs(v)-1) for v in s),F()))} for alpha in scales]
    assert trials==w['scalar_trials'] and len(trials)==149
    best=min(trials,key=lambda x:(-F(x['lower']),F(x['scale'])))
    alpha=F(best['scale']);assert str(alpha)==w['selected_scale']==r['selected_scale']
    assert [str(alpha*v) for v in raw_y]==w['selected_y']
    assert [str(alpha*v) for v in s]==r['selected_bound']['s']
    assert str(alpha*q)==r['selected_bound']['nominal']
    penalty2=16*sum((max(F(),alpha*abs(v)-1) for v in s),F())
    lower=alpha*q-penalty2
    assert lower==F(best['lower'])==F(r['lower'])==F(r['selected_bound']['lower'])==F(a['lower'])
    upper=F(r['candidate_upper']);gap=upper-lower
    assert 0<=lower<=upper<=128
    assert gap==F(r['gap_upper'])==F(a['gap'])
    assert F(r['gap_over_candidate_upper'])==gap/upper
    assert r['diagnostic_target_pass'] is False and gap>F(1,1000)
    assert r['exact_original_delta_feasible'] is True
    assert r['exact_internal_2delta_feasible'] is False and len(r['exact_internal_violations'])==18
    assert r['candidate_solves']==r['gradient_steps']==r['native_calls']==r['model_forward_calls']==0
    assert r['witness_nnls_calls']==1
    decomposition=json.loads((root/'GAP_DECOMPOSITION.json').read_bytes())['values']
    v={k:F(x['exact']) for k,x in decomposition.items()}
    assert v['gap']==gap==v['weighted_final_constraint_slack']+v['box_conjugate_slack']
    assert v['weighted_final_constraint_slack']==v['weighted_internal_constraint_slack']+v['extra_margin_delta_times_sum_y']
    print(json.dumps({'status':'passed','manifest_files':len(paths),'scalar_trials':len(trials),
                      'exact_gap':str(gap),'private_input_reconstruction_performed':False,
                      'new_solver_calls':0,'model_calls':0},sort_keys=True))


if __name__=='__main__':
    main()
