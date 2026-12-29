"""Subpixel motion front end. All temporal fields use the original frozen matrices."""
from pathlib import Path
import sys,json
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.with_name('causal_motion_eval_20261229')))
import evaluate as old
import flow


def local(prev,cur):
    if prev.shape!=cur.shape or prev.shape[1:]!=(32,32,3):raise ValueError('frame shape')
    mid=(prev+cur)*.5
    b=cur-prev
    u=np.pad(mid,((0,0),(1,1),(1,1),(0,0)),mode='edge')
    dy=(u[:,2:,1:-1]-u[:,:-2,1:-1])*.5
    dx=(u[:,1:-1,2:]-u[:,1:-1,:-2])*.5
    w=1/np.sqrt(1+(b/.05)**2)
    def cov(a,c):
        return (w*a*c).reshape(-1,4,8,4,8,3).mean((2,4,5))
    diag=(1/64)**2
    yy,xx,yx=cov(dy,dy)+diag,cov(dx,dx)+diag,cov(dy,dx)
    fy,fx=cov(dy,b),cov(dx,b)
    det=xx*yy-yx*yx
    if np.any(det<=0):raise ValueError('gradient normal equation')
    z=np.stack((xx*fy-yx*fx,yy*fx-yx*fy),-1)/det[...,None]
    return np.clip(z,-3,3)


def events(x):
    raw=np.stack([local(x[:,j],x[:,j+1]) for j in range(3)],axis=1)
    energy=(raw**2).sum((1,-1))
    factor=(raw.sum(1)**2).sum(-1)/(3*energy+.03)
    if not (factor.min()>=0 and factor.max()<=1):raise ValueError('coherence')
    gain=np.broadcast_to(factor[...,None],raw[:,0].shape).reshape(len(x),32).copy()
    return raw.reshape(len(x),3,32)/3,gain


def tests():
    flow.tests()
    y,x=np.indices((32,32))
    patch=(x/31.)[None,:,:,None].repeat(3,axis=-1)
    plus=patch[:,:,np.minimum(x[0]+1,31)]
    result=local(patch,plus)
    old.check((result[...,1]>0).all() and (result[...,0]==0).all(),'sign')
    old.check(not local(patch,patch).any(),'flat')
    old.check(np.array_equal(local(plus,patch),-result),'reverse')
    e,g=events(np.repeat(patch[:,None],4,axis=1))
    old.check(not e.any() and not g.any(),'static')
    old.check(np.max(np.abs(local(patch,np.zeros_like(patch))))<=3,'clip')


def split(x,ev,gain,names,truth,trainmean,samples,sl):
    last=x[:,-1]
    def decode(field):
        return flow.decode(last,field)
    v=ev[:,0]/6+ev[:,1]/3+ev[:,2]/2
    anchor=np.repeat(last[:,None],4,axis=1)
    controls=dict(persist=anchor,train_mean=np.broadcast_to(trainmean,anchor.shape))
    for n,vel in [('direct',v),('latest',ev[:,2]),('median',np.median(ev,axis=1))]:
        controls[n]=decode(vel)
        controls[n+'_gated']=decode(gain*vel)
    def report(images):return {k:flow.metrics(a,truth,names) for k,a in images.items()}
    scores=report(controls)
    diag={}
    for name in old.SIZES:
        field=samples[name,'full'][sl]
        gated=gain*field
        out={'normal':decode(gated),'no_gate':decode(field),'zero':decode(0*field),
             'reset':decode(gain*samples[name,'reset'][sl]),'swap':decode(np.roll(gated,1,axis=0)),
             'same_gate_swap':decode(gain*np.roll(field,1,axis=0))}
        old.check(np.array_equal(out['zero'],anchor),'zero path')
        checks={k:float(np.abs(a-out['normal']).max()) for k,a in out.items() if k!='normal'}
        m=report(out)
        z=m['normal']
        function=all(checks[k]>1e-6 for k in ['zero','reset','swap','same_gate_swap'])
        utility=all(z['capture_mse'][n]<scores['persist']['capture_mse'][n] for n in names)
        utility=utility and all(a<b for a,b in zip(z['horizon_mse'],scores['persist']['horizon_mse']))
        stronger=all(z['capture_mse'][n]<=.99*r['capture_mse'][n]
                     for n in names for k,r in {**m,**scores}.items() if k!='normal')
        diag[name]=dict(scores=m,peak_differences=checks,function=function,utility=utility,
                        advantage=function and utility and stronger,
                        field_mae_before_gain=float(np.abs(field-v).mean()),
                        field_mae_after_gain=float(np.abs(gated-gain*v).mean()))
    return dict(baselines=scores,model=diag,gain_mean=float(gain.mean()),windows=len(x))


def run(source,subset):
    tests()
    r=old.load_motion()
    x,truth,names=old.inputs(source,subset)
    ev,gain=events(x)
    samples,raw=old.infer(ev,r)
    t=truth['train'].mean(axis=0)
    off=0
    results={}
    for k,n in names.items():
        s=slice(off,off+len(truth[k]))
        m=split(x[s],ev[s],gain[s],n,truth[k],t,samples,s)
        results[k]=m
        off+=len(truth[k])
        print(k,'controls',{a:b['mse'] for a,b in m['baselines'].items()})
        for a,b in m['model'].items():
            print(a,b['function'],b['utility'],b['advantage'],b['scores']['normal']['mse'],
                  b['scores']['normal']['capture_mse'],b['scores']['normal']['horizon_mse'])
    old.check(off==136,'coverage')
    return dict(subset_sha256=old.SUBSET,weights=old.PIN,physical=raw,results=results,
                numpy=np.__version__,training_steps=0,optimizer_steps=0)


if __name__=='__main__':
    if sys.argv[1:]==['--tests']:
        tests()
        sys.exit(0)
    raw=(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2])),sort_keys=True,
                    allow_nan=False,indent=2)+'\n').encode()
    f=HERE/'SUBPIXEL.json'
    if sys.argv[3:]==['--record']:
        with f.open('xb') as out:out.write(raw)
    old.check(f.read_bytes()==raw,'replay')
    print(old.sha(raw))
