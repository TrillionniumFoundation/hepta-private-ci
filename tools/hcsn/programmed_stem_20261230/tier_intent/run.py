"""Full CPU readback, compact counterfactuals and protected seven-task scores."""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse,json,math,sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tier_intent.compile import sources,materialize,require,digest,TAUS,SIZES,HERE
from intent.evaluate import read
from intent_field.field import features,weights,select,load_cached,drive
from hia_theta import ThetaMemory

ROOT=HERE.parent


def batch(data):
    rows,_=read(data)
    raw=[drive(text,load_cached()) for text,_ in rows]
    require(len(raw)==700 and sum(map(len,raw))==6414)
    return raw,np.array([r[1] for r in rows])


def pack(raw):
    # Group by word number, keeping a separate state for each sentence.
    lengths=np.array(list(map(len,raw)))
    ids=[np.flatnonzero(lengths>j) for j in range(max(lengths))]
    x=np.vstack([np.stack([raw[i][j] for i in indices]) for j,indices in enumerate(ids)])
    q=x.astype('<f4')/16
    u=np.zeros((len(q),32),'<f4')
    u[:,:7]=q
    u[:,7:14]=np.sqrt(1-q*q)
    return u,ids


def step(drive,dt,b,a):
    # NumPy F32 implementation of the current stable-gap model. No old source rewriting.
    z=.825-drive
    y=np.maximum(0,z)
    r=np.exp(-y)
    d=-np.expm1(-y)
    c=d*d*((469/2474)*(2+r)+(2944/11133)*(3+2*r+r*r))+(640/3711)*(y*(r*r)*(r*r)-d)
    p=(1+3*y)*np.exp(-3*y)
    h=np.where(z>=0,(.625+.5*y)*(r*r),1-.375*np.exp(2*np.minimum(z,0)))
    lam=.5+h
    eq=.5/lam
    steady=(3*np.clip(c,0,1)+9*np.clip(p,0,1)+4*eq*h)/16
    db=np.exp(-.75*dt)
    da=np.exp(-lam*dt)
    gap=(lam-.75)*dt
    near=np.abs(gap)<1e-4
    u=np.where(near,gap,0)
    integral=dt*np.where(near,db*(1+u*(-.5+u*(1/6-u/24))),
                  np.where(gap>=0,db,da)*(-np.expm1(-np.abs(gap))/np.where(near,1,np.abs(gap))))
    g=.1875*h*integral
    return db*b+g*a+(-np.expm1(-.75*dt)*steady-g*eq),da*a+(-np.expm1(-lam*dt)*eq)


def state(x,dt,ids,reset=False):
    b=np.full((len(ids[0]),x.shape[1]),.5,dtype='<f4')
    a=b.copy()
    offset=0
    out=np.empty_like(x)
    for active in ids:
        if reset:
            b.fill(.5)
            a.fill(.5)
        s=slice(offset,offset+len(active))
        b[active],a[active]=step(x[s],dt[s],b[active],a[active])
        out[s]=6*(b[active]-.375)
        offset+=len(active)
    require(offset==len(x) and np.isfinite(out).all() and out.min()>=-2.25 and out.max()<=3.75)
    require(a.min()>=0 and a.max()<=1)
    return out


def compact(x,ids,reset=False):
    u=.8*np.hstack([x[:,:7],-x[:,:7]])
    z=sum(state(u,np.full((len(x),1),v,dtype='<f4'),ids,reset) for v in TAUS)/len(TAUS)
    return (z[:,:7]-z[:,7:])*(4./6)


def forward(store,cfg,path,x,ids):
    used=[]
    log=[]
    with store.CheckpointReader(path,cache_chunks=2) as reader:
        def get(key):
            r=reader.tensors[key]
            v=reader.read_slice(key,0,r['numel']).reshape(r['shape'])
            require(digest(v.tobytes())==r['payload_sha256'] and key not in used)
            used.append(key)
            return v
        def affine(a,key):
            return (a@get(key+'.weight').T)+get(key+'.bias')
        h=affine(x,'input_projection')
        target=.8*np.hstack([x[:,:7],-x[:,:7]])
        for i in range(cfg.layers):
            b=f'blocks.{i}.'
            u=h/np.sqrt(np.mean(h*h,axis=1,keepdims=True)+cfg.rms_eps)
            drive=affine(u,b+'drive')
            err=float(np.max(np.abs(drive[:,:14]-target)))
            if i==0:
                require(err<1e-4)
            dt=affine(u,b+'time')
            dt=cfg.dt_min+(cfg.dt_max-cfg.dt_min)/(1+np.exp(-dt))
            require(np.max(np.abs(dt[:,:14]-TAUS[i%2]))<2e-6)
            mix=state(drive,dt,ids)
            del drive,dt
            gate=affine(u,b+'gate')
            require(not gate[:,:14].any())
            mix*=1/(1+np.exp(-gate))
            del gate,u
            delta=cfg.effective_residual_scale*affine(mix,b+'out')
            del mix
            require(np.isfinite(delta).all())
            log.append([err,float(np.max(abs(delta[:,:7]))),float(np.max(abs(delta[:,7:])))])
            h+=delta
            del delta
        outputs={k:affine(h,'heads.'+k) for k in cfg.heads}
        require(len(used)==len(reader.tensors) and all(np.isfinite(a).all() for a in outputs.values()))
        raw=np.hstack([outputs['PRED'],outputs['CTRL']])
        require(np.max(abs(raw[:,7]-raw[:,:7].mean(1)))<2e-6)
        pred=raw[:,:7].copy()
        return pred,dict(verified=len(used),max_drive_error=max(t[0] for t in log),
              last_drive_error=log[-1][0],min_peak_role_change=min(t[1] for t in log),
              min_peak_other_change=min(t[2] for t in log),
              all_outputs=digest(b''.join(outputs[k].tobytes() for k in sorted(outputs))))


