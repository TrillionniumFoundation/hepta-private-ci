"""BP-free forward tangent fit on the HX hidden input and recurrent matrices."""
from lifelong import (np,ROOT,exp,params,threadpool_limits,measured,snap,forward,
                      updated,cost,compare,pair,pooled,maxabs,source_stats,speaker_fit,
                      raw_train,speakers,MODELS,argparse,json,digest,HERE,Path,
                      means,train_episodes,metric,flow,layer,ENGINE)


def jacobian(p,x):
    """Forward impulse sensitivities each w.r.t. one pre-tanh coordinate at one step."""
    z,(_,m,cache,_) = forward(p,x)
    n,t,d = x.shape
    h,w = len(p['b']),p['w']
    dx,da,dm,acc = np.zeros((4,n,t*h,h))
    for j,(v,c,r) in enumerate(cache):
        du = dm@w
        du[:,j*h:(j+1)*h] += np.eye(h)
        dx,da = (dx*(1.-flow.DT*(1+.8*c+.65*r))[:,None,:]+flow.DT*da+
                 flow.DT*flow.DRIVE*(1.-v*v)[:,None,:]*du,
                 (1.-flow.DT*flow.RATE)*da+flow.DT*flow.RATE*.65*r[:,None,:]*dx)
        dm = (1.-flow.RHO)*dm+(flow.RHO/flow.SCALE)*dx
        acc += dm
    ds = (acc/t)@p['out'][:h]+dm@p['out'][h:]
    keys = np.concatenate((x,m[:,:-1],np.ones((n,t,1))),axis=-1)
    jac = np.einsum('ntk,nthc->nckh',keys,ds.reshape(n,t,h,-1))
    return z,jac


def step(p,jac,z,y,lam,target,whiten,where='full'):
    n,classes,k,h = jac.shape
    idx = np.r_[0:k,] if where=='full' else np.r_[0:k-h-1,k-1]
    z = z-z.mean(1,keepdims=True)
    error=target-z
    error=error-error.mean(1,keepdims=True)
    a=(jac-jac.mean(1,keepdims=True))[:,:,idx].reshape(n*classes,-1)
    weight=np.ones(a.shape[1])
    if whiten:
        diag = np.mean(a*a,axis=0)
        weight = 1./np.sqrt(diag+.01*np.mean(diag))
    a = a*weight
    gram = a@a.T
    gram.flat[::len(gram)+1]+=lam*np.trace(gram)/len(gram)
    change=weight*(a.T@np.linalg.solve(gram,error.ravel()))
    delta=np.zeros((k,h))
    delta[idx] = change.reshape(len(idx),h)
    d = k-h-1
    return dict(p,win=p['win']+delta[:d],w=p['w']+delta[d:-1],b=p['b']+delta[-1])


def desired(y,mode,src):
    return src[y] if mode=='teacher' else float(mode)*np.eye(10)[y]


def verify(p,x):
    rng=np.random.default_rng(91989)
    z,j=jacobian(p,x)
    dy=rng.normal(size=z.shape)
    gr=layer.backward(ENGINE,p,forward(p,x)[1],dy)
    bp=np.vstack((gr['win'],gr['w'],gr['b']))
    fwd=np.einsum('nc,nckh->kh',dy,j)
    u=rng.normal(size=bp.shape)
    u/=np.linalg.norm(u)
    d=len(p['win'])
    def evaluate(h):
        q=dict(p,win=p['win']+u[:d]*h,w=p['w']+u[d:-1]*h,b=p['b']+u[-1]*h)
        return snap(q,x)[0]
    eps=1.e-6
    fd=(evaluate(eps)-evaluate(-eps))/(2*eps)
    direct=np.einsum('nckh,kh->nc',j,u)
    err1=maxabs(fd-direct)/max(1.,maxabs(direct))
    err2=maxabs(bp-fwd)/max(1.,maxabs(bp))
    assert err1<1.e-6 and err2<1.e-10
    return dict(finite_relative=err1,bp_relative=err2)


