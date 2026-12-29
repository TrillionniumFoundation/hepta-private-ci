"""0.1B interior edits and Q40 memory, CPU only. No corpus, framework, network or HIA runtime."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import json
import math
import re
import struct
import sys

import numpy as np

ROOT=Path(__file__).resolve().parent
BINDING='0724ad1cf54261d689717dfc5bb74b36728191da65a96753b4d45a6371a1c840'
SCALE=1<<40
HEADER=struct.Struct('<8s32s4Q6h32s')
FRAME_SIZE=HEADER.size+12*1024*8+32
LIVE=slice(384,432)
D0='blocks.0.drive.weight'
T0='blocks.0.time.weight'
ENC=np.array([[1 if v&(1<<k) else -1 for k in range(4)] for v in range(16)]+[[0]*4],dtype='<i8')
CHANNEL=np.arange(48)//2%4
SIGN=(1-2*(np.arange(48)%2))[:,None]


def require(valid,why):
    if not valid:
        raise ValueError(why)


def digest(a):
    return sha256(np.ascontiguousarray(a).data).hexdigest()


def file_sha(p):
    return sha256(p.read_bytes()).hexdigest()


def verify_assets():
    data=(ROOT/'ASSETS.json').read_bytes()
    require(sha256(data).hexdigest()==BINDING,'asset manifest mismatch')
    items=json.loads(data)
    for name,meta in items.items():
        path=ROOT/name
        require(path.resolve().is_relative_to(ROOT) and not path.is_symlink()
                and path.stat().st_size==meta['bytes'] and file_sha(path)==meta['sha256'],
                'asset mismatch '+name)
    return items


ASSETS=verify_assets()
sys.path.insert(0,str(ROOT))
from _carry.stem_host_20261228.model import Stem
from _carry.standalone_20261228 import hcsn as base


def words(text):
    return re.findall('[a-z0-9]+',text.lower().replace("'","").replace('’',''))


def features(texts):
    require(type(texts) is list and 1<=len(texts)<=64 and
            all(type(s) is str and s.strip() and len(s)<=4096 for s in texts),'expected 1..64 short strings')
    aliases={}
    index={}
    for raw in (ROOT/'vocabulary.tsv').read_text(encoding='utf-8').splitlines():
        key,names=raw.split('\t')
        index[key]=len(index)+1
        for term in names.split('|'):
            aliases.setdefault(tuple(words(term)),set()).add(index[key])
    width=max(map(len,aliases))
    x=np.zeros((len(texts),75))
    x[:,0]=1.
    for j,s in enumerate(texts):
        seq=words(s)
        for left in range(len(seq)):
            for right in range(left+1,min(len(seq),left+width)+1):
                for k in aliases.get(tuple(seq[left:right]),()):
                    x[j,k]=1.
        for cause,consequence in [('atm','withdraw'),('cheque','cash')]:
            if x[j,index[cause]]:
                x[j,index[consequence]]=1.
    x[:,-1]=np.sqrt(75.-np.sum(x*x,axis=1))
    return x


def bounded(value,n,name):
    require(type(value) is int and 0<=value<n,name)
    return value


class Machine(Stem):
    def __init__(self):
        super().__init__(ROOT,'0.1B','first')
        self.record=json.loads((ROOT/'interior/BUILD.json').read_bytes())['manifest']
        require(self.expected==self.record['parent'] and len(self.tensors)==208,'parent')
        self.categories=json.loads((ROOT/'categories.json').read_bytes())
        with np.load(ROOT/'packed/0.1B/factors.npz',allow_pickle=False) as data:
            self.c=data['basis']
        self.scan_hash=None
        self.drive=super().tensor(D0)
        self.time=super().tensor(T0)
        self.bias=[super(Machine,self).tensor('blocks.0.'+k+'.bias')[LIVE] for k in ('drive','time')]
        k=self.c[:,885:965].copy()
        self.directions=np.rint((.4*SCALE/32.)*k.T).astype('<i8',order='C')
        source=self.drive[LIVE].astype(float)
        self.fixed=source-(source@k)@k.T
        old=self.time[LIVE].astype(float)
        self.time[LIVE]=old+(4/32.-old@k)@k.T
        self.time.setflags(write=False)
        self.addresses=base.normalize((32*k.T).astype('<f4'))
        self.levels=base.levels()
        self.reset()

    def reset(self):
        self.rows=np.zeros((3,4,1024),dtype='<i8')
        self.version=0
        self.revisions=[0,0,0]
        self.history=[None,None,None]
        self.drive[LIVE]=self.fixed

    def rows_as_weights(self,source,rows):
        s=slice(16*source,16*(source+1))
        return (self.fixed[s]+SIGN[s]*rows[CHANNEL[s]].astype(float)/SCALE).astype('<f4')

    def read(self,keys):
        ids=np.asarray([bounded(k,80,'key in 0..79') for k in keys])
        require(len(ids)>0,'empty read')
        x=self.addresses[ids]
        d=x@self.drive[LIVE].T+self.bias[0]
        t=x@self.time[LIVE].T+self.bias[1]
        z=base.renewal(d[:,None,:],t[:,None,:])[0][:,0].reshape(-1,3,2,4,2)
        gap=z[:,:,:,:,0]-z[:,:,:,:,1]
        values=(.9*gap[:,:,0]+.1*gap[:,:,1])/(2*base.CONTRAST)
        distance=abs(values[:,:,:,None]-self.levels)
        pair=np.partition(distance,1,axis=-1)
        require(np.all(pair[:,:,:,1]-pair[:,:,:,0]>0),'ambiguous memory')
        labels=np.argmin(distance,axis=-1)
        empty=(labels==2).all(axis=2)
        require(np.all(empty|((labels==0)|(labels==6)).all(axis=2)),'invalid physical read')
        return np.where(empty,16,(labels==6)@np.array([1,2,4,8]))

    def update(self,source,key,action,value,expected):
        bounded(source,3,'source in 0..2')
        bounded(key,80,'key in 0..79')
        require(type(expected) is int and self.version==expected,'stale revision')
        require(self.version<(1<<63)-1,'revision limit')
        if action=='put':
            bounded(value,16,'value in 0..15')
        else:
            require(action in ('undo','delete') and value is None,'action')
        old=int(self.read([key])[0,source])
        if action=='undo':
            entry=self.history[source]
            require(entry is not None and key==entry[0],'only latest write by this source can be undone')
            new=entry[1]
        else:
            new=16 if action=='delete' else value
        require(new!=old,'no change')
        # Integer-aligned equivalent of the HIA Q40 outer product.
        change=(ENC[new]-ENC[old])[:,None]*self.directions[key]
        candidate=self.rows[source]+change
        require(np.all((candidate>=-SCALE)&(candidate<=SCALE)),'Q40 bound')
        target=slice(384+16*source,400+16*source)
        save=self.drive[target].copy()
        self.drive[target]=self.rows_as_weights(source,candidate)
        try:
            require(int(self.read([key])[0,source])==new,'write failed verification')
        except Exception:
            self.drive[target]=save
            raise
        self.rows[source]=candidate
        self.history[source]=None if action=='undo' else (key,old)
        self.version+=1
        self.revisions[source]+=1
        return self.version,self.revisions[source],old,new

    def prove(self):
        values=self.read(range(80)).T
        calculated=np.stack([ENC[row].T@self.directions for row in values])
        require(np.array_equal(calculated,self.rows),'integer field inconsistent with physical memory')
        for s,entry in enumerate(self.history):
            if entry is not None:
                key,v=entry
                require(0<=key<80 and 0<=v<=16 and v!=int(values[s,key]) and
                        self.revisions[s]>0,'undo record')
        return values

    def layer_hash(self):
        h=sha256(self.drive[LIVE].data)
        h.update(self.time[LIVE].data)
        return h.digest()

    def frame(self):
        self.prove()
        history=[a if a is not None else (-1,-1) for a in self.history]
        header=HEADER.pack(b'HCARRY01',bytes.fromhex(BINDING),self.version,*self.revisions,
                           *(v for item in history for v in item),self.layer_hash())
        payload=header+self.rows.tobytes()
        return payload+sha256(payload).digest()

    def restore(self,data):
        require(type(data) is bytes and len(data)==FRAME_SIZE and
                sha256(data[:-32]).digest()==data[-32:],'invalid state checksum or size')
        tag,pin,version,*items=HEADER.unpack_from(data)
        require(tag==b'HCARRY01' and pin.hex()==BINDING,'wrong model or format')
        revisions=items[:3]
        require(version==sum(revisions) and version<(1<<63),'revision counter')
        history=[None if (k,v)==(-1,-1) else (k,v) for k,v in zip(items[3:9:2],items[4:9:2])]
        rows=np.frombuffer(data,dtype='<i8',count=12*1024,offset=HEADER.size).reshape(3,4,1024)
        require(np.all((rows>=-SCALE)&(rows<=SCALE)),'state bound')
        for s,a in enumerate(rows):
            self.drive[384+16*s:400+16*s]=self.rows_as_weights(s,a)
        self.rows=rows.copy()
        self.version=version
        self.revisions=revisions
        self.history=history
        require(self.layer_hash()==items[-1],'wrong physical rows')
        self.prove()

    def info(self):
        return dict(revision=self.version,source_revisions=self.revisions.copy(),
                    undo_keys=[None if h is None else h[0] for h in self.history],
                    field=digest(self.rows),first_rows=self.layer_hash().hex())

    def lookup(self,key):
        values=[int(a) for a in self.read([key])[0]]
        nonempty=set(values)-{16}
        status='empty' if not nonempty else 'conflict' if len(nonempty)>1 else 'found'
        return dict(revision=self.version,key=key,status=status,
                    value=next(iter(nonempty)) if len(nonempty)==1 else None,
                    sources=[None if v==16 else v for v in values])

    def tensor(self,name):
        a=super().tensor(name)
        if self.scan_hash is not None:
            self.scan_hash[0].update(a.data)
        if name in self.record['patches']:
            row=self.record['patches'][name]
            require(digest(a)==row['before'],'parent matrix')
            p=base.pinned(ROOT/'interior'/(name+'.f32'),row['patch'])
            u=np.frombuffer(p,dtype='<f4').reshape(len(row['indices']),1024)
            (a.T if row['axis']==1 else a)[row['indices']]=u
            require(digest(a)==row['after'],'interior patch')
        if self.scan_hash is not None:
            self.scan_hash[1].update(a.data)
        if name==D0:
            a=self.drive
        if name==T0:
            a=self.time
        if self.scan_hash is not None:
            self.scan_hash[2].update(a.data)
        return a

    def events(self,items):
        require(type(items) is list and 0<len(items)<=128,'expected 1..128 events')
        x=base.event_features(items)
        self.scan_hash=sha256(),sha256(),sha256()
        try:
            h,heads,terminal=base.Model.forward(self,x)
            raw,interior,active=[v.hexdigest() for v in self.scan_hash]
            require(raw==self.expected and interior==self.record['edited'],'full model digest')
            return dict(**self.info(),size=self.size,tensors=len(self.used),parameters=self.counts['parameter_scalars'],
                        base=raw,interior=interior,active=active,hidden=digest(h),terminal=digest(terminal),
                        heads={k:digest(v) for k,v in heads.items()},
                        final_step={k:v[0,-1].tolist() for k,v in heads.items()}),heads
        finally:
            self.scan_hash=None

    def intent(self,texts):
        x=features(texts)
        unique,index=np.unique(x,axis=0,return_inverse=True)
        h=(math.sqrt(1024/75.)*(unique@self.c[:,773:848].T)).astype('<f4')
        self.used.clear()
        layers=[]
        for i in range(24):
            prefix=f'blocks.{i}.'
            z=base.normalize(h)
            d,t,g=[self.affine(z,prefix+k) for k in ('drive','time','gate')]
            b=base.renewal(d[:,None],t[:,None])[0][:,0]
            h=h+self.layers**-.5*self.affine(b/(1+np.exp(-g)),prefix+'out')
            layers.append(digest(h))
        require(len(self.used)==192 and np.isfinite(h).all(),'intent layers')
        y=(h@self.c[:,922:999])[index.ravel()]
        results=[]
        for scores,feature in zip(y,x):
            order=np.argsort(-scores,kind='stable')
            gap=float(scores[order[0]]-scores[order[1]])
            hits=int(feature[1:74].sum())
            ok=hits>0 and gap>1e-4 and scores[order[0]]>1e-4
            results.append(dict(status='candidate' if ok else 'abstain',concept_count=hits,
                top3=[self.categories[k] for k in order[:3]],scores=scores[order[:3]].tolist(),gap=gap))
        return dict(revision=self.version,results=results),dict(layers=layers,
             scores=digest(y),features=digest(x),choices=y.argmax(axis=1).tolist())
