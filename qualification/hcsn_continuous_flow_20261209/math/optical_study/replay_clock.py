"""Verify R16 using class centers rebuilt coordinate by coordinate and direct SVD."""
from replay import *
from scipy.spatial.distance import cdist
sys.path.insert(0,str(base.parent/'reset_channel'))
from align import fit,rates,recover,transfer
def verify():
    X,Y=load_digits(return_X_y=True)
    ident=sha(X.astype('u1').tobytes()+Y.astype('u1').tobytes())
    X=X/8.-1.
    out=[]
    for seed in (271,577,911):
        for test in np.array_split(np.arange(len(X)),5):
            train=np.ones(len(X),bool)
            train[test]=False
            p=fitbank(X[train],Y[train],seed)
            d=cdist(X,p,'sqeuclidean')/64.
            coeff,meta=fit(d[train],Y[train],np.arange(50)//5)
            rf=sum(w*np.exp(-r*d) for w,r in zip(coeff,rates))
            t=2.*np.eye(10)[Y[train]]-1.
            yp=t.mean(0)
            g4=np.exp(-4.*d)
            arms={'G15':np.exp(-1.5*d),'G4':g4,'G16':np.exp(-16.*d),'Fit':rf,'Wall4':recover(transfer(g4)),'WallFit':recover(transfer(rf))}
            row={}
            for name,h in arms.items():
                z=(h-h[train].mean(0))/h[train].std(0)
                lhs=np.vstack([z[train],np.sqrt(.001*train.sum())*np.eye(50)])
                rhs=np.vstack([t-yp,np.zeros((50,10))])
                pred=(z[test]@lstsq(lhs,rhs,lapack_driver='gelsd')[0]+yp).argmax(1)
                row[name]=[int((pred==Y[test]).sum()),sha(pred.astype('u1').tobytes())]
            out.append(dict(seed=seed,start=int(test[0]),center_sha=sha(p.tobytes()),models=row,weights=coeff.tolist()))
    return dict(input_sha=ident,folds=out)
def aggregate(local,gpu):
    assert gpu['passed'] and gpu['input_sha']==local['input_sha']
    assert len(gpu['folds'])==len(local['folds'])==15
    error=0.
    for q,r in zip(gpu['folds'],local['folds']):
        for key in ('seed','start','center_sha'):assert q[key]==r[key]
        for arm,(n,h) in r['models'].items():
            assert q['models'][arm][::2]==[n,h]
        error=max(error,max(abs(np.array(q['weights'])-r['weights'])))
    assert error<1e-8
    results={}
    ms=lambda tag:np.array([q['models'][tag][1] for q in gpu['folds']])/1e6
    for arm in gpu['folds'][0]['models']:
        n=sum(q['models'][arm][0] for q in gpu['folds'])
        results[arm]=dict(total=n,pct=n/53.91,ms=float(np.median(ms(arm))),wins_vs_50=int(sum(ms(arm)<ms('MLP50'))),
                          ratio_vs_50=float(np.median(ms('MLP50')/ms(arm))),ratio_vs_200=float(np.median(ms('MLP200')/ms(arm))))
    return dict(hardware=gpu['hardware'],weights_error=error,score_error=max(q['score_error'] for q in gpu['folds']),
                direct_matches=5391*6,arms=results)
if __name__=='__main__':
    with threadpool_limits(1):
        if len(sys.argv)==2:s=verify()
        else:s=aggregate(*[json.loads(Path(p).read_bytes()) for p in sys.argv[2:]])
        Path(sys.argv[1]).write_text(json.dumps(s,indent=2,allow_nan=False))
