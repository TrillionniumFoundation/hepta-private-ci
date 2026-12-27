"""Information loss and pooled NDU under fixed decision times. Evaluation only."""
from reduced import F,FAIL,NONE,np,MODEL,exposures
from schedule_scoring import worldscores,aggregate
from math import log2


def prepare(p,law):
    v0=law.initial_mass(p['prior_distance'])
    T=[law.transition(dt,d) for dt,d in zip(p['duration'],p['drive'],strict=True)]
    E=[law.emission(r,MODEL['confusion']) for r in p['reliability']]
    f=p['failure_probability']
    def masses(trace):
        v=v0
        for j,x in enumerate(T):
            v=v@x
            if j<len(trace.path):
                z=trace.path[j][1]
                if z==FAIL:
                    v*=f
                elif z!=NONE:
                    v*=E[j][:,z]*(1-f)
        return v[~law.positive].sum(),v[law.positive].sum()
    return masses


def losses(p,law,old,new):
    """Masses carry the true sign, not a prediction or a policy input."""
    masses=prepare(p,law)
    def majority(t):
        weights={t0:np.array(masses(t0)) for t0,x,n in exposures(p,t)}
        assert abs(sum(sum(v) for v in weights.values())-1)<1e-11
        return weights
    before=[]
    after=[]
    data=dict(bits=0.,lost_accuracy=0.,flipped=0.,less=0.)
    for (w,x),(v,y) in zip(old,new,strict=True):
        assert w==v
        if x==y:
            before.append((w,x))
            after.append((w,y))
            continue
        A,B=majority(x),majority(y)
        def replace(t,weights):
            return tuple(row._replace(q=F(int(np.argmax(weights[row]))))
                         if row in weights else row for row in t)
        before.append((w,replace(x,A)))
        after.append((v,replace(y,B)))
        old_paths=exposures(p,x)
        for b,g,n in exposures(p,y):
            group=[a for a,e,m in old_paths if g.items()<=e.items()]
            q=B[b]
            assert np.max(abs(q-sum(A[a] for a in group)))<1e-11
            lost=sum(max(A[a]) for a in group)-max(q)
            assert lost>=-1e-11
            data['lost_accuracy']+=float(v)*lost
            for a in group:
                r=A[a]
                if len(group)==1:
                    continue
                data['less']+=float(v)*sum(r)
                data['flipped']+=float(v)*sum(r)*(np.argmax(r)!=np.argmax(q))
                data['bits']+=float(v)*sum(r[j]*log2(r[j]*sum(q)/(q[j]*sum(r))) for j in (0,1))
    assert data['bits']>=-1.e-11
    return tuple(before),tuple(after),data


def evaluate(panel,law,plans,boot):
    allscores=[]
    diag=[]
    for p,batches in zip(panel,plans,strict=True):
        extra={}
        if batches['one']!=batches['reduced']:
            x,y,info=losses(p,law,batches['one'],batches['reduced'])
            diag.append(info)
            extra=dict(relabeled_one=x,relabeled_reduced=y)
        else:
            extra=dict(relabeled_one=batches['one'],relabeled_reduced=batches['one'])
        allscores.append(worldscores(p,law,{**batches,**extra}))
    estimates={}
    cache={}
    for k in allscores[0]:
        unique=tuple(id(r[k]) for r in allscores)
        if unique not in cache:
            cache[unique]=aggregate([row[k] for row in allscores],boot)
        estimates[k]=cache[unique]
    meters,raw,draws=estimates['one']
    out={}
    for k,(m,data,sample) in estimates.items():
        shift={j:a-meters[j] for j,a in m.items()}
        if k=='reduced':
            assert np.max(abs(data[:,2]-raw[:,2]))<1e-11
            assert np.max(data[:,1]-raw[:,1])<1e-11
            assert np.max(data[:,3:]-raw[:,3:])<1e-11
            assert shift['CVaR95']<=1e-11 and shift['J']>=-1e-11
        out[k]=dict(actual=m,delta=shift,paired95=np.quantile(sample-draws,[.025,.975]).tolist(),
                    mean_drop=int(np.sum(data[:,0]<raw[:,0]-1.e-11)),
                    mean_gain=int(np.sum(data[:,0]>raw[:,0]+1.e-11)))
    diagnostic={}
    if diag:
        for name in diag[0]:
            a=np.asarray([e[name] for e in diag])
            diagnostic[name]=dict(mean_changed=float(a.mean()),max=float(a.max()),
                                  positive=int((a>1.e-11).sum()))
        old=out['relabeled_one']['actual']
        new=out['relabeled_reduced']['actual']
        predicted=diagnostic['lost_accuracy']['mean_changed']*len(diag)/len(panel)
        assert abs(old['accuracy']-new['accuracy']-predicted)<1.e-11
        assert abs(new['mean']-old['mean']+2*predicted-out['reduced']['delta']['mean'])<1.e-11
        diagnostic['mean_and_tail']={k:new[k]-old[k] for k in old}
    return dict(scoring=out,information=diagnostic)
