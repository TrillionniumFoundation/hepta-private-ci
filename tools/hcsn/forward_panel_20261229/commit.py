"""Bind all 15 possible next decisions before observing the next four events."""
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys
import tempfile
import numpy as np
from .native import Native
from ..stem_host_20261228.model import Stem
from ..owner_tick_20261228.native import Native as Previous
from ..standalone_20261228.hcsn import require

Q=1<<24
METHODS=['direct','parent','last','marginal','conditional','readonly','previous']
REPOS=["rails/rails","kubernetes/kubernetes","nodejs/node","denoland/deno","vitejs/vite","vuejs/core","facebook/react","redis/redis","elastic/elasticsearch","neovim/neovim","home-assistant/core","llvm/llvm-project","pytorch/pytorch","microsoft/vscode","rust-lang/rust","tensorflow/tensorflow","huggingface/transformers","apache/airflow","django/django","openjdk/jdk","apache/spark","vercel/next.js","python/cpython","golang/go","grafana/grafana","docker/compose","NixOS/nixpkgs","godotengine/godot","scikit-learn/scikit-learn","pandas-dev/pandas","numpy/numpy","microsoft/TypeScript","apache/kafka","angular/angular","torvalds/linux","spring-projects/spring-boot"]
FREEZE='2a4e116267d096f2f62c460d798ad1f142913364'


def select(raw):
    result=[]
    for name in REPOS:
        pages=raw[name]
        if len(pages)!=2 or None in pages:
            result.append(dict(repo=name,missing='page'))
            continue
        seen=defaultdict(set)
        for page in pages:
            for rid,flow,t,state in page:
                seen[rid].add((flow,t,state))
        by=defaultdict(list)
        for rid,values in seen.items():
            if len(values)!=1: continue
            flow,t,state=next(iter(values))
            if state in ['failure','success']:
                by[flow].append((t,rid,int(state=='success')))
        for flow,rows in by.items():
            times=Counter(t for t,_,_ in rows)
            by[flow]=sorted(x for x in rows if times[x[0]]==1)
        chosen=sorted([k for k in by if len(by[k])>=16],key=lambda k:(-len(by[k]),k))[:3]
        if not chosen:
            result.append(dict(repo=name,missing='insufficient history'))
        for flow in chosen:
            result.append(dict(repo=name,workflow=flow,count=len(by[flow]),history=by[flow][-16:]))
    return result


def binary_prefixes():
    for length in range(4):
        yield from product((0,1),repeat=length)


def windows(panel):
    return sorted({tuple(([row[-1] for row in r['history']]+list(prefix))[-16:])
                   for r in panel if 'history' in r for prefix in binary_prefixes()})


def encode(y):
    require(len(y)==16 and set(y)<={0,1},'history')
    i=np.arange(16)
    obs=np.column_stack([2*np.asarray(y)-1,i%3-1,2*(i%2)-1,(i%5==0)])
    costs=(3*i[:,None]+7*np.arange(4))%17/16.
    legal=((i[:,None]+np.arange(4))%3!=0)&(i[:,None]%7!=0)
    u=np.column_stack([obs,abs(obs),costs,legal]).astype('<f4')
    z=np.column_stack([u,np.sqrt(1-u*u)])
    return (np.rint(z.astype(float)*Q)/Q).astype('<f4')


def ratio(y):
    observed=[b for a,b in zip(y,y[1:]) if a==y[-1]]
    return 18*sum(observed)+4*(sum(y)+1),18*(4+len(observed))


def quant(x):
    require(np.isfinite(x).all() and abs(x).max()<=8,'Q24')
    return np.rint(x.astype(float)*Q).astype('<i8')


def project(row,h):
    w=quant(row)
    require(int(abs(h).max())*int(abs(w[:-1]).max())*len(h)+Q*abs(int(w[-1]))<2**63,'overflow')
    total=int(w[:-1]@h)+int(w[-1])*Q
    return (1 if total>=0 else -1)*(abs(total)//Q)


def clip(p):
    return min(1.,max(0.,p))


def token(y):
    return ''.join(map(str,y))


def table(model_root,raw,out,rows):
    panel=select(json.loads(raw.read_bytes()))
    out.mkdir(parents=True,exist_ok=True)
    rows.mkdir(parents=True,exist_ok=True)
    keys=windows(panel)
    m=Stem(model_root)
    with np.load(model_root/'packed/0.1B/factors.npz',allow_pickle=False) as data:
        w=data['heads.PRED.weight'][0]
        base=np.r_[w,data['heads.PRED.bias'][0]]
    db={}
    with tempfile.TemporaryDirectory() as tmp:
        build=Native(tmp)
        olddir=Path(tmp)/'old'
        olddir.mkdir()
        previous=Previous(olddir)
        bank=[previous.apply(w,.5,k) for k in range(5)]
        for start in range(0,len(keys),24):
            block=keys[start:start+24]
            hidden,heads,end=m.forward(np.stack(list(map(encode,block))))
            for y,h0 in zip(block,hidden[:,-1]):
                h=quant(h0)
                p,d=ratio(y)
                child=build.apply(w,.5,p,d)
                check=np.r_[w/np.float32(4),np.float32((d+6*p)/(8*d))]
                require(child.tobytes()==check.tobytes(),'wrong words')
                index=f'{p}_{d}.f32'
                (rows/index).write_bytes(child.tobytes())
                actual=np.frombuffer((rows/index).read_bytes(),dtype='<f4')
                before=project(base,h)
                edited=project(actual,h)
                earlier=project(bank[sum(y[-4:])],h)
                predictions=[clip(edited/Q),clip(before/Q),y[-1],(sum(y)+1)/18,p/d,
                             clip(before/(4*Q)+.75*p/d),clip(earlier/Q)]
                db[token(y)]=[edited,before,earlier,p,d,predictions,
                              sha256(actual.tobytes()).hexdigest(),sha256(h.tobytes()).hexdigest()]
    result=dict(protocol=FREEZE,source=sha256(Path(__file__).read_bytes()).hexdigest(),
                raw_sha256=sha256(raw.read_bytes()).hexdigest(),build=build.report,
                numpy=np.__version__,identity=m.last_digest,batch=24,
                fields=['direct_q24','parent_q24','previous_q24','numerator','denominator',
                        'probabilities','row_sha256','hidden_sha256'],
                methods=METHODS,panel=panel,forecasts=db)
    (out/'PREDICTIONS.json').write_text(json.dumps(result,separators=(',',':'))+'\n')
    print(json.dumps(dict(repos=len({r['repo'] for r in panel if 'history' in r}),
                          streams=sum('history' in r for r in panel),
                          nodes=len(db),patches=len(set((x[3],x[4]) for x in db.values())),
                          digest=m.last_digest,document=sha256((out/'PREDICTIONS.json').read_bytes()).hexdigest())))


if __name__=='__main__':
    table(*map(Path,sys.argv[1:]))
