"""Direct assignment into an intact v2 HCSNStem. A page is a real PERC matrix, four logits."""
import sys,os,math,json,time
from pathlib import Path
from hashlib import sha256
os.environ['CUDA_VISIBLE_DEVICES']=''
os.environ['OPENBLAS_NUM_THREADS']='1'
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import torch
import sem_heads as design
from sem_frozen import load_state,field,grade,SPLITS,KINDS
import phase_packets as im
from slot_core import unpack
from phase_core import check,save_load
import version_probe
version_probe.torch=torch  # upstream helper expects binding by its worker
payload=version_probe.payload

N=120
T=5
J=24
OFF=16.
CENTER=.55
STEP=.18
INPUT_SCALE=.5
REFERENCE={"image":{"test":0.00005525659445888415,"validation":0.00005525587491895148},"speech":{"test":0.000055052568466095507,"validation":0.000054908166577002677}}

def temporal_stats(state):
    k,a=unpack(state)
    assert k.shape==a.shape
    energy=np.square(a)
    env=np.abs(a)
    frame=np.arange(64)
    span=env>=.04*np.maximum(env.max(axis=1)[:,None],1e-14)
    start=np.argmax(span,axis=1)
    end=64-np.argmax(span[:,::-1],axis=1)
    duration=np.where(span.any(1),end-start,0)
    rel=(frame[None,:]-start[:,None]+.5)/np.maximum(duration[:,None],1)
    active=(rel>=0)&(rel<1)&span
    zones=[(rel<.24)&active,(rel>=.24)&(rel<.76)&active,(rel>=.76)&active]
    def feature(v,z,w):
        return (v*z*w).sum(1)/np.maximum((z*w).sum(1),1e-14)
    onset,core,tail=zones
    hiss=k>=24
    low=np.minimum(k,38)/38.
    key=np.stack([duration,feature(hiss,onset,np.sqrt(env)),feature(hiss,tail,np.sqrt(env)),
                 feature(low,core,env),feature(low,tail,env),
                 feature(env,core,span)/np.maximum(env.max(1),1e-14)],axis=1)
    return key

def make_content(wire,kind,split):
    state=load_state(wire,kind,split)
    x=np.zeros((len(state),N))
    if kind=='image':
        p=im.legacy(im.words(state))
        x[:,:64]=design.contrast(p)@im.A.T
        w=design.silhouettes()@im.A.T
        b=np.zeros(10)
        ref=design.image_scores(p)
    else:
        ref,features=design.audio_features(state)
        key=temporal_stats(state)
        x[:,:110]=features[:,:110]
        x[:,110:116]=key*design.PRECISION/8
        proto=design.PHONES*design.PRECISION
        w=np.zeros((10,N))
        w[:,110:116]=16*proto
        b=-np.square(proto).sum(1)
    W=np.zeros((10,N))
    W[:,:w.shape[1]]=w
    actual=x@W.T+b
    check(np.max(np.ptp(actual-ref,axis=1))<1.e-10,'manual head math')
    return x,W,b,ref

def stream(x,curve):
    seq=np.zeros((len(x),6,32))
    a=seq[:,:T]
    a[:,:,:J]=INPUT_SCALE*x.reshape(-1,T,J)
    a[:,:,:J]-=curve[None,:,None]*np.power(a[:,:,:J],3)
    norm=np.square(a[:,:,:J]).sum(-1)
    check(norm.max()<=1+1e-12,'norm')
    a[:,:,J:J+T]=1-np.eye(T)
    a[:,:,J+T]=np.sqrt(np.maximum(1-norm,0.))
    check(np.max(abs(np.sum(a*a,2)-5))<1e-11 and not seq[:,-1].any(),'clock')
    return torch.from_numpy(seq.astype('<f4'))

def slopes(model,affine):
    # Central finite difference of an analytic scalar event response, no data.
    def response(k,u):
        y=torch.full((6,),OFF+CENTER,dtype=torch.float64)
        y[T]=CENTER
        y[k]=CENTER-u
        c=affine(.825-y,torch.zeros_like(y),model.config.dt_min,model.config.dt_max)
        b=model.config.initial_boundary
        a=model.config.initial_ready
        for i in range(6):
            b,a=c['db'][i]*b+c['g'][i]*a+c['rb'][i],c['da'][i]*a+c['ra'][i]
        return float(b)
    eps=1e-5
    gain=np.array([(response(k,eps)-response(k,-eps))*STEP/eps for k in range(T)])
    u=.25
    v=np.array([response(k,STEP*u)-response(k,-STEP*u) for k in range(T)])
    return gain,(v/gain-u)/u**3

