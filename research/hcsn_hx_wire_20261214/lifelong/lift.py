"""Local score lifting into a frozen 6-frame audio HX recurrence and head."""
from bridge import (np,ROOT,exp,params,threadpool_limits,measured,snap,forward,cost,
                    maxabs,raw_train,MODELS,argparse,json,digest,HERE,Path,H,
                    subset,compact,SEEDS)


def contrast(p,anchor):
    t,h=anchor.shape
    x=np.eye(t)[None]
    q=dict(p,win=anchor)
    z,j=compact(q,x)
    return (z@H).ravel(),j[:,:t*h]


def center(p,seed):
    a=seed.copy()
    steps=[]
    for i in range(30):
        r,j=contrast(p,a)
        steps.append(float(np.linalg.norm(r)))
        if steps[-1]<1.e-9:
            break
        dx=-np.linalg.lstsq(j,r,rcond=1e-11)[0].reshape(a.shape)
        for k in range(15):
            trial=a+2.**(-k)*dx
            z=snap(dict(p,win=trial),np.eye(len(a))[None])[0]
            if np.linalg.norm(z@H)<steps[-1]:
                a=trial
                break
        else:
            raise ValueError('No descending anchor update')
    else:
        raise ValueError('Residual is too large')
    g=j.reshape(9,*a.shape).sum(1)
    inverse=np.linalg.pinv(g,rcond=1e-10)
    if maxabs(g@inverse-np.eye(9))>1.e-7:
        raise ValueError('Head lacks a right inverse')
    return a,inverse,steps,np.linalg.svd(g,compute_uv=False)


def ridge(x,y):
    x=x.reshape(len(x),-1)
    mu=x.mean(0)
    sd=x.std(0)+1.e-8
    a=(x-mu)/sd
    label=np.eye(10)[y]
    w=np.linalg.solve(a.T@a/len(x)+.1*np.eye(a.shape[1]),a.T@label/len(x))/sd[:,None]
    return w,label.mean(0)-mu@w


def install(p,anchor,inverse,head,alpha):
    w,bias=head
    proj=alpha*H@inverse.T
    packed=np.vstack((w@proj,anchor+bias@proj))
    return dict(p,win=packed)


def expand(x):
    image=x.reshape(len(x),-1)
    return np.concatenate((np.broadcast_to(image[:,None],(len(x),6,64)),
                           np.broadcast_to(np.eye(6),(len(x),6,6))),axis=2)


def project(p,a):
    import flow
    m=snap(dict(p,win=a),np.eye(len(a))[None])[1][0,1:]
    h=m.shape[-1]
    l=np.tile(p['out'][:h]/len(a),(len(a),1))
    l[-h:]+=p['out'][h:]
    l=l@H
    key=m.reshape(-1)
    r=key@l+p['bias']@H
    # Orthogonal projection onto the exact zero contrast hyperplane.
    goal=(key-r@np.linalg.pinv(l)).reshape(m.shape)
    x=np.full(h,flow.D)
    slow=np.zeros(h)
    prev=np.zeros(h)
    drives=[]
    slack=[]
    for row in goal:
        next_x=flow.D+(row-(1-flow.RHO)*prev)*(flow.SCALE/flow.RHO)
        c,risk,_,_=flow.forces(x)
        reg=.65*(risk-flow.P0)
        v=((next_x-x)/flow.DT+(x-flow.D)+.8*(c-flow.C0)+reg-slow)/flow.DRIVE
        slack.append(1.-maxabs(v))
        if not (slack[-1]>0 and np.max(next_x)<5.):
            raise ValueError('Projected trajectory cannot be actuated')
        drives.append(np.arctanh(v)-prev@p['w']-p['b'])
        slow+=flow.DT*flow.RATE*(reg-slow)
        x,prev=next_x,row
    anchor=np.array(drives)
    residual,j=contrast(p,anchor)
    g=j.reshape(9,*anchor.shape).sum(1)
    inv=np.linalg.pinv(g,rcond=1e-10)
    if maxabs(g@inv-np.eye(9))>1e-8 or maxabs(residual)>1e-8:
        raise ValueError('Invalid output chart')
    return anchor,inv,dict(wire_adjustment=maxabs(m-goal),min_slack=float(min(slack)),
                            max_residual=maxabs(residual),readout_smin=float(np.linalg.svd(l,compute_uv=False)[-1]),
                            jacobian_singular=np.linalg.svd(g,compute_uv=False).tolist(),
                            inverse_max=maxabs(g@inv-np.eye(9)))


def assess(p,x,labels,ref,alpha):
    z=snap(p,x)[0]
    projected=((z@H)@H.T)/alpha
    deviation=np.max(np.abs(projected-(ref-ref.mean(1,keepdims=True))),axis=1)
    r=np.sort(ref,axis=1)
    sufficient=r[:,-1]-r[:,-2]>2.*deviation
    flips=z.argmax(1)!=ref.argmax(1)
    if np.any(flips&sufficient):
        raise AssertionError('Per-example margin implication failed')
    return dict(hits=int((z.argmax(1)==labels).sum()),flips=int(flips.sum()),
                sufficient=int(sufficient.sum()),max_error=float(deviation.max()))


def run(audio):
    (src,y,_),_,(old,yo,_)=exp.load_data('audio',audio)
    train,_,(digits,truth,_)=exp.load_data('digits')
    obs=expand(digits)
    out={}
    for model in MODELS:
        p=params('audio',model)
        before=snap(p,old)
        def fit():
            a,_,steps,_=center(p,src.mean(0)@p['win'])
            basis,inverse,stats=project(p,a)
            return basis,inverse,dict(stats,center_norms=steps)
        (a,inv,record),time=measured(fit)
        record.update(chart_s=time,chart_bytes=cost([a,inv]),adapter_bytes=(64+6)*16*8)
        for n in (6,30):
            records=[]
            for seed in SEEDS:
                x,t=subset(train,n,seed)
                head,dt=measured(lambda:ridge(x,t))
                ref=digits.reshape(len(digits),-1)@head[0]+head[1]
                row=dict(seed=seed,ridge_hits=int((ref.argmax(1)==truth).sum()),ridge_s=dt)
                for alpha in (.25,.01,.0001):
                    q,install_time=measured(lambda:install(p,a,inv,head,alpha))
                    data={'install_s':install_time}
                    for typ in ('float64','float32','float16'):
                        test=dict(q,win=q['win'].astype(typ).astype(float))
                        data[typ]=assess(test,obs,truth,ref,alpha)
                    row[str(alpha)]=data
                records.append(row)
            record[str(n)]=records
        assert all(np.array_equal(x,y) for x,y in zip(before,snap(p,old)))
        record['old_exact']=True
        out[model]=record
    return out


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--audio',type=Path,default=ROOT.parent/'audio')
    args=parser.parse_args()
    with threadpool_limits(1):
        r=run(args.audio)
        r.update(code=digest(Path(__file__)),common=digest(HERE/'bridge.py'))
        print(json.dumps(r,allow_nan=False,indent=1))
