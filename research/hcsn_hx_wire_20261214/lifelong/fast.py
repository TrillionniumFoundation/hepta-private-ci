"""Equivalent 9-contrast dual solve, interleaved CPU timing and parity checks."""
from tangent import (np,ROOT,exp,params,threadpool_limits,measured,snap,forward,
                     updated,cost,compare,pair,pooled,maxabs,source_stats,speaker_fit,
                     raw_train,speakers,MODELS,argparse,json,digest,HERE,Path,
                     means,metric,flow,layer,ENGINE,jacobian,step,select,desired)
from lifelong import readout,bp
from scipy.linalg import helmert,cho_factor,cho_solve

H = helmert(10,full=False).T.copy()


def compact(p,x):
    z,(_,m,cache,feat)=forward(p,x)
    n,t,d=x.shape
    h,w=len(p['b']),p['w']
    dx,da,dm,avg=np.zeros((4,n,t*h,h))
    eye=np.eye(h)
    for j,(v,c,r) in enumerate(cache):
        # Only the first j time slots have a nonzero response before this step.
        prev=slice(0,j*h)
        curr=slice(j*h,(j+1)*h)
        current=slice(0,(j+1)*h)
        if j:
            reg=.65*r[:,None]
            dx[:,prev],da[:,prev]=(
                dx[:,prev]*(1.-flow.DT*(1+.8*c[:,None]+reg))+
                flow.DT*da[:,prev]+(flow.DT*flow.DRIVE)*(1.-v[:,None]**2)*(dm[:,prev]@w),
                (1.-flow.DT*flow.RATE)*da[:,prev]+(flow.DT*flow.RATE)*reg*dx[:,prev])
        dx[:,curr]=eye*(flow.DT*flow.DRIVE)*(1.-v[:,None]**2)
        dm[:,current]=(1.-flow.RHO)*dm[:,current]+(flow.RHO/flow.SCALE)*dx[:,current]
        avg[:,current]+=dm[:,current]
    head=p['out']@H
    resp=(avg@(head[:h]/t)+dm@head[h:]).reshape(n,t,-1)
    keys=np.concatenate((x,m[:,:-1],np.ones((n,t,1))),axis=-1)
    # NumPy einsum equivalent of this batched GEMM is much slower in this size range.
    dual=(keys.transpose(0,2,1)@resp).reshape(n,-1,9).transpose(0,2,1).reshape(n*9,-1)
    return z,dual


def fast_step(p,x,y,teacher,lam):
    z,a=compact(p,x)
    rhs=((teacher[y]-z)@H).ravel()
    gram=a@a.T
    # Preserve the coefficient of the 10-class regularizer including the null contrast.
    gram.flat[::len(gram)+1]+=lam*np.trace(gram)/z.size
    factor=cho_factor(gram,check_finite=False,overwrite_a=True)
    change=a.T@cho_solve(factor,rhs,check_finite=False)
    mat=change.reshape(-1,len(p['b']))
    d=len(p['win'])
    return dict(p,win=p['win']+mat[:d],w=p['w']+mat[d:-1],b=p['b']+mat[-1])


def source(p,xs,ys):
    z,(_,m,_,_)=forward(p,xs)
    return (means(xs,ys),means(m[:,:-1],ys)),means(z,ys)


def update(p,x,y,stats):
    return updated(p,speaker_fit(p,stats,x,y,.03,4,True))


def timing(audio,blocks=7):
    (xs,ys,s),dev,(old,yo,so)=exp.load_data('audio',audio)
    rows=list(speakers(dev,'dev',audio))
    rng=np.random.default_rng(900051)
    out={}
    for model in MODELS:
        p=params('audio',model)
        mode,lam,white=select(model,'recurrent4')
        assert mode=='teacher' and not white
        lr,reg=(.001,1.) if model=='active' else (.02,.1)
        episodes=[a for a,_,_ in rows]
        methods=('head','recurrent4','forward_solve','bp16')
        records={k:[] for k in methods}
        parity=[]
        for b in range(-1,blocks):
            for method in rng.permutation(methods):
                def fit():
                    if method in ('recurrent4','forward_solve'):
                        stats,src=source(p,xs,ys)
                    if method=='head':
                        return [readout(p,x,y,reg) for x,y in episodes]
                    if method=='bp16':
                        return [bp(p,x,y,16,lr) for x,y in episodes]
                    if method=='recurrent4':
                        return [update(p,x,y,stats) for x,y in episodes]
                    return [fast_step(update(p,x,y,stats),x,y,src,lam) for x,y in episodes]
                qs,dt=measured(fit)
                if b>=0:
                    records[method].append(dt)
                if b==-1 and method=='forward_solve':
                    stats,teacher=source(p,xs,ys)
                    for q,((x,y),(xq,yq),_) in zip(qs,rows):
                        r=update(p,x,y,stats)
                        z,j=jacobian(r,x)
                        slow=step(r,j,z,y,lam,teacher[y],0)
                        ref=snap(slow,xq)
                        re=snap(q,xq)
                        err=max(maxabs(q[k]-slow[k]) for k in p)
                        assert err<1e-8 and maxabs(re[0]-ref[0])<1e-7
                        parity.append([err,maxabs(re[0]-ref[0]),maxabs(re[1]-ref[1])])
                if b==-1:
                    sample=pooled([compare(q,xq,yq,snap(p,xq)) for q,(_,(xq,yq),_) in zip(qs,rows)])
                    out.setdefault(model,{})[method]=dict(score=sample)
        for method in methods:
            out[model][method].update(times_s=records[method],
                  median_s=np.median(records[method],axis=0).tolist(),
                  relative_bp=np.median(np.array(records['bp16'])/records[method],axis=0).tolist())
        out[model]['max_error']=np.max(parity,axis=0).tolist()
    return out


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--audio',type=Path,default=ROOT.parent/'audio')
    args=parser.parse_args()
    with threadpool_limits(1):
        r=timing(args.audio)
        r.update(code=digest(Path(__file__)),common=digest(HERE/'lifelong.py'),
                 tangent=digest(HERE/'tangent.py'),choice=digest(HERE/'tangent_loo.json'))
        print(json.dumps(r,allow_nan=False,indent=1))
