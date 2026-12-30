"""Separate capture of observations, train-label editing, and evaluation from sealed votes."""
import io,json,sys,zipfile,math
from pathlib import Path
from hashlib import sha256
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from terminal_wire import need,receive
import phase_packets as packet
from sem_heads import (silhouettes,PHONES,PRECISION,contrast,raw_summary,audio_features,
                       empirical,one_solve)
KINDS=('image','speech')
SPLITS=('train','validation','test')
SHAPES={'image':(2048,256,256),'speech':(256,64,64)}
FILES={'image':'fashion_subset.zip','speech':'fsdd_subset.zip'}
SUBSETS={"image":"db5c13d3e8b857dce0afca031f3d981497070391b4dc88077aabc9f363189a84","speech":"a3b4cd020fba3a776e2a5ade622128e0dfabc9312881ffc92e2892cb4418cbf9"}
METHODS=('hand','prototype','ridge','majority','label_roll','input_roll','zero','random','raw')

def file_sha(p):
    return sha256(p.read_bytes()).hexdigest()

def field(folder,kind,split,what):
    # Read one named member, never a label by accident.
    p=folder/FILES[kind]
    need(file_sha(p)==SUBSETS[kind],'input archive')
    image=kind=='image'
    if what=='x':
        member='images.u8' if image else 'pcm.s16le'
        dtype='u1' if image else '<i2'
    elif what=='label':
        member='labels.u8' if image else 'digits.u8'
        dtype='u1'
    else:raise ValueError('key')
    with zipfile.ZipFile(p) as z:
        v=np.frombuffer(z.read(split+'.'+member),dtype=dtype)
    n=SHAPES[kind][SPLITS.index(split)]
    if what=='label':
        need(v.shape==(n,) and int(v.max())<10,'target shape')
        return v.astype(np.int64)
    return v.astype(np.float64).reshape(n,784 if image else 4096)/(255 if image else 32768)

def load_state(wire,kind,s):
    body=(wire/(kind+'_'+s+'.bin')).read_bytes()
    size=SHAPES[kind][SPLITS.index(s)]
    start=sum(SHAPES[kind][:SPLITS.index(s)])
    need(len(body)==size*192,'wire length')
    return np.stack([receive(body[192*i:192*(i+1)],kind,start+i) for i in range(size)])

def lock_weights(path,items):
    with path.open('xb') as f:np.savez(f,**items)
    with np.load(path,allow_pickle=False) as archive:
        need(set(items)==set(archive.files),'parameters')
        new={k:archive[k] for k in items}
    need(all(np.array_equal(new[k],v) and np.isfinite(v).all() for k,v in items.items()),'readback')
    return new

def stable_digest(params):
    h=sha256()
    for k,v in sorted(params.items()):
        h.update(k.encode()+b'\0'+str(v.shape).encode()+b'\0')
        h.update(np.ascontiguousarray(v,dtype='<f8').tobytes())
    return h.hexdigest()

def capture(data,wire,out):
    out.mkdir(mode=0o700)
    fixed=lock_weights(out/'hand.npz',dict(outlines=silhouettes(),phones=PHONES,precision=PRECISION))
    summaries={}
    votes={}
    features={}
    # Both manual paths fixed for every observation before reading the first train label.
    for kind in KINDS:
        for split in SPLITS:
            tag=kind+'_'+split
            state=load_state(wire,kind,split)
            if kind=='image':
                x=contrast(packet.legacy(packet.words(state)))
                logits=x@fixed['outlines'].T
            else:
                logits,x=audio_features(state,fixed['phones'],fixed['precision'])
            need(np.isfinite(logits).all() and np.isfinite(x).all(),'nonfinite')
            votes[tag+'_hand']=logits.argmax(1)
            features[tag]=x
    for kind in KINDS:
        y=field(data,kind,'train','label')
        x=features[kind+'_train']
        raw={k:raw_summary(kind,field(data,kind,k,'x')) for k in SPLITS}
        weights=lock_weights(out/(kind+'.npz'),dict(prototype=empirical(x,y),
                 ridge=one_solve(x,y),label_roll=empirical(x,np.roll(y,1)),
                 raw=empirical(raw['train'],y)))
        summaries[kind]=dict(used_train=len(y),dimension=x.shape[1],weights=stable_digest(weights),
            written={k:int(w.size) for k,w in weights.items()})
        majority=np.bincount(y,minlength=10).argmax()
        for j,split in enumerate(SPLITS):
            tag=kind+'_'+split
            f=features[tag]
            for key,m in weights.items():
                batch=raw[split] if key=='raw' else f
                votes[tag+'_'+key]=(batch@m.T).argmax(1)
            votes[tag+'_majority']=np.full(len(f),majority,dtype=np.int64)
            votes[tag+'_input_roll']=(np.roll(f,1,axis=0)@weights['prototype'].T).argmax(1)
            votes[tag+'_zero']=(np.zeros_like(f)@weights['prototype'].T).argmax(1)
            votes[tag+'_random']=np.random.default_rng(291231+j).integers(10,size=len(f))
    lock_weights(out/'votes.npz',votes)
    seal=dict(fixed=stable_digest(fixed),model=summaries,
        files={p.name:file_sha(p) for p in sorted(out.glob('*.npz'))},evaluation_label_reads=0,
        gradients=0,optimizers=0,linear_solves=2,seeded_baseline_only=True)
    (out/'seal.json').write_text(json.dumps(seal,sort_keys=True,indent=2)+'\n')
    return file_sha(out/'seal.json')

