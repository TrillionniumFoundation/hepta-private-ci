"""Same marginal output distributions. Compare how complete four-head draws are coupled."""
import media as m
from media import np,sys,json,Path,product
from scipy.optimize import linprog,minimize

# Word and letter counts of the official CREMA-D prompts, in filename order by lookup.
COUNTS={"IEO":[3,15],"TIE":[5,25],"IOM":[7,21],"IWW":[6,22],"TAI":[5,23],"MTI":[6,25],"IWL":[7,24],"ITH":[7,30],"DFA":[4,17],"ITS":[6,23],"TSI":[4,17],"WSI":[7,26]}
ATOMS=np.array(list(product(range(4),repeat=4)))
SHARED=np.all(ATOMS==ATOMS[:,0:1],axis=1).astype(float)/4
INDEP=np.full(256,1/256)
EQ=np.vstack([np.ones(256)]+[(ATOMS[:,j]==k).astype(float) for j in range(4) for k in range(3)])
RHS=np.r_[1.,np.full(12,.25)]


def groups(data,reference=None):
    ref=data if reference is None else reference
    a,words,labels,sp,v=data
    ra,rw,rl,rsp,rv=ref
    actors,requests,sources,rows=[],[],[],[]
    skipped=0
    for person in np.unique(a):
        selected=min((rw[i],i) for i in np.flatnonzero((ra==person)&(rl==3)))
        mapping={(words[i],int(labels[i])):i for i in np.flatnonzero(a==person)}
        assert len(mapping)==(a==person).sum()
        for key in sorted({key for key,c in mapping}-{selected[0]}):
            if any((key,c) not in mapping for c in range(4)):
                skipped+=1
                continue
            rows.append([mapping[key,c] for c in range(4)])
            actors.append(person)
            requests.append(COUNTS[key])
            sources.append(selected[1])
    z=np.array(rows)
    n=len(z)
    x=m.encode(([""]*n,rsp[sources,:20],rv[sources,:5]),False)[-1]
    x=np.c_[np.array(requests),x[:,4:]]
    y=[np.broadcast_to(np.eye(4),(n,4,4)),sp[z,24:].reshape(n,4,-1),
       v[z,12].reshape(n,4,-1),v[z,6:12].reshape(n,4,-1)]
    return np.array(actors),x,y,skipped


def generate(train,conditions):
    a,x,y,_=train
    raw=np.vstack([x]+conditions)
    n=len(raw)
    im=raw[:,2:102]
    ids=np.arange(len(a))
    # Each head is a response to its own proposed mode. Neither other heads' modes
    # nor the four reference outputs are passed to a test prediction.
    scale=[1.]+[max(1.e-4,g.reshape(-1,g.shape[-1]).var(0).mean()) for g in y[1:]]
    result=[np.broadcast_to(np.eye(4),(n,4,4))]
    for j,base in enumerate([np.zeros((n,960)),im,np.tile(im,(1,6))],1):
        resid=y[j]-base[ids,None,:]
        est=m.ridge(raw,resid.reshape(len(a),-1),ids,np.arange(n),2.)
        out=base[:,None,:]+est.reshape(n,4,-1)
        result.append(np.rint(255*out.clip(0,1))/255)
    return [g[len(a):] for g in result],scale


def distance(x,w,j):
    gram=(x@x.transpose(0,2,1))/x.shape[-1]
    diag=np.diagonal(gram,axis1=1,axis2=2)
    return np.maximum(0.,diag[:,None,:]+diag[:,:,None]-2*gram)*(2. if j==0 else 1./w)


def evaluate(pred,y,scale):
    n=len(y[0])
    # Kernel factorizes by head. Keep the latent tuple together inside both expectations.
    xx=np.ones((n,256,256))
    xy=np.ones((n,256,4))
    yy=np.ones((n,4,4))
    gain=[]
    for j,(p,t,w) in enumerate(zip(pred,y,scale,strict=True)):
        e=distance(np.concatenate([p,t],axis=1),w,j)
        k=np.exp(-e/4)
        r=ATOMS[:,j]
        xx*=k[:,r[:,None],r[None,:]]
        xy*=k[:,r,4:]
        yy*=k[:,4:,4:]
        gain.append(np.exp(-e[:,r,4+ATOMS[:,0]]))
    xy=xy.mean(2)
    h=xx-xy[:,None,:]-xy[:,:,None]+yy.mean((1,2))[:,None,None]
    q=np.stack(gain,2)
    risk=np.exp(m.ETA*(1-.15*q.sum(2)-.4*q.prod(2)))
    return h,risk