def body(model,affine):
    config=model.config
    P=model.input_projection.weight.detach().double().numpy()
    d=config.width
    check(np.max(abs(P.T@P-(d/64)*np.eye(32)))<.0001,'projection condition')
    P=np.zeros_like(P)
    P[:32]=(math.sqrt(d)/8)*np.eye(32)
    L=(64/d)*math.sqrt(5./64+config.rms_eps)*P.T
    gain,curve=slopes(model,affine)
    check(np.all(abs(gain)>1e-5),'slope')
    items={'input_projection.weight':P.astype('<f4')}
    for j in range(config.layers):
        items['blocks.%d.out.weight'%j]=np.zeros((N,d),dtype='<f4')
        items['blocks.%d.out.bias'%j]=np.zeros(N,dtype='<f4')
    for name in ('drive','gate','time'):
        items['blocks.0.'+name+'.weight']=np.zeros((2*N,d),dtype='<f4')
        items['blocks.0.'+name+'.bias']=np.zeros(2*N,dtype='<f4')
    for i in range(N):
        t,k=divmod(i,J)
        for j,sgn in enumerate((1,-1)):
            items['blocks.0.drive.weight'][2*i+j]=-OFF*L[J+t]+sgn*STEP*L[k]
            items['blocks.0.drive.bias'][2*i+j]=.825-CENTER
            items['blocks.0.out.weight'][i,2*i+j]=sgn/(3*gain[t]*INPUT_SCALE*model.blocks[0].residual_scale)
    return items,gain.tolist(),curve

def write(model,items):
    m=dict(model.named_parameters())
    changed=0
    for k,v in items.items():
        dst=m[k][:len(v)]
        src=torch.from_numpy(v)
        check(src.shape==dst.shape and src.dtype==dst.dtype,'site')
        changed+=int((dst!=src).sum())
        dst.copy_(src)
        check(torch.equal(src,dst),'copy')
    return changed

def make_page(model,W,b):
    w=np.zeros((12,model.config.width),dtype='<f4')
    bias=np.zeros(12,dtype='<f4')
    w[:10,:N]=W
    bias[:10]=b
    return dict(w=w,b=bias)

def use_page(model,hidden,params):
    out=[]
    h=model.heads['PERC']
    for j in range(0,12,4):
        h.weight.copy_(torch.from_numpy(params['w'][j:j+4]))
        h.bias.copy_(torch.from_numpy(params['b'][j:j+4]))
        out.append(h(hidden))
    scores=torch.cat(out,dim=-1)
    check(not scores[:,10:].count_nonzero(),'extra rows')
    return scores[:,:10].double().numpy()

def transport(model,consume,seq,folder):
    # Reboot halfway, using only the persisted 24 boundary/ready pairs for the suffix.
    rows={k:[] for k in ('full','restart','reset','permuted')}
    depth=model.config.layers
    path=folder/'interrupt.tmp.npy'
    for i in range(0,len(seq),64):
        u=seq[i:i+64]
        a=consume(model,u)
        rows['full'].append(a['hidden'][:,-1].clone())
        start=consume(model,u[:,:3])
        saved=torch.stack([torch.stack(pair) for pair in start['state']]).numpy()
        with path.open('xb') as f:np.save(f,saved,allow_pickle=False)
        del start
        disk=np.load(path,allow_pickle=False)
        check(np.array_equal(disk,saved) and disk.shape[:2]==(depth,2),'snapshot')
        path.unlink()
        state=[tuple(p) for p in torch.from_numpy(disk)]
        rows['restart'].append(consume(model,u[:,3:],state)['hidden'][:,-1].clone())
        rows['reset'].append(consume(model,u[:,-1:])['hidden'][:,-1].clone())
        other=u.clone()
        other[:,:5,:J]=u[:,:5,:J].flip(1)
        other[:,:5,29]=u[:,:5,29].flip(1)
        rows['permuted'].append(consume(model,other)['hidden'][:,-1].clone())
    return {k:torch.cat(v) for k,v in rows.items()}

def same(a,b):
    return all(torch.equal(a['heads'][k],b['heads'][k]) for k in a['heads']) and torch.equal(
        a['hidden'],b['hidden']) and all(torch.equal(u,v) for x,y in zip(a['state'],b['state'])
            for u,v in zip(x,y))

def counts(actual,ref):
    return int((actual.argmax(1)!=ref.argmax(1)).sum())

