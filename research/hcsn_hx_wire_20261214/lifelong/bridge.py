"""Few-shot cross-modal hidden transfer. The audio HX head and recurrence never change."""
from fast import (np,ROOT,exp,params,threadpool_limits,measured,snap,forward,
                  cost,compare,pair,maxabs,raw_train,MODELS,argparse,json,digest,
                  HERE,Path,means,metric,layer,ENGINE,compact,cho_factor,cho_solve,H)
from lifelong import flat,readout
from scipy.special import softmax

SEEDS=(613,617,619,631,641)


def windows(x):
    # Valid 3 x 8 patch windows, plus one position coordinate per audio frame.
    patches=np.stack([x[:,j:j+6] for j in range(3)],axis=2).reshape(len(x),6,24)
    return np.concatenate((patches,np.broadcast_to(np.eye(6),(len(x),6,6))),axis=2)


def source(p,x,y):
    return means(x,y)@p['win'],means(snap(p,x)[0],y)


def design(p,x,y,drives,lam=.1):
    x=x[:,:,:24]
    mu=x.mean(0)
    y=drives[y]
    v=y.mean(0)
    a,b=flat(x-mu),flat(y-v)
    w=np.linalg.solve(a.T@a/len(a)+lam*np.eye(24),a.T@b/len(a))
    return dict(p,win=np.vstack((w,v-mu@w)))


def solve(p,x,y,target,lam,scale):
    z,a=compact(p,x)
    a=a[:,:p['win'].size]
    rhs=((target[y]-z)@H).ravel()
    if scale:
        sq=np.mean(a*a,axis=0)
        norm=1./np.sqrt(sq+.01*sq.mean())
        a=a*norm
    gram=a.T@a
    gram.flat[::len(gram)+1]+=lam*np.trace(gram)/len(gram)
    d=cho_solve(cho_factor(gram,check_finite=False),a.T@rhs,check_finite=False)
    if scale:
        d=d*norm
    return dict(p,win=p['win']+d.reshape(p['win'].shape))


def frozen_bp(p,x,y,steps,lr):
    q=dict(p,win=p['win'].copy())
    mom,vel=[dict(win=np.zeros_like(q['win'])) for _ in range(2)]
    for i in range(1,steps+1):
        z,tape=forward(q,x)
        grad=softmax(z,axis=1)
        grad[np.arange(len(y)),y]-=1.
        du=ENGINE.backward(q['w'],tape[2],(grad/len(y))@q['out'].T)
        exp.adam(q,dict(win=flat(x).T@flat(du)),mom,vel,i,lr=lr)
    return q


def subset(train,n,seed):
    x,y,_=train
    rng=np.random.default_rng(seed)
    idx=np.concatenate([rng.permutation(np.flatnonzero(y==i))[:n] for i in range(10)])
    return x[idx],y[idx]


def tune(audio):
    from sklearn.datasets import load_digits
    raw,y,_=raw_train(audio)
    raw=(raw-raw.mean((0,1)))/(raw.std((0,1))+1e-6)
    data=load_digits()
    src=data.images[:760]
    mu,sd=src.mean((0,1)),src.std((0,1))+1e-6
    train=((src-mu)/sd,data.target[:760],None)
    test=windows((data.images[760:1078]-mu)/sd)
    labels=data.target[760:1078]
    out={}
    for model in MODELS:
        p=params('audio',model)
        d,teacher=source(p,raw,y)
        out[model]={}
        for n in (6,30):
            pairs=[]
            for seed in (71,73):
                tx,ty=subset(train,n,seed)
                x=windows(tx)
                q=design(p,x,ty,d)
                row=dict(initial=metric(q,test,labels))
                for lam in (.003,.03,.3,3.):
                    for scale in (0,1):
                        trial=solve(q,x,ty,teacher,lam,scale)
                        row[f'solve_{lam}_{scale}']=metric(trial,test,labels)
                for lr in (.0001,.001,.005,.02):
                    trial=frozen_bp(q,x,ty,16,lr)
                    row[f'bp_{lr}']=metric(trial,test,labels)
                for lam in (.01,.1,1.):
                    row[f'head_{lam}']=metric(readout(q,x,ty,lam),test,labels)
                pairs.append(row)
            out[model][str(n)]={k:[a[k] for a in pairs] for k in pairs[0]}
    return out


def select(model,n,which):
    choices=json.loads((HERE/'bridge_train.json').read_text())[model][str(n)]
    def score(name):
        q=np.array(choices[name])
        return (-q[:,0].sum(),q[:,1].sum(),name)
    return min((k for k in choices if k.startswith(which+'_')),key=score)


def run(audio):
    (src,ys,_),_,(old,yo,_)=exp.load_data('audio',audio)
    train,_,(digits,truth,_)=exp.load_data('digits')
    xt=windows(digits)
    out={}
    rng=np.random.default_rng(929399)
    for model in MODELS:
        p=params('audio',model)
        old_ref=snap(p,old)
        (drives,teacher),src_time=measured(lambda:source(p,src,ys))
        report=dict(source_s=src_time,source_bytes=cost([drives,teacher]),
                    original_correct=int((old_ref[0].argmax(1)==yo).sum()))
        for n in (6,30):
            _,lam,white=select(model,n,'solve').split('_')
            lr=float(select(model,n,'bp').split('_')[1])
            reg=float(select(model,n,'head').split('_')[1])
            rows=[]
            for seed in SEEDS:
                raw,y=subset(train,n,seed)
                x=windows(raw)
                def estimate(which):
                    trial=design(p,x,y,drives)
                    if which=='solve':
                        return solve(trial,x,y,teacher,float(lam),int(white))
                    if which=='bp':
                        return frozen_bp(trial,x,y,16,lr)
                    if which=='head':
                        return readout(trial,x,y,reg)
                    return trial
                row={}
                for method in rng.permutation(['initial','solve','bp','head']):
                    q,dt=measured(lambda:estimate(method))
                    assert np.array_equal(q['w'],p['w'])
                    if method!='head':
                        assert np.array_equal(q['out'],p['out']) and np.array_equal(q['bias'],p['bias'])
                    z,m=snap(q,xt)
                    marg=flow_margin(m)
                    row[method]=dict(time_s=dt,hits=int((z.argmax(1)==truth).sum()),
                                     bytes=cost([q['win']])+(cost([q['out'],q['bias']]) if method=='head' else 0),
                                     any_cross=int((marg.min((1,2))<=0).sum()))
                rows.append(row)
            report[str(n)]=dict(lam=float(lam),white=int(white),bp_lr=lr,head_reg=reg,
                                seeds=list(SEEDS),rows=rows)
        assert all(np.array_equal(x,y) for x,y in zip(old_ref,snap(p,old)))
        out[model]=dict(report,old_exact=True)
    return out


def flow_margin(m):
    return .32+.25*(m[:,1:]-.35*m[:,:-1])/.65


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--audio',type=Path,default=ROOT.parent/'audio')
    parser.add_argument('--tune',action='store_true')
    args=parser.parse_args()
    with threadpool_limits(1):
        r=tune(args.audio) if args.tune else run(args.audio)
        if not args.tune:
            r.update(code=digest(Path(__file__)),common=digest(HERE/'fast.py'),
                     choice=digest(HERE/'bridge_train.json'))
        print(json.dumps(r,allow_nan=False,indent=1))