def memory(values,ids,reset=False):
    count=len(ids[0])
    m=ThetaMemory(backend='hia48')
    output=[]
    at=0
    for group in ids:
        if reset:
            m.reset()
        b=np.full((count,8),.5)
        z=values[at:at+len(group)].astype(float)
        b[group,:7]+=z/8
        v=m.step(b,1.)[group]
        output.append(8*(v[:,:7]-v[:,7:8]))
        at+=len(group)
    return np.vstack(output),m.native_calls


def scores(values,ids):
    n=len(ids[0])
    peaks=np.full((n,7),-np.inf)
    acc=np.zeros((n,7))
    pos=0
    for j,idx in enumerate(ids):
        v=values[pos:pos+len(idx)].astype(float)*(1+.08*np.exp(-j/4))
        peaks[idx]=np.maximum(peaks[idx],v)
        acc[idx]+=v
        pos+=len(idx)
    return .72*peaks+.28*acc


def classify(s,raw):
    cut,mat=weights()
    phi=np.vstack([features(row,v,cut) for row,v in zip(raw,s,strict=True)])
    out=phi@mat[[0,3]].transpose(0,2,1)
    return np.array([[select(v) for v in pred] for pred in out],dtype='i1')


def grade(pred,y,ref):
    out={}
    for key,a,v in zip(('parent','both'),pred,ref,strict=True):
        out[key]=dict(correct=int(sum(a==y)),abstentions=int(sum(a<0)),hash=digest(a.tobytes()),
            different_from_compact=int(sum(a!=v)),new_correct=int(sum((a==y)&(v!=y))),
            regressed=int(sum((a!=y)&(v==y))),by_class=np.bincount(y[a==y],minlength=7).tolist())
    return out


def run(repo,data,size,scratch,keep=None):
    raw,y=batch(data)
    x,ids=pack(raw)
    with TemporaryDirectory(dir=scratch) as tmp:
        prog,store=sources(repo,Path(tmp))
        path=(keep if keep else Path(tmp))/size
        require(not path.exists())
        cfg,manifest=materialize(prog,store,size,path)
        dense,log=forward(store,cfg,path,x,ids)
        small=[raw[i] for i in (0,127,358,699)]
        piece,order=pack(small)
        checked,_=forward(store,cfg,path,piece,order)
        err=float(np.max(np.abs(scores(checked,order)-scores(dense,ids)[[0,127,358,699]])))
        require(err<1e-4)
    control=compact(x,ids)
    reset=compact(x,ids,True)
    scores_by_arm={}
    calls={}
    for name,v in [('compact',control),('dense',dense),('reset',reset)]:
        tail,calls[name]=memory(v,ids,name=='reset')
        scores_by_arm[name]=scores(.81*v+.19*tail,ids)
        scores_by_arm[name+'_no_theta']=scores(v,ids)
    p={k:classify(s,raw) for k,s in scores_by_arm.items()}
    results={k:grade(v,y,p['compact']) for k,v in p.items()}
    old=json.loads((ROOT/'intent_field/DEVELOPMENT.json').read_bytes())['stats']['outcomes']
    for arm in ('flat','transformer','sum','hia48'):
        results[arm]={k:old[arm]['base' if k=='parent' else k]['correct'] for k in ('parent','both')}
    passed=all(results['dense'][k]['correct']>max(results['compact'][k]['correct'],
        results['flat'][k],results['transformer'][k]) for k in ('parent','both'))
    return dict(preset=size,model=manifest,forward=log,second_batch_max_abs=err,
        maximum_token_delta=float(np.max(abs(dense-control))),
        maximum_pooled_delta=float(np.max(abs(scores_by_arm['dense']-scores_by_arm['compact']))),
        words=len(x),n=len(y),hia_calls=calls,results=results,passed=passed,authority='DENY_ALL',
        trained=False,code={f:digest(Path(__file__).with_name(f).read_bytes()) for f in ('compile.py','run.py','PROTOCOL_ZH.md')})


if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('repo',type=Path)
    args.add_argument('data',type=Path)
    args.add_argument('size',choices=SIZES)
    args.add_argument('--scratch',type=Path,default=Path.cwd())
    args.add_argument('--keep',type=Path)
    print(json.dumps(run(**vars(args.parse_args())),sort_keys=True,indent=1,allow_nan=False))