def average(z,a):
    return np.array([z[a==j].mean(0) for j in np.unique(a)])


def optimize(h,risk):
    # Uniform head marginals. 10% of the MMD gap between the two benchmark couplings.
    def discrepancy(v):
        return float(v@h@v)
    start,other=sorted([SHARED,INDEP],key=discrepancy)
    level=.9*discrepancy(start)+.1*discrepancy(other)+1.e-9
    def solve(price,d):
        t=linprog(risk+2*price*h@d,A_eq=EQ,b_eq=RHS,bounds=(0,None),method="highs")
        assert t.success
        return t.x
    v=solve(0,start)
    if discrepancy(v)>level:
        opt=minimize(lambda w:(risk-risk.mean())@w,start,
                jac=lambda w:risk-risk.mean(),method="SLSQP",
                bounds=[(0.,1.)]*256,
                constraints=[dict(type="eq",fun=lambda w:EQ@w-RHS,jac=lambda w:EQ),
                             dict(type="ineq",fun=lambda w:level-1.e-10-w@h@w,jac=lambda w:-2*h@w)],
                options=dict(ftol=1.e-12,maxiter=400))
        v=np.maximum(opt.x,0.)
        v/=v.sum()
    assert np.max(abs(EQ@v-RHS))<1.e-8 and discrepancy(v)<=level+1.e-10
    # Global lower bound from the tangent inequality and the marginal-price LP.
    tangent=2*h@v-discrepancy(v)-level
    dual=linprog(np.r_[-RHS,0.],A_ub=np.c_[EQ.T,-tangent],b_ub=risk,
                 bounds=[(None,None)]*13+[(0,None)],method="highs")
    assert dual.success
    price=max(0.,dual.x[-1])
    violation=float(max(0.,(EQ.T@dual.x[:-1]-tangent*price-risk).max()))
    gap=float(risk@v-(RHS@dual.x[:-1]-violation))
    assert -1.e-8<=gap<1.e-5
    return v,dict(level=level,gap=gap,price=float(price),dev_h=discrepancy(v),
                  dev_shared=discrepancy(SHARED),dev_independent=discrepancy(INDEP),
                  max_marginal_error=float(abs(EQ@v-RHS).max()),
                  support={''.join(map(str,row)):float(w) for row,w in zip(ATOMS,v) if w>1.e-12})


def score(a,h,risk,v):
    return average(np.column_stack([h@v@v,risk@v]),a)


def report(a,h,risk,opt):
    vals={k:score(a,h,risk,w) for k,w in [("shared",SHARED),("independent",INDEP),("learned",opt)]}
    out=dict(groups=len(a),actors=len(np.unique(a)),scores={})
    for key,arr in vals.items():
        out["scores"][key]=dict(mmd2=float(arr[:,0].mean()),ce=float(np.log(arr[:,1].mean())/m.ETA))
    draw=np.random.default_rng(268150).integers(out["actors"],size=(9999,out["actors"]))
    for key,ref in [("shared","independent"),("learned","shared")]:
        x,y=vals[key],vals[ref]
        gap=x[:,0]-y[:,0]
        ce=np.log(x[draw,1].mean(1)/y[draw,1].mean(1))/m.ETA
        out[key+"_minus_"+ref]=dict(mmd2=float(gap.mean()),interval=np.quantile(gap[draw].mean(1),[.025,.975]).tolist(),
                     mmd_wins=int((gap<0).sum()),ce_interval=np.quantile(ce,[.025,.975]).tolist())
    return out


def run(data):
    bags=[groups(d) for d in data[:3]]+[groups(data[3],data[2])]
    tr,dev,ref,add=bags
    outs,scale=generate(tr,[b[1] for b in bags[1:]])
    report_all=dict(groups=[len(b[0]) for b in bags],omitted=[b[3] for b in bags])
    off=0
    for key,(a,_,y,_) in zip(("dev","reference","two_phrases"),bags[1:]):
        end=off+len(a)
        h,risk=evaluate([z[off:end] for z in outs],y,scale)
        if key=="dev":
            v,details=optimize(average(h,a).mean(0),average(risk,a).mean(0))
            report_all["optimizer"]=details
        report_all[key]=report(a,h,risk,v)
        off=end
    return report_all


if __name__=="__main__":
    base,extra=map(Path,sys.argv[1:])
    data,_=m.load_cache(base)
    other,_=m.load_cache(base,extra)
    print(json.dumps(run(data+[other[2]]),allow_nan=False))
