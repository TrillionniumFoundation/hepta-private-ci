"""Functional coverage and explicit counterexamples on authored, not external, inputs."""
from dataclasses import replace
import json,sys
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from experiment import V,D,Q,check,leaders


def unequal_count(a,b):
    return int(np.sum(np.any(a!=b,axis=1)))


def equal_state(a,b):
    check(a.head==b.head and a.pending==b.pending and a.seen==b.seen and
          a.profile==b.profile and len(a.frames)==len(b.frames),'state context')
    for p,q in zip((*V.packed(a),a.prior,*a.frames),(*V.packed(b),b.prior,*b.frames),
                   strict=True):
        check(np.array_equal(p,q),'state migration')


def migrations(head):
    rng = np.random.default_rng(803152)
    n = 32
    dt = (0.,.001,2.,3.25,.5,1.e-9,1.,2.)
    x = rng.integers(-Q,Q+1,(n,8,16),dtype='i8')
    tested = 0
    for profile in ('q24','f64'):
        y = x if profile=='q24' else rng.uniform(-1,1,size=x.shape)
        starts = [V.initial(n,head[0],profile=profile)]
        for j in range(8):
            starts.append(V.step(starts[-1],y[:,j],0,dt[j]))
        target = V.score(starts[-1],head)
        for split_at,prior in enumerate(starts[:8]):
            for mask in range(4):
                entered = V.migrate(prior,mask,head[0])
                equal_state(prior,entered)
                restored = V.migrate(entered,-1,head[0])
                equal_state(prior,restored)
                for j in range(split_at,8):
                    entered = V.step(entered,y[:,j],0,dt[j])
                    equal_state(entered,starts[j+1])
                check(np.array_equal(V.score(entered,head),target),'continuation')
                tested += n
    return dict(seed=803152,dt=dt,n=n,split_times=8,masks=4,profiles=2,
                indexed_continuations=tested)


def theta_failure():
    mem = V.stem.ThetaMemory(backend='f64')
    g = -np.expm1(-mem.rates*2.)
    coeff = np.array([(g*(1-g)**i)@mem.weights for i in range(3)])
    det = coeff[0]*coeff[2]-coeff[1]**2
    check(det>0,'distinct rates')
    delta = .25
    mem.step(np.array([.5,.5+delta]),2.)
    now = mem.step(np.array([.5,.5-delta*coeff[1]/coeff[0]]),2.)
    future = mem.step(np.zeros(2),2.)
    check(abs(now[1]-now[0])<1.e-14 and
          abs(future[1]-future[0]-delta*det/coeff[0])<1.e-14,'theta example')
    return dict(coeff=coeff.tolist(),det=float(det),
                equal_now=float(abs(now[1]-now[0])),
                future_difference=float(future[1]-future[0]))


def altered(prefix,mode):
    parts = []
    for old in prefix.parts:
        p = old
        if mode=='reset_theta':
            p = replace(old,theta=np.zeros_like(old.theta))
        if mode=='average_only':
            mix = V.stem.ThetaMemory(backend='f64').weights
            theta = np.broadcast_to((old.theta@mix)[...,None],old.theta.shape)
            p = replace(old,theta=theta)
        if mode=='reset_boundary':
            p = replace(old,b=np.full_like(old.b,.375),a=np.ones_like(old.a))
        parts.append(p)
    q = np.zeros_like(prefix.prior) if mode=='reset_tap' else prefix.prior
    return replace(prefix,prior=q,parts=tuple(parts))


