"""Optimize and select using old-check predictions, new-check actions and disjoint select sets only."""
from access import *
from losses import *

def dev(data,start,W):
    return {kind:assess(*data.data('dev'+kind,start),W)[0] for kind in ['old','new']}

def ranking(r,strict):
    n=r['dev']['new']
    o=r['dev']['old']
    key=(-o['slots'],n['correct']) if strict else (n['correct'],-o['slots'])
    return (*key,-n['slots'],-r['change'],-r['id'])

def choose(option,baseline):
    picks={k:max(option,key=lambda r:ranking(r,s)) for k,s in [('open',False),('guard',True)]}
    g=picks['guard']['dev']
    decision=picks['guard']['id'] if (g['old']['slots']==0 and
            g['new']['correct']>baseline['new']['correct']) else -1
    return {k:v['id'] for k,v in picks.items()}|dict(deploy=decision)

def trial(data,start,kind,m,p,X,y,z,base):
    rows=SETS[kind]
    W=head(m)
    trial={key:[] for key in METHODS}
    times={key:[] for key in METHODS}
    heads={key:{} for key in METHODS}
    def record(method,U,diag,params,fit):
        j=len(trial[method])
        tick=clock()
        child=assign(m,U)
        actual=head(child)
        diffs=actual-W
        assert np.isfinite(diffs).all() and not np.count_nonzero(diffs[[i for i in range(7) if i not in rows]])
        digest=canonical(child)
        wrote=elapsed(tick)
        tick=clock()
        reading=dev(data,start,actual)
        validation=elapsed(tick)
        heads[method][j]=packed(actual)
        r=dict(id=j,params=params,diagnosis=diag,model=digest,dev=reading,
             changed=support(m,child),total=support(p,child),change=float(np.linalg.norm(diffs)))
        trial[method].append(r)
        times[method].append(dict(fit=fit,write=wrote,dev=validation))
        print(start,kind,method,j,reading['old']['slots'],reading['new']['correct'],
                  round(fit[0],5),flush=True,file=sys.stderr)
    t=clock()
    G,T,B,count=statistics(X,z,y,rows)
    ls=elapsed(t)
    for weight in WEIGHTS:
        for reg in REG:
            for method in ('direct','cg'):
                st=clock()
                A,V=system(G,T,B,reg,weight,len(X))
                u,diag=fitting(A,V,method)
                U=W.copy()
                U[rows]+=u.T
                fit=elapsed(st)
                record(method,U,diag,dict(weight=weight,reg=reg),fit)
    t=clock()
    D,initial=precondition(X,z,y,rows)
    hinge=elapsed(t)
    for penalty in MARGINS:
        st=clock()
        U,diag=margin_fit(X,z,y,W,rows,D,initial,penalty)
        fit=elapsed(st)
        record('margin',U,diag,dict(penalty=penalty),fit)
    decisions={method:choose(series,base) for method,series in trial.items()}
    saved={name:{str(j):heads[name][j] for j in sorted(set(v.values())) if j!=-1}
              for name,v in decisions.items()}
    return (dict(target_slots=count,candidates=trial,selected=decisions,heads=saved),
            dict(statistics=ls,preconditioning=hinge,candidates=times))

def main(args):
    start=clock()
    md=models(args)
    data=Material(args.work,['trainold','trainnew','devold','devnew'])
    costs=dict(load=elapsed(start))
    result={}
    for origin in ('raw','embed','edited'):
        model=md[origin]
        W=head(model)
        tick=clock()
        base=dev(data,origin,W)
        pre=elapsed(tick)
        tick=clock()
        X,y=data.train(origin)
        z=X@W.T
        common=elapsed(tick)
        result[origin]=dict(baseline=base)
        costs[origin]=dict(baseline=pre,common=common)
        for kind in SETS:
            record,bill=trial(data,origin,kind,model,md['raw'],X,y,z,base)
            result[origin][kind]=record
            costs[origin][kind]=bill
        del X,z
    costs['peak_rss_kib']=rss()
    costs['total']=elapsed(start)
    return dict(timing=costs,results=result)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    args=CLI().parse_args()
    emit('fit',main(args),args.verify,['timing'])
