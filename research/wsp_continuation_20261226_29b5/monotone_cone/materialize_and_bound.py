"""Materialize the positive-reserve TRAIN proposal and bound F64 dot errors.

The numerical theorem assumes the unchanged deterministic encoder, |h_j|<=1,
and a non-overflowing binary64 dot/bias evaluation satisfying the stated
rounded-operation model. It is not an unconditional proof of an arbitrary BLAS.
"""
import argparse, gzip, hashlib, json, struct
from fractions import Fraction as F
from pathlib import Path

def pin(raw): return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('result','parent','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
    rr=a.result.read_bytes();pr=a.parent.read_bytes();r=json.loads(rr);parent=json.loads(gzip.decompress(pr))
    cases=[c for c in r['cases'] if c['roundoff_reserve']=='1/16777216' and c['accepted_in_exact_affine_model']]
    if len(cases)!=1:raise ValueError('ONE_POSITIVE_RESERVE_CASE')
    c=cases[0];v=struct.unpack('<147d',bytes.fromhex(c['actual_child_3x49_f64le_hex']))
    child=json.loads(gzip.decompress(pr));bounds=[];changed=0
    u=F(1,1<<53);eta=F(1,1<<1022);gamma=100*u/(1-100*u)
    for i in range(3):
        old=[F(x) for x in parent['network']['w2'][i]]+[F(parent['network']['b2'][i])]
        new=list(map(F,v[49*i:49*(i+1)]));d=[b-a for a,b in zip(old,new)]
        cube=d[-1]+sum(map(abs,d[:-1]),F())
        # At most 100 rounded elementary operations, no overflow. The absolute
        # eta term is deliberately larger than gradual-underflow rounding error.
        err0=gamma*sum(map(abs,old),F())+100*eta/(1-100*u)
        err1=gamma*sum(map(abs,new),F())+100*eta/(1-100*u)
        upper=cube+err0+err1
        if upper>=0:raise ValueError('STRICT_ROUNDOFF_MARGIN')
        bounds.append({'row':i,'exact_affine_cube_upper':str(cube),
            'rounded_score_difference_upper':str(upper),
            'rounded_score_difference_upper_display':float(upper),
            'summed_absolute_forward_error_bound_display':float(err0+err1)})
        changed+=sum(a!=b for a,b in zip(old,new))
        child['network']['w2'][i]=list(v[49*i:49*i+48]);child['network']['b2'][i]=v[49*i+48]
    for k in ('w1','b1'):
        if child['network'][k]!=parent['network'][k]:raise ValueError('ENCODER_CHANGED')
    if child['network']['w2'][3]!=parent['network']['w2'][3] or child['network']['b2'][3]!=parent['network']['b2'][3]:raise ValueError('BELIEF_CHANGED')
    cr=gzip.compress((json.dumps(child,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode(),mtime=0)
    (a.output/'E6_MONOTONE_CANDIDATE.private.json.gz').write_bytes(cr)
    direct={'schema':'hepta.wsp.monotone-cone.selected-train-candidate.v1','candidate_checkpoint':pin(cr),
        'cases':[c],'selected_tick':c['tick'],'baseline':r['baseline'],'source_result':pin(rr),
        'selection':'Only positive-reserve accepted TRAIN case; no holdout selection.',
        'actual_changed_F64_words':changed,'adoption_authorized':False}
    (a.output/'SELECTED.private.json').write_text(json.dumps(direct,indent=2,sort_keys=True)+'\n')
    out={'schema':'hepta.wsp.monotone-head-roundoff-bound.v1','parent':pin(pr),'candidate':pin(cr),
        'input_result':pin(rr),'source':pin(Path(__file__).read_bytes()),'eligible_coordinates':147,
        'actual_changed_F64_words':changed,'unchanged_encoder_and_belief':True,
        'uniform_hidden_box':[-1,1],'operation_bound':100,'unit_roundoff':str(u),
        'absolute_error_allowance':'2^-1022 per rounded operation','rows':bounds,
        'conditional_global_terminal_to_continuation_impossible':True,
        'assumptions':['same deterministic encoder output for parent and child','all tanh coordinates finite and in [-1,1]',
            'non-overflowing F64 dot and bias evaluation satisfying the stated per-operation error model',
            'at most 100 rounded elementary operations per head output','terminal scores and legal mask unchanged'],
        'quality_guarantee':False,'full_Actor_training_verification_pending':True,
        'new_holdout_reads':0,'production_checkpoint_writes':0}
    (a.output/'ROUNDOFF_BOUND.public.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
    print(json.dumps({k:out[k] for k in ('candidate','actual_changed_F64_words','conditional_global_terminal_to_continuation_impossible')}))
if __name__=='__main__':main()
