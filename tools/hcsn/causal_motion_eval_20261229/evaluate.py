"""Measure the committed conditional-motion edit on the fixed DAVIS research subset."""
from pathlib import Path
import hashlib,json,os,sys,tempfile
import numpy as np
import flow
ROOT=Path(__file__).resolve().parent
MOTION=ROOT.with_name('causal_motion_20261229')
sys.path.insert(0,str(MOTION))
from assign import Native,key,get_stem,SIZES,check,sha

GIT_IDS={'ATTRIBUTION.md':'bc3d05582d7ee5375b5312cf121a31803cd66fb1',
         'UPSTREAM_README.md':'4b6880f483b6fc6105d1bc2927ea06e41b981ad4',
         'video_data.py':'18eeda8dde03884c096e37e1a2a529970ff924d9'}
SUBSET='411fb60aefa6047801adea783b5a24bdb56980abf57eb8b4e32898b04c2e1cdb'
PIN='5298b0f29ae113feab0a92286bd1e6451bf6c3c64161fc511cedb7e86a289426'


def inputs(folder,path):
    for name,git in GIT_IDS.items():
        b=(folder/name).read_bytes()
        check(hashlib.sha1(b'blob %d\0'%len(b)+b).hexdigest()==git,'upstream identity')
    sys.path.insert(0,str(folder.resolve()))
    from video_data import load_subset,SPLITS
    _,payload=load_subset(path,SUBSET)
    contexts=[]
    truth={}
    for split,names in SPLITS.items():
        rows=np.frombuffer(payload[split],np.uint8).reshape(len(names),24,32,32,3).astype(float)/255.
        w=np.stack([row[i:i+8] for row in rows for i in range(17)])
        truth[split]=w[:,4:].copy()
        contexts.append(w[:,:4].copy())
    return np.concatenate(contexts),truth,SPLITS


def load_motion():
    seal=(MOTION/'SHA256SUMS').read_bytes()
    check(sha(seal)==PIN,'sealed weights')
    for line in seal.decode().splitlines():
        h,file=line.split('  ')
        check(sha((MOTION/file).read_bytes())==h,'weight receipt')
    return json.loads((MOTION/'COMPILE.json').read_bytes())


def infer(x,receipts):
    raw={}
    samples={}
    for name in SIZES:
        st,manifest=get_stem(name)
        r=receipts[name]
        b=(MOTION/('motion_'+name+'.f32')).read_bytes()
        check(r['weights_sha256']==sha(b) and manifest['sha256']==r['source_sha256'],'identity')
        W=np.frombuffer(b,'<f4').reshape(32,st.d+1)
        n,t,_=x.shape
        with tempfile.TemporaryDirectory() as td:
            native=Native(td)
            for flag,hx in [('full',x),('reset',x[:,-1:])]:
                h=key(st,hx.astype(np.float32),native)[:,-1]
                v=h@W.T
                check(v.shape==(n,32) and np.isfinite(v).all(),'head')
                samples[name,flag]=v.astype(float)
            check(native.report['pairs']==2*n*(t+1)*st.layers*st.d,'dense coverage')
            check(native.report['source_sha256']==r['native']['source_sha256'],'HIA source')
        check(st.materialize()==manifest and sha(st.head.tobytes())==r['roles_sha256'],'unchanged')
        raw[name]=dict(native=native.report,original_unchanged=True,forward_events=2*n*(t+1),
                       motion_weights_sha256=sha(b),manifest_sha256=manifest['sha256'])
        print(name,native.report['pairs'],flush=True)
    return samples,raw


def calc(x,events,truth,names,trainmean,samples,s):
    n=len(truth)
    last=x[:,-1]
    exact=events[:,0]/6+events[:,1]/3+events[:,2]/2
    base={'persist':np.repeat(last[:,None],4,axis=1),
          'train_mean':np.broadcast_to(trainmean,truth.shape),
          'most_recent':flow.decode(last,events[:,-1]),
          'explicit':flow.decode(last,exact),
          'median':flow.decode(last,np.median(events,axis=1))}
    scores={k:flow.metrics(a,truth,names) for k,a in base.items()}
    diagnostics={}
    for name in SIZES:
        v=samples[name,'full'][s]
        variants={'normal':v,'reset':samples[name,'reset'][s],
                  'swap':np.roll(v,1,axis=0),'zero':np.zeros_like(v)}
        out={k:flow.decode(last,field) for k,field in variants.items()}
        check(np.array_equal(out['zero'],base['persist']),'zero decoder')
        sub={k:flow.metrics(a,truth,names) for k,a in out.items()}
        gaps={k:float(np.max(np.abs(out['normal']-a))) for k,a in out.items() if k!='normal'}
        f=sub['normal']
        effects=all(z>1e-6 for z in gaps.values())
        utility=all(f['capture_mse'][c]<scores['persist']['capture_mse'][c] for c in names)
        utility=utility and all(a<b for a,b in zip(f['horizon_mse'],scores['persist']['horizon_mse']))
        stronger=all(f['capture_mse'][c]<=.99*b['capture_mse'][c]
                     for c in names for k,b in {**scores,**sub}.items() if k!='normal')
        diagnostics[name]=dict(scores=sub,rgb_peak_differences=gaps,
                               field_mae_vs_formula=float(np.abs(v-exact).mean()),
                               field_peak_vs_formula=float(np.abs(v-exact).max()),
                               clip_count=int((np.abs(v)>1).sum()),field_values=v.size,
                               function=effects,utility=utility,advantage=effects and utility and stronger)
    return dict(baselines=scores,model=diagnostics,windows=n)


def run(source,subset):
    flow.tests()
    r=load_motion()
    contexts,truth,splits=inputs(source,subset)
    events=flow.encode(contexts)
    check(events.shape==(136,3,32) and np.max(np.abs(events))<=1,'events')
    # No truth or target statistics reach infer.
    samples,raw=infer(events,r)
    trainmean=truth['train'].mean(axis=0)
    i=0
    report={}
    for k,names in splits.items():
        n=len(truth[k])
        s=slice(i,i+n)
        report[k]=calc(contexts[s],events[s],truth[k],names,trainmean,samples,s)
        i+=n
    check(i==len(contexts),'coverage')
    print('test controls',{k:v['mse'] for k,v in report['test']['baselines'].items()})
    for k,z in report['test']['model'].items():
        print(k,z['function'],z['utility'],z['advantage'],z['scores']['normal']['capture_mse'],
              z['scores']['normal']['mse'],z['field_mae_vs_formula'])
    return dict(subset_sha256=SUBSET,frozen_motion=PIN,upstream=GIT_IDS,physical=raw,
                numpy=np.__version__,results=report,training_steps=0,optimizer_steps=0)


if __name__=='__main__':
    data=run(Path(sys.argv[1]),Path(sys.argv[2]))
    raw=(json.dumps(data,allow_nan=False,sort_keys=True,indent=2)+'\n').encode()
    saved=ROOT/'RESULTS.json'
    if sys.argv[3:]==['--record']:
        with saved.open('xb') as f:f.write(raw)
    check(raw==saved.read_bytes(),'replay')
    print('result',sha(raw))