def train(audio,model):
    out={}
    import active_edit
    for (xt,y),(xv,yq),(base,yo) in speakers(raw_train(audio),'cal',audio):
        mu,sd=base.mean((0,1)),base.std((0,1))+1e-6
        x,xq,xo=[(z-mu)/sd for z in (xt,xv,base)]
        tag='direct' if model=='active' else 'adam'
        _,p,_=active_edit.timed(ENGINE,'audio',tag,[(xo,yo,None)]*3,13)
        src=means(snap(p,xo)[0],yo)
        for init in ('original','recurrent4'):
            q=p if init=='original' else updated(p,speaker_fit(p,source_stats(p,xo,yo),x,y,.03,4,True))
            z,j=jacobian(q,x)
            for lam in (.003,.03,.3,3.):
                for mode in ('teacher','4','12'):
                    for white in (0,1):
                        trial=step(q,j,z,y,lam,desired(y,mode,src),white)
                        key=f'{init}_{mode}_{lam}_{white}'
                        out.setdefault(key,[]).append(metric(trial,xq,yq))
    return {key:dict(hits=[r[0] for r in v],total=sum(r[0] for r in v),
                     ce=float(np.mean([r[1] for r in v]))) for key,v in out.items()}


def select(m,init):
    grid=json.loads((HERE/'tangent_loo.json').read_text())[m]
    name=min((key for key in grid if key.startswith(init+'_')),
             key=lambda key:(-grid[key]['total'],grid[key]['ce'],key))
    _,mode,lam,white=name.split('_')
    return mode,float(lam),int(white)


def evaluate(audio):
    from implicit import gates,infer
    (xs,ys,s),dev,(old,yo,so)=exp.load_data('audio',audio)
    rows=list(speakers(dev,'dev',audio))
    xq=np.concatenate([q for _,(q,_),_ in rows])
    yq=np.concatenate([y for _,(_,y),_ in rows])
    ao,an,_=gates(rows,xs,s,xq,old,so,'single')
    out={}
    for model in MODELS:
        p=params('audio',model)
        def data():
            z,(_,m,_,_)=forward(p,xs)
            return (means(xs,ys),means(m[:,:-1],ys)),means(z,ys)
        (stats,src),elapsed=measured(data)
        report=dict(verify=verify(p,xs[:7]),source_s=elapsed,source_bytes=cost([*stats,src]),
                    jacobian_bytes=30*10*33*16*8,delta_bytes=33*16*8,gram_bytes=300*300*8)
        for init in ('original','recurrent4'):
            mode,lam,white=select(model,init)
            candidates=[]
            for (x,y),_,_ in rows:
                def solve():
                    q=p if init=='original' else updated(p,speaker_fit(p,stats,x,y,.03,4,True))
                    z,j=jacobian(q,x)
                    return step(q,j,z,y,lam,desired(y,mode,src),white)
                q,tm=measured(solve)
                assert np.array_equal(q['out'],p['out']) and np.array_equal(q['bias'],p['bias'])
                candidates.append((q,tm))
            qs=[q for q,_ in candidates]
            local=[]
            for q,(_,(x,y),_) in zip(qs,rows):
                local.append(compare(q,x,y,snap(p,x)))
            z,msg,_=infer(p,qs,xq,an)
            zo,mo,_=infer(p,qs,old,ao)
            report[init]=dict(selected=[mode,lam,white],per_user=local,known=pooled(local),
                              unknown_new=pair(z,msg,snap(p,xq),yq),
                              unknown_old=pair(zo,mo,snap(p,old),yo),
                              times_s=[tm for _,tm in candidates])
        out[model]=report
    return out


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--audio',type=Path,default=ROOT.parent/'audio')
    parser.add_argument('--tune',action='store_true')
    args=parser.parse_args()
    with threadpool_limits(1):
        if args.tune:
            r={m:train(args.audio,m) for m in MODELS}
        else:
            r=evaluate(args.audio)
            r.update(code=digest(Path(__file__)),common=digest(HERE/'lifelong.py'),
                     route=digest(HERE/'implicit.py'),choice=digest(HERE/'tangent_loo.json'))
        print(json.dumps(r,allow_nan=False,indent=1))
