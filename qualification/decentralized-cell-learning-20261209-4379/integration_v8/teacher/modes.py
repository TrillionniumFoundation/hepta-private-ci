"""Supervised sparse coupling in an explicitly fixed two-cell linear architecture."""
from smallio import *
def model(d):
    z=192
    reg=json.loads((D/'dev.json').read_text())['selection'][d.dm]['gs']
    G,H=mass(*d.batch(d.train()))
    w=direct(G,H,reg);G.flat[::len(G)+1]+=reg
    F=la.cholesky(G[:z,:z],lower=True)
    B=la.cholesky(G[z:,z:],lower=True)
    M=la.solve_triangular(F,G[:z,z:],lower=True)
    M=la.solve_triangular(B,M.T,lower=True).T
    U,s,Vt=la.svd(M,full_matrices=False)
    assert np.all(s<1)
    a=la.solve_triangular(F,H[:z],lower=True)
    b=la.solve_triangular(B,H[z:],lower=True)
    c=U.T@a;e=Vt@b
    plus,minus=(c+e)/math.sqrt(2),(c-e)/math.sqrt(2)
    value=.5*s**2*((plus**2).sum(1)/(1+s)+(minus**2).sum(1)/(1-s))
    R=s[:,None];ac=(c-R*e)/(1-R**2)-c;bc=(e-R*c)/(1-R**2)-e
    def approximate(ix):
        y=a+U[:,ix]@ac[ix];v=b+Vt[ix].T@bc[ix]
        approx=np.vstack([la.solve_triangular(F.T,y),la.solve_triangular(B.T,v)])
        db=approx-w
        gap=.5*np.vdot(db,G@db)
        assert abs(gap-(value.sum()-value[ix].sum()))<1.e-6
        return approx
    ref=approximate(np.arange(z))
    assert abs(ref-w).max()<1.e-9
    algs=dict(gain=np.argsort(-value),correlation=np.arange(z),random=np.random.default_rng(4379).permutation(z))
    models={name:{r:approximate(ix[:r])for r in [0,1,2,4,8,16,32,64,96,128,160,192]}for name,ix in algs.items()}
    detail={name:{r:float(1-value[ix[:r]].sum()/value.sum()) for r in study}for (name,study),ix in zip(models.items(),algs.values())}
    return models,dict(excess_if_none=float(value.sum()),pairs=z,top_correlation=float(s.max()),active_over_1e_10=int(sum(s>1.e-10)),
        energy_fraction_lost=detail,ordered_by_value=algs['gain'].tolist(),max_reconstruction_difference=float(abs(ref-w).max()))
def run():
    dev,_=dataset('dev')
    choices={};out={};models={}
    for dm,d in dev.items():
        _,U,score=d.judge('dev')
        models[dm],log=model(d)
        val={name:{r:score((U@W).argmax(1))['score']for r,W in hs.items()}for name,hs in models[dm].items()}
        sel={name:max(scores,key=scores.get)for name,scores in val.items()}
        out[dm]=dict(training=log,selection=sel,development=val)
    (D/'modes_dev.json').write_text(json.dumps(out,sort_keys=True,indent=1)+'\n')
    test,_=dataset('test')
    groups=defaultdict(dict);per_domain={}
    for dm,d in test.items():
        _,U,score=d.judge('test')
        per_domain[dm]={}
        for name,study in models[dm].items():
            for r,W in study.items():
                z=score((U@W).argmax(1))
                groups[f'{name}/{r}'].update(z['by'])
                if r==out[dm]['selection'][name]:groups[name+'/dev_choice'].update(z['by'])
                per_domain[dm][f'{name}/{r}']=z['score']
    avg={k:np.mean(list(v.values())) for k,v in groups.items()}
    diffs={k:paired(v,groups['gain/192'])for k,v in groups.items()}
    print({k:round(v,4)for k,v in avg.items()if k.startswith('gain/')or k.endswith('choice')},flush=True)
    print({dm:v['selection']for dm,v in out.items()})
    (D/'modes.json').write_text(json.dumps(dict(score=avg,comparison_to_full=diffs,domains=per_domain),indent=1,sort_keys=True)+'\n')
if __name__=='__main__':run()
