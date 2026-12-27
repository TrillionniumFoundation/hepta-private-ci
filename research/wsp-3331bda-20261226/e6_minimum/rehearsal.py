"""In-memory receipt checks for authorized public examples only."""
from core import *
from upper import public_witness
from first import first
from search import solve_hidden


def stage(p,tree,delta,scheduled,approved):
    # Keep the original by reference. Reconstruct on private copies only.
    if tag(p)!=scheduled:
        return BASE,dict(reason='schedule_changed')
    if delta.shape!=(4324,) or not np.isfinite(delta).all() or np.linalg.norm(delta)>R:
        return BASE,dict(reason='invalid_or_over_budget')
    try:
        actor,meta=joint_read(delta)
        proof=public_witness(p,tree,delta)
    except (ArithmeticError,AssertionError,ValueError):
        return BASE,dict(reason='verification_failed')
    notes=dict(cost=meta['l2'],archive=meta['archive'],words=meta['words'])
    if not proof:
        return BASE,dict(**notes,reason='action_or_margin_mismatch')
    if not (proof==approved and meta['archive']==approved['archive']):
        return BASE,dict(**notes,reason='unapproved_bytes',margin=proof['gap'])
    return actor,dict(**notes,reason='passed',margin=proof['gap'])


def check_one(case,approval,changes,alternate):
    p,t,c=case
    slots=[86*i+j for i,j in approval['locations']]
    x=solve_hidden(c,slots,changes)[0]
    before=[a.tobytes() for a in BASE.network.values()]
    original=present(p)
    trials={'approved':x,'missing_one':x.copy(),'over_budget':2*x,
            'nonfinite':x.copy(),'schedule':x}
    trials['missing_one'][slots[0]+196]=0.
    trials['nonfinite'][0]=np.nan
    parent=np.r_[O.ravel(),H.ravel()]
    for typ in (np.float32,np.float16):
        # Only changed words are re-rounded. Actor inference remains binary64.
        candidate=np.where(x!=0,(parent+x).astype(typ).astype(float)-parent,0.)
        trials[typ.__name__]=candidate
    out={}
    for key,v in trials.items():
        q,goal=(alternate[:2] if key=='schedule' else case[:2])
        actor,receipt=stage(q,goal,v,tag(p),approval)
        if key=='approved':
            assert actor is not BASE and present(q,actor)==goal
        else:
            assert actor is BASE and present(q,actor)==present(q)
        assert [a.tobytes() for a in BASE.network.values()]==before
        assert present(p)==original
        out[key]=dict(**receipt,original_intact=True,used_original=actor is BASE)
    return out


def main():
    x1=get()
    x2=first()[1:]
    ref=json.loads((HERE/'upper.json').read_bytes())
    extra=json.loads((HERE/'first.json').read_bytes())['construct'][-1]
    return {'627':check_one(x1,ref['receipt'],ref['delta'],x2),
            '10':check_one(x2,extra['direct'],extra['values'],x1),
            'source':{f:digest(HERE/f) for f in ('rehearsal.py','upper.json','first.json')}}


if __name__=='__main__':
    print(json.dumps(main(),indent=2,sort_keys=True,allow_nan=False))
