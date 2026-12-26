"""Independent scalar recurrence, no-label rerun, and exhaustive policy witnesses."""
from core import *
from slots import direct
from controls import load90
def scalar_panel(x):
    valid=set(x.ix);allpaths={};count=0
    for j in range(4):
        seq=ordered(j);r=x.ix[x.j==j];v=np.zeros((len(r),len(seq),3))
        for i,h in enumerate(r):
            for k,a in enumerate(seq):
                for ell in range(3):
                    u=0.
                    for step in reversed(range(len(a))):
                        idx=h+step
                        u*=15/16
                        if idx not in valid or not a[step]:continue
                        g,c=x.pay[idx,ell]
                        if np.isnan(g):u=-4.
                        else:u=min(4.,max(-4.,u+(a[step]*g-c-.1)))
                    v[i,k,ell]=u;count+=1
        assert (v[:,0]==0).all()
        allpaths[j]=v
    return allpaths,count
def no_labels(t,f):
    from copy import deepcopy
    changed=deepcopy(f)
    changed.pay.fill(np.nan);changed.known.fill(False);changed.paid.fill(False);changed.complete.fill(False)
    changed.allobs.fill(False);changed.suffix.fill(False);changed.four.fill(False)
    if changed.why is not None:changed.why.fill(-1)
    rows=0
    with np.load(DST/'moments.npz',allow_pickle=False)as archived:
        for mode in ('constant','clock','liquid','no_z','full'):
            out=direct(t,changed,mode)
            for k,y in out.items():
                assert np.array_equal(y,archived['T_'+mode+'__'+k]);rows+=y.size
    X=matrix(t,changed)
    with np.load(DST/'q.npz',allow_pickle=False)as orig:
        for j in range(4):
            for b in bundles(j):
                pa=path(t,b);pc=path(changed,b);q=fit_q(X,pa,pc);q.update(factor(X,pa,pc,q))
                for n,y in q.items():
                    if n.startswith('O_'):continue
                    ident=n+'__'+str(j)+'_'+''.join(map(str,b.pos))
                    assert np.array_equal(y,orig[ident]);rows+=y.size
    return rows
def probe(f,targets):
    out={};error=0.
    with np.load(DST/'q.npz',allow_pickle=False)as raw:
        for j in range(4):
            seq=ordered(j);ids=np.array([seq.index(tuple(-s for s in a))for a in seq])
            v=targets[j];sq=dict()
            for b in bundles(j):
                suffix='__'+str(j)+'_'+''.join(map(str,b.pos))
                for n in (key.removesuffix(suffix)for key in raw.files if key.endswith(suffix)):
                    if n not in sq:sq[n]=np.zeros_like(v)
                    sq[n][:,b.ids]=raw[n+suffix]
            error=max(error,abs(sq.pop('target')-v).max())
            # Whole-sign inversion yields the best fitted value even under unrestricted
            # per-row hindsight, subject to invariance to side reversal.
            blind=(.5*(v-v[:,ids]))**2
            for n,z in sq.items():
                d=v-z
                odd=(.5*(d-d[:,ids]))**2
                for k,h in [('mse',d*d),('odd',odd),('blind',blind)]:
                    out.setdefault((n,k),np.zeros(f.n))[f.j==j]=h[:,1:].mean((1,2))
    assert error<1e-12
    with (DST/'surface.csv').open()as stream:
        for row in csv.DictReader(stream):
            mask=strata(f)[row['stage']];n=row['arm']
            for key,v in (('mse',float(row['mse'])),('blind',float(row['blind_risk'])),
                         ('odd',float(row['odd_now'])+float(row['odd_future']))):
                error=max(error,abs(out[n,key][mask].mean()-v))
    assert error<1e-11
    return error
def tree(f):
    # Walk the complete decision tree left to right. Opposite traversal/composition
    # to the matrix implementation. No use of a hindsight direction as a predictor.
    oracle=[];cash=[];witness=[];traversed=0;slot_values=[]
    for i in range(f.hr):
        best=-np.inf;income=-np.inf;arg=None;per_schedule={}
        def visit(j,left,a):
            nonlocal best,income,arg,traversed
            if j<4:
                visit(j+1,left,a+(0,))
                if left and np.isfinite(f.pay[4*i+j]).all():
                    for s in (-1,1):visit(j+1,left-1,a+(s,))
                return
            y=[];m=[];traversed+=1
            for lag in range(3):
                u=0.;total=0.
                for h in (3,2,1,0):
                    r=0.
                    if a[h]:
                        g,c=f.pay[4*i+h,lag];r=a[h]*g-c-.1
                    u=min(4.,max(-4.,u*15/16+r));total+=r
                y.append(u);m.append(total)
            q=min(y)
            if q>best:best=q;arg=a
            income=max(income,min(m))
            key=tuple(abs(v)for v in a);per_schedule[key]=max(per_schedule.get(key,-np.inf),q)
        visit(0,2,())
        oracle.append(best);cash.append(income);witness.append(arg);slot_values.append(per_schedule)
    actual=np.array(oracle)[f.hours].sum();earn=np.array(cash)[f.hours].sum()
    np.savez_compressed(DST/'witness.npz',actions=witness,value=oracle,maxcash=cash)
    with (DST/'bounds.csv').open()as stream:
        for r in csv.DictReader(stream):
            if r['stage']=='strict':
                assert abs(actual-float(r['full_oracle']))<1e-10 and abs(earn-float(r['cash_full_oracle']))<1e-10
    names,actions,W=load90(f);m=np.zeros((len(actions),f.hr))
    for i in range(len(actions)):
        for h in range(f.hr):
            seq=actions[i,h].copy()
            for j in range(4):
                if not np.isfinite(f.pay[4*h+j]).all():seq[j]=0
            m[i,h]=slot_values[h][tuple(abs(seq))]
    v=W@m[:,f.hours].sum(1)
    with (DST/'control90.csv').open()as stream:
        for row in csv.DictReader(stream):
            if row['stage']=='strict':
                assert abs(v[names.index(row['arm'])]-float(row['sign_oracle']))<1e-10
    return dict(ndu=actual,cash=earn,leaves=traversed,strict_leaves=sum(2**sum(q)for a,m in zip(slot_values,f.hours)if m for q in a),strict_masks=sum(len(a)for a,m in zip(slot_values,f.hours)if m))
if __name__=='__main__':
    t,f=inputs();A,c=scalar_panel(t);B,n=scalar_panel(f)
    e=0.
    for j in range(4):
        for b in bundles(j):e=max(e,abs(A[j][:,b.ids]-path(t,b).y).max())
    assert e<1e-12 and n==23556
    status=dict(T_checks=c,F_checks=n,T_error=e,F_error=probe(f,B),tree=tree(f),label_invariant=no_labels(t,f))
    js('audit',status);print(status)