@torch.inference_mode()
def run(version,wire,dataset,folder,size):
    sys.path.insert(0,str(version))
    from tools.hcsn.direct_stem_20261227 import consumer
    from tools.hcsn.direct_stem_20261227.upstream.model import affine_coefficients
    folder.mkdir(mode=0o700)
    start=time.monotonic()
    model,receipt=consumer.load_direct_stem(version/size)
    manifest=json.loads((version/size/'manifest.json').read_bytes())
    identity=payload(model,manifest)
    check(receipt['cpu_rng_unchanged'] and model.config.width>=2*N,'model')
    call=consumer.forward_checked
    updates,gain,curve=body(model,affine_coefficients)
    sentinel=stream(make_content(wire,'image','validation')[0][:3],curve)
    parent=call(model,sentinel)
    parameters=dict(model.named_parameters())
    old={k:parameters[k][:len(v)].numpy().copy() for k,v in updates.items()}
    for name in ('heads.PERC.weight','heads.PERC.bias'):old[name]=parameters[name].numpy().copy()
    save_load(folder,'base_rows',**old)
    patch=save_load(folder,'phase_rows',**updates)
    changed=write(model,patch)
    child=call(model,sentinel)
    before={k:int((child['heads'][k]!=y).sum()) for k,y in parent['heads'].items()}
    check(not same(parent,child),'causal effect of edit')
    write(model,old)
    check(same(parent,call(model,sentinel)) and payload(model,manifest)==identity,'rollback one')
    check(write(model,patch)==changed and same(child,call(model,sentinel)),'reload child')
    results={}
    for kind in KINDS:
        xt,w,b,_=make_content(wire,kind,'train')
        yt=field(dataset,kind,'train','label')
        proto=design.empirical(xt,yt)
        pages={'hand':save_load(folder,kind+'_hand',**make_page(model,w,b)),
               'prototype':save_load(folder,kind+'_prototype',**make_page(model,proto,np.zeros(10)))}
        majority=np.bincount(yt,minlength=10).argmax()
        groups={}
        for split in ('validation','test'):
            x,_,_,baseline=make_content(wire,kind,split)
            seq=stream(x,curve)
            states=transport(model,call,seq,folder)
            live=states['full'][:,:N].double().numpy()
            err=live-x
            logit={}
            scores={}
            for label,pg in pages.items():
                ref=baseline if label=='hand' else x@proto.T
                vals={key:use_page(model,h,pg) for key,h in states.items()}
                vals['ideal']=ref
                logit[label]=vals
            # Scoring uses previously exposed labels only after producing the five routes.
            y=field(dataset,kind,split,'label')
            for name,v in logit.items():
                scores[name]={k:grade(m.argmax(1),y) for k,m in v.items()}
                scores[name]['decision_differences']=counts(v['full'],v['ideal'])
                scores[name]['restarted_differences']=counts(v['full'],v['restart'])
                scores[name]['reset_unique']=int(len(set(v['reset'].argmax(1).tolist())))
                rel=abs(v['full']-v['ideal'])
                scores[name]['max_class_pair_drift']=float(np.ptp(v['full']-v['ideal'],axis=1).max())
                check(np.isfinite(rel).all(),'finite decisions')
            a=scores['hand']
            mark=float(np.mean(y==majority))
            passed=bool(a['decision_differences']<=len(y)*.01 and a['restarted_differences']==0 and
                      a['reset_unique']==1 and a['full']['accuracy']+.01>=a['ideal']['accuracy'] and
                      a['full']['accuracy']>mark)
            groups[split]=dict(scores=scores,input_count=len(x),feature_abs_max=float(abs(err).max()),
                  feature_rmse=float(np.sqrt(np.mean(err**2))),max_restart=float(
                      abs(states['full'][:,:N]-states['restart'][:,:N]).max()),
                  majority=mark,passes=passed and float(np.sqrt(np.mean(err**2)))<REFERENCE[kind][split])
        results[kind]=groups
    write(model,old)
    check(payload(model,manifest)==identity and same(parent,call(model,sentinel)),'restore all')
    return dict(size=size,profile=manifest['metadata']['schema'],payload=identity,torch=torch.__version__,
        layers=model.config.layers,total=receipt['assigned_scalars'],tensors=receipt['parameter_tensors'],
        body_changed=changed,body_written=sum(a.size for a in patch.values()),slopes=gain,cubic=curve.tolist(),
        sentinel_unrestored_head_differences=before,two_rollbacks=True,
        validation_and_test=results,passes=all(t['passes'] for v in results.values() for t in v.values()),
        readout_pages=3,training_steps=0,supervised_prototype_only=True,production=False,
        elapsed_seconds=time.monotonic()-start)
if __name__=='__main__':
    torch.set_num_threads(5)
    check(torch.version.cuda is None and not torch.cuda.is_available(),'CPU only')
    res=run(*(Path(s).resolve() for s in sys.argv[1:5]),sys.argv[5])
    print(json.dumps(res,sort_keys=True,indent=2,allow_nan=False))