def diagnostics(head):
    xy,_ = D.pen_cell.prototypes(False)
    x = V.fixed_input(D.pen(xy))
    prefix = V.initial(len(x),head[0])
    for j in range(4):
        prefix = V.step(prefix,x[:,j],0)
    cut = V.migrate(prefix,3,head[0])
    def finish(obj):
        for j in range(4,8):
            obj = V.step(obj,x[:,j],0)
        return V.score(obj,head)
    score = finish(prefix)
    check(np.array_equal(score,finish(cut)),'transfer')
    out = {}
    for mode in ('reset_theta','average_only','reset_boundary','reset_tap'):
        bad = finish(altered(cut,mode))
        out[mode] = dict(changed_rows=unequal_count(score,bad),
                         leaders_changed=int((leaders(score)!=leaders(bad)).sum()))
    # A prefix was consumed using an obsolete role. A real migration must refuse.
    swapped = x@V.maps()[V.PEN_XY].T
    obsolete = V.initial(len(x),head[0],0)
    for j in range(4):
        obsolete = V.step(obsolete,swapped[:,j],V.PEN_XY)
    replay = V.score(V.replay(swapped,[V.PEN_XY]*8,head[0],3),head)
    check(np.array_equal(score,replay),'replay')
    # Deliberately violate the history guard for the mathematical counterexample.
    stale = replace(obsolete,mask=3,w=V.router(3))
    for j in range(4,8):
        stale = V.step(stale,swapped[:,j],V.PEN_XY)
    stale_scores = V.score(stale,head)
    out['stale_update'] = dict(changed_rows=unequal_count(score,stale_scores),
                          leaders_changed=int((leaders(score)!=leaders(stale_scores)).sum()))
    out['replay'] = dict(changed_rows=unequal_count(score,replay))
    wrong = head[1].copy()
    wrong[0,0] += 1
    guards = dict(
        consumed=lambda:V.migrate(obsolete,3,head[0]),
        pending=lambda:V.migrate(stale,0,head[0]),
        bad_clock=lambda:V.step(prefix,x[:,4],0,-1),
        wrong_key=lambda:V.score(stale,(head[0],wrong,head[2])),
        wrong_head=lambda:V.migrate(prefix,2,'other'),
        overlap=lambda:V.step(prefix,x[:,4],3),
        missing_tag=lambda:V.step(prefix,x[:,4],None),
        wrong_profile=lambda:V.step(prefix,x[:,4]/Q,0),
        too_large=lambda:V.step(prefix,np.full_like(x[:,4],Q+1),0),
        early_read=lambda:V.score(prefix,head),
        invalid_mask=lambda:V.migrate(prefix,True,head[0]))
    rejected = {}
    for k,fn in guards.items():
        try:
            fn()
        except ValueError as exc:
            rejected[k] = str(exc)
    check(len(rejected)==len(guards),'negative test')
    return dict(n=len(x),ablations=out,rejected=rejected)


def arithmetic():
    I,P,T = V.maps()
    check(np.array_equal(P@P,I) and np.array_equal(T@T,I),'involutions')
    writes = {}
    for m in (1,2,3):
        count = np.count_nonzero(V.router(m)!=V.router(0),axis=(2,3))
        writes[str(m)] = count.tolist()
    check(np.array_equal(V.router(1)+V.router(2)-V.router(0),V.router(3)),
          'disjoint updates')
    # Incorrectly round each daughter separately with another legal equal split.
    branch = int(np.rint((Q//2)*1/Q))
    check(2*branch==0,'premature rounding')
    # Nonlinear flow must happen once on the sum, not on partial drives.
    a,b = Q//3/Q,(Q-Q//3)/Q
    def h(x):
        return np.array(V.stem.advance(np.float64(x),.375,1.,2.))
    mismatch = float(np.max(abs(h(.6)-h(a*.6)-h(b*.6)+h(0.))))
    check(mismatch>1.e-6,'nonlinear example')
    return dict(new_entries_by_daughter_role=writes,round_before_sum=2*branch,
        expected_q24=1,nonlinear_mismatch=mismatch,
        maximum_absolute_partial_dot=2*16*Q*Q,
        maximum_absolute_combined_dot=4*16*Q*Q)


if __name__ == '__main__':
    h = V.heads(Path(sys.argv[1]))['pen']
    result = dict(controls=arithmetic(),theta=theta_failure(),migrations=migrations(h),
                  authored=diagnostics(h))
    with Path(sys.argv[2]).open('x') as out:
        json.dump(result,out,sort_keys=True,indent=1)
        out.write('\n')
    print(json.dumps(result))