def grade(pred,y):
    count=np.bincount(y,minlength=10)
    good=(pred==y)
    raw=np.bincount(y[good],minlength=10)
    recall=raw/np.maximum(1,count)
    n=len(y)
    p=float(good.mean())
    z=1.959963984540054
    d=1+z*z/n
    c=(p+z*z/(2*n))/d
    h=z*math.sqrt((p*(1-p)+z*z/(4*n))/n)/d
    return dict(correct=int(good.sum()),total=n,accuracy=p,macro=float(recall[count>0].mean()),
                class_correct=raw.tolist(),wilson95=[max(0,c-h),min(1,c+h)])

def paired(a,b,y):
    w=int(np.sum((a==y)&(b!=y)))
    l=int(np.sum((b==y)&(a!=y)))
    k=min(w,l)
    n=w+l
    p=min(1.,2*sum(math.comb(n,i) for i in range(k+1))/(1<<n)) if n else 1.
    return dict(wins=w,losses=l,ties=int(len(y)-n),descriptive_sign_p=p)

def evaluate(data,out,pin):
    need(file_sha(out/'seal.json')==pin,'seal')
    seal=json.loads((out/'seal.json').read_bytes())
    need(set(seal['files'])=={'image.npz','speech.npz','votes.npz','hand.npz'},'file set')
    for k,h in seal['files'].items():need(file_sha(out/k)==h,'sealed file')
    with np.load(out/'votes.npz',allow_pickle=False) as z:v={k:z[k] for k in z.files}
    results={}
    for kind in KINDS:
        rows={}
        passes={'hand':True,'prototype':True}
        for split in SPLITS:
            y=field(data,kind,split,'label')
            pred={m:v[kind+'_'+split+'_'+m] for m in METHODS}
            need(all(len(a)==len(y) and a.min()>=0 and a.max()<10 for a in pred.values()),'predictions')
            scores={k:grade(a,y) for k,a in pred.items()}
            if split!='train':
                for m,controls in [('hand',['majority']),('prototype',['majority','label_roll','input_roll'])]:
                    q=scores[m]
                    passes[m]=passes[m] and q['macro']>=.2 and q['accuracy']>max([.1]+[
                        scores[c]['accuracy'] for c in controls])
            comparison={}
            for a,b in [('hand','majority'),('prototype','majority'),('prototype','label_roll'),
                ('prototype','input_roll'),('prototype','hand'),('prototype','raw'),('ridge','prototype')]:
                comparison[a+'_vs_'+b]=paired(pred[a],pred[b],y)
            rows[split]=dict(scores=scores,comparisons=comparison,class_size=np.bincount(y,minlength=10).tolist())
        results[kind]=dict(passes=passes,splits=rows)
    return dict(results=results,manual_digest=seal['fixed'],fitted=seal['model'],
         capture_seal=pin,gradients=0,numpy=np.__version__,adopted=False,
         independent_new_splits=False,evaluation_labels_in_predictor=False)

if __name__=='__main__':
    mode=sys.argv[1]
    if mode=='capture':
        print(capture(*(Path(k).resolve() for k in sys.argv[2:])))
    elif mode=='evaluate':
        print(json.dumps(evaluate(Path(sys.argv[2]),Path(sys.argv[3]),sys.argv[4]),
            sort_keys=True,indent=2,allow_nan=False))
    else:raise ValueError('mode')
