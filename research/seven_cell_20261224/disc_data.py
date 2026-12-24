"""Prepare paid decisions from public UCI data. Evaluation labels stay outside task fitting."""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import io
import json
import zipfile

import numpy as np

HERE=Path(__file__).resolve().parent
NAMES=("letter","sat","robot","wifi","image","drive","wave")
BASES=("l1","l2")
SHAPE=384
REF=128
CUT=288
FINAL=96
SEED=662311


def check(test,msg):
    if not test:
        raise ValueError(msg)


def load(path):
    return json.loads(path.read_bytes())


def h(raw):
    return sha256(raw).hexdigest()


def js(obj):
    return json.dumps(obj,separators=(",",":"),sort_keys=True,allow_nan=False).encode()+b"\n"


def archive(folder,name):
    dev=name in NAMES[:3]
    manifest=load(HERE/("disc_development.json" if dev else "disc_targets.json"))
    entry,=[v for v in manifest if v[0]==name]
    raw=(folder/(name+".zip")).read_bytes()
    check(len(entry)==4 and len(raw)==entry[1]<=33554432 and h(raw)==entry[2],"UCI origin")
    return zipfile.ZipFile(io.BytesIO(raw))


def lines(z,path):
    check(z.getinfo(path).file_size<64*1024**2,"size")
    return [s.strip() for s in z.read(path).decode("ascii").splitlines() if s.strip()]


def dataset(folder,name):
    with archive(folder,name) as z:
        if name=="letter":
            rows=[s.split(",") for s in lines(z,"letter-recognition.data")]
            col=0
            shape=20000,16
        elif name=="sat":
            rows=[s.split() for k in ("sat.trn","sat.tst") for s in lines(z,k)]
            col=-1
            shape=6435,36
        elif name=="robot":
            rows=[s.split(",") for s in lines(z,"sensor_readings_24.data")]
            col=-1
            shape=5456,24
        else:
            from disc_targets import parse
            rows,col,shape=parse(z,name)
    check((len(rows),len(rows[0])-1)==shape and
          all(len(z)==shape[1]+1 for z in rows),"dataset rows and features")
    return rows,col


def roster(n,name):
    order=np.random.default_rng(SEED+NAMES.index(name)).permutation(n)
    used=min(n//SHAPE,24)*SHAPE
    return order[:used].reshape(-1,SHAPE)


def features(rows,col,ids):
    raw=[rows[i] for i in ids]
    a=np.asarray([r[1:] if col==0 else r[:-1] for r in raw],dtype=np.float64)
    check(col in (-1,0) and np.isfinite(a).all(),"finite")
    lo=a[:REF].min(axis=0)
    extent=a[:REF].max(axis=0)-lo
    scaled=np.divide(a-lo,extent,out=np.zeros_like(a),where=extent!=0)
    return np.floor(np.clip(scaled,0,1)*4095+.5).astype(np.int64)


def labels(rows,col,ids):
    return np.asarray([rows[i][col].strip() for i in ids])


def nearest(x,refs,base):
    names,y=np.unique(refs,return_inverse=True)
    # Votes use only reference labels. Lexicographic ties retain the first label.
    def knn(v):
        diff=v[REF:,None]-v[None,:REF]
        distance=(abs(diff) if base=="l1" else diff*diff).sum(axis=2)
        rank=np.argsort(distance,axis=1,kind="stable")[:,:7]
        votes=np.zeros((len(rank),max(2,len(names))),dtype=np.int64)
        np.add.at(votes,(np.arange(len(rank))[:,None],y[rank]),1)
        counts=np.sort(votes,axis=1)
        prediction=names[np.argmax(votes,axis=1)]
        return prediction,counts[:,-1],counts[:,-1]-counts[:,-2],distance.min(axis=1)
    cheap,top,margin,nearest_distance=knn(x[:,::2])
    full=knn(x)[0]
    cutoff=sorted(nearest_distance[:96])[47]
    return cheap,full,top,margin,nearest_distance>cutoff


@dataclass
class Task:
    top:np.ndarray
    margin:np.ndarray
    far:np.ndarray
    a:np.ndarray
    b:np.ndarray
    cheap:np.ndarray
    full:np.ndarray

    def trace(self):
        return h(js([v.tolist() for v in (self.top,self.margin,self.far,self.a,self.b,self.cheap,self.full)]))


def task(x,public,base):
    check(len(x)==SHAPE and len(public)==CUT,"pre-evaluation prefix")
    cheap,full,top,margin,far=nearest(x,public[:REF],base)
    # The purchase policy never sees C correctness or either C predicted class.
    y=public[REF:]
    delta=(full[:len(y)]==y).astype(np.int64)-(cheap[:len(y)]==y).astype(np.int64)
    return Task(top,margin,far,delta[:96],delta[96:],cheap[-FINAL:],full[-FINAL:])


def panel(folder,name):
    rows,col=dataset(folder,name)
    order=roster(len(rows),name)
    tasks=[]
    for ids in order:
        x=features(rows,col,ids)
        y=labels(rows,col,ids[:CUT])
        tasks.append(tuple(task(x,y,b) for b in BASES))
    meta=dict(records=len(rows),tasks=len(tasks),width=len(rows[0])-1,
              order=h(order.astype("<i8").tobytes()),design=h(js([[x.trace() for x in t] for t in tasks])))
    return rows,col,order,tasks,meta
