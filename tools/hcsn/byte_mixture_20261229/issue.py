"""Physical mixture experiment. The forecasting protocol is locked independently of this run."""
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
import json,sys,zipfile,math
import numpy as np
from ..byte_physical_20261229.issue import (source,reference,Experts,Core,credit,dump,fingerprint,
    segments,encode,need,softmax)
from ..byte_universal_20261229.model import Model,Cell,ARMS
DOC=Path(__file__).resolve().parents[3]/'research/hcsn_byte_mixture_20261229'
LOCK='0ef20cbb44f8b4325cbf5666b8590f0308049f95c6ad014efe20b07024570a99'
PLAN='c7d78f17634fd3b92bcf6a03b22efe167a0fb40518d9284a8c16c615ed304e4a'
METHODS=('order2','order6','event','native','maturity','mean','wb','equal','bayes','share','grid','ema')
GRID=np.array([(a,b,c,8-a-b-c) for a in range(9) for b in range(9-a)
               for c in range(9-a-b)],dtype=float)
GRID=(64*GRID+1)/516
NEED=('native','maturity','mean','wb')

def lock():
    need(fingerprint((DOC/'LOCK.json').read_bytes())==LOCK and
         fingerprint((DOC/'PLAN.md').read_bytes())==PLAN,'plan')
    return json.loads((DOC/'LOCK.json').read_bytes())

def panel(file):
    z=lock()
    need(fingerprint(file.read_bytes())==z['sha256'],'zip')
    with zipfile.ZipFile(file) as f:
        cats={}
        for line in f.read('brown/cats.txt').decode().splitlines():
            k,g=line.split()
            cats.setdefault(g,[]).append(k)
        selected=[(g,k) for g in sorted(cats) for k in sorted(cats[g],
           key=lambda h:sha256(f'hepta-mixture-v1/{g}/{h}'.encode()).digest())[:4]]
        need(len(cats)==15 and len(selected)==60 and sum(map(len,cats.values()))==500,'selection')
        for (g,k),r in zip(selected,z['panel'],strict=True):
            raw=f.read('brown/'+k)
            need((g,k)==(r['group'],r['entry']) and fingerprint(raw)==r['sha256'],'source')
            words=raw.split()
            need(all(b'/' in w for w in words),'missing tag')
            clean=b' '.join(w.rsplit(b'/',1)[0] for w in words)
            index=(len(clean)-385)//2
            need(index>=0,'length')
            yield clean[index:index+385]

def bayes(p):
    # rows are individual strategy likelihoods indexed by step, then by strategy.
    need(p.ndim==2 and np.isfinite(p).all() and 0<p.min() and p.max()<=1,'domain')
    n,m=p.shape
    post=np.full((n+1,m),1./m)
    predictive=np.zeros(n)
    for i in range(n):
        z=post[i]*p[i]
        predictive[i]=z.sum()
        post[i+1]=z/predictive[i]
    loss=-np.log(predictive).cumsum()
    independent=np.log(p).cumsum(0)
    gap=loss+independent.max(1)
    joint=np.logaddexp.reduce(independent,axis=1)-math.log(m)
    err=float(np.max(abs(loss+joint)))
    need(err<8.e-10 and gap.max()<=math.log(m)+8.e-10,'joint probability')
    return predictive,post[:-1],dict(max_error=err,max_excess=float(gap.max()),limit=math.log(m),prefixes=n)

def mix(p):
    p4=p[:,:4]
    marginal,prior,stats=bayes(p4@GRID.T)
    m=prior@GRID
    need(np.max(abs((m*p4).sum(1)-marginal))<1.e-13 and m.min()>=1/516-1.e-14,'simplex')
    _,cheap=credit(p4)
    x=np.zeros((len(p),16),dtype='<f4')
    ll=np.log(p4)
    z=np.zeros_like(p4)
    z[1:]=np.clip(.5*(ll-ll.mean(1,keepdims=True))[:-1],-1.,1.)
    x[:,:4]=z
    x[:,4:8]=np.log(m)/8
    fast=z.copy()
    slow=z.copy()
    for i in range(1,len(z)):
        fast[i]=(fast[i-1]+z[i])*.5
        slow[i]=(7*slow[i-1]+z[i])*.125
    ema=softmax(np.log(m)-(fast-slow)/16)
    result=np.column_stack([p,cheap[:,4:7],marginal,(ema*p4).sum(1)])
    need(len(METHODS)==result.shape[1] and abs(x).max()<1.00001,'layout')
    return encode(x),result,stats

def run(tab,core,universal,sequence):
    cell=Cell(universal)
    reader=Experts(tab,core)
    indices=[ARMS.index(k) for k in NEED]
    observed=[]
    for j in range(len(sequence)-1):
        a=sequence[j]
        reader.accept(a)
        cell.consume(a)
        ref=reader.issue()
        prediction=cell.issue()
        y=sequence[j+1]
        report=cell.score(prediction,y)
        observed.append([*ref(y)[:3],*[math.exp(-report[i]) for i in indices]])
    return mix(np.stack(observed))

def generate(base,previous,archive,folder):
    folder.mkdir(exist_ok=False)
    original=source(base,11)[:8]
    old=set(segments(previous))
    table=reference(original)
    frames=[]
    probs=[]
    stats=[]
    matches=0
    with TemporaryDirectory() as tmp:
        core=Core(tmp,folder/'decay.bin')
        uni=Model(Path(tmp))
        for i,seq in enumerate(panel(archive)):
            matches+=int(seq in old or any(seq in chap for chap in original))
            x,p,row=run(table,core,uni,seq)
            cut=96*(i%3+1)
            suffix=bytes(y^27 for y in seq[cut+1:])
            y,q,_=run(table,core,uni,seq[:cut+1]+suffix)
            need(np.array_equal(x[:cut+1],y[:cut+1]) and np.array_equal(p[:cut],q[:cut]),'suffix')
            frames.append(x)
            probs.append(p)
            stats.append(row)
    paths={}
    for k,v in [('frame',frames),('prob',probs)]:
        f=folder/(k+'.npy')
        np.save(f,np.stack(v),allow_pickle=False)
        paths[k]=fingerprint(f.read_bytes())
    r=dict(plan=PLAN,source=LOCK,inputs=paths,exact_matches=matches,segments=len(stats),strategies=len(GRID),
           max_error=max(t['max_error'] for t in stats),max_excess=max(t['max_excess'] for t in stats),
           limit=math.log(len(GRID)),prefixes=sum(t['prefixes'] for t in stats),cuts=len(stats),
           native27=uni.receipt,cost27_including_suffix=uni.stats,native24=core.receipt,cost24_including_suffix=core.n)
    dump(folder/'SEAL.json',r)
    print(json.dumps({k:v for k,v in r.items() if not isinstance(v,dict)}))

def load(root):
    r=json.loads((root/'SEAL.json').read_bytes())
    need(r['plan']==PLAN and r['source']==LOCK and r['segments']==60 and r['prefixes']==23040,'case')
    files=[root/'frame.npy',root/'prob.npy']
    need(all(fingerprint(f.read_bytes())==r['inputs'][f.stem] for f in files),'inputs')
    return tuple(np.load(f,allow_pickle=False) for f in files)

if __name__=='__main__':generate(*map(Path,sys.argv[1:]))
