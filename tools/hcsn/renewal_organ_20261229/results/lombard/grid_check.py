"""Check two independently implemented scoring programs on the exact same private bundles."""
from fractions import Fraction
import json,hashlib
from pathlib import Path
import numpy as np
import grid_score as first
import grid_second as second
def ratio(s):return Fraction(s['numerator'],s['denominator'])
def compare(a,b):
    r=first.score(a,b)
    t=second.evaluate(a,b)
    assert t['primary']['passed']==r['primary_pass']
    checks=1
    for case in ('hold0','hold1','combined'):
        for sub in ('all','p','l'):
            u,v=r[case][sub],t[case][sub]
            assert u['n']==v['n']
            x=u['outputs'];y=v['delivery']
            assert (x['observed']['joint'],x['issued'],x['observed']['recovered'])==(
                y['strict_success'],y['emitted_rows'],y['all_six_match_prediction'])
            assert x['recognition']==y['edited_recognized']
            assert x['constant']['joint']==y['substitution_only']['constant_blue']['end_to_end_apparent']
            assert x['wrong']['joint']==y['substitution_only']['rotate_next']['end_to_end_apparent']
            checks+=7
            for k,z in u['arms'].items():
                o=v['arms'][k]
                assert z['correct']==o['correct']and z['abstentions']==o['refused']
                assert Fraction(z['speaker_mean'])==ratio(o['speaker_exact'])
                checks+=3
            for k,z in u['edited_vs'].items():
                q=v['edited_vs'][k];sign=q['speaker_sign']
                assert z['wins']==q['gains']and z['losses']==q['losses']and z['net']==q['net']
                assert z['both_wrong']==q['both_incorrect']
                assert z['speakers']==[sign[k0]for k0 in ('wins','losses','ties')]
                assert Fraction(z['sign_fraction'])==ratio(sign['two_sided'])
                assert Fraction(z['speaker_mean_net'])==ratio(q['speaker_delta'])
                checks+=7
    return dict(comparisons=checks,primary_pass=r['primary_pass']),r,t
def demo():
    rng=np.random.Generator(np.random.PCG64(170502))
    def fake(i):
        who=np.repeat(5*np.arange(1,12-i)+i,100)
        n=len(who)
        meta=np.column_stack((who,np.tile([0,1],n//2),rng.integers(0,4,n))).astype('<i4')
        valid=rng.random((n,2))>.1
        valid[:,1]&=valid[:,0]
        meta[~valid[:,0],2]=-1
        names=np.array(first.NAMES)
        pred=rng.integers(-1,4,(n,len(names)),dtype=np.int8)
        pred[:,-1]=pred[:,2]
        for j,k in enumerate(names):pred[~valid[:,int(k in first.VIDEO)],j]=-1
        idx=np.flatnonzero(valid[:,1]);p=np.arange(n)
        p[idx]=np.roll(idx,len(idx)//2)
        return dict(meta=meta,names=names,pred=pred,valid=valid,permutation=p,emitted=np.repeat(np.arange(4,dtype=np.int8)[:,None],6,axis=1))
    a,b=fake(0),fake(1)
    c,_,_=compare(a,b)
    a['emitted'][1,2]=b['emitted'][1,2]=-1
    compare(a,b)
    a['pred'][:,-1]=0
    try:first.score(a,b)
    except ValueError:pass
    else:raise AssertionError('should reject')
    return dict(synthetic_only=True,comparison=c,impaired_output_checked=True,bad_rollback_rejected=True)
if __name__=='__main__':print(json.dumps(demo(),indent=1,sort_keys=True))
