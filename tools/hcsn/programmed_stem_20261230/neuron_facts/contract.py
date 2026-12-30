"""Frozen algebra, compiler and input-only fixtures for one bounded edit."""
from pathlib import Path
from hashlib import sha256
from collections import Counter, defaultdict
from struct import pack,unpack,iter_unpack
import json

HERE=Path(__file__).resolve().parent
BASE=HERE.parent/'neuron_consumer'
PRIOR=HERE.parent/'fact_path/PRIOR.json'
SRC='2ae18bf0aa9b0374b824272065948d55eeb667cdb620f9d5db3a1be2a8d04da6'
NUM='d2c3add83d8b7a28ca0998d4475ace6c8983c6690266521ae7cd4323301d7ab9'
REL=(17,30,36,37,38,282,495,1376)
STAMP=(525,17)
SHARD=(525-1)//128
OUTCOMES=('ok','invalid','missing','multi','cycle')
def sha(raw):return sha256(raw).hexdigest()
def need(x):
    if not x:raise ValueError('contract violated')
def snapshot(rows):
    return b''.join(pack('<III',a,r,b) for (a,r),v in sorted(rows.items()) for b in v)

def priors():
    raw=PRIOR.read_bytes()
    need(sha(raw)==SRC)
    obj=json.loads(raw)
    t=defaultdict(list)
    for a,r,b in obj['COO']:
        need(1<=a<=775 and r in REL and 1<=b<=775)
        t[a,r].append(b)
    t={k:tuple(v) for k,v in t.items()}
    need(len(t)==1354 and sha(snapshot(t))==obj['sha']==NUM)
    need(sum(len(v)>1 for v in t.values())==67 and t[STAMP]==(232,) and t[705,17]==(315,))
    child=t.copy()
    child[STAMP]=t[705,17]  # counterfactual substitution, never asserted as world truth
    return t,child

def reference(t,q):
    a,n,*tail=q
    if not (1<=a<=775 and 1<=n<=4 and all(r in REL for r in tail[:n]) and not any(tail[n:])):
        return 1,0,()
    path=[a]
    for r in tail[:n]:
        v=t.get((path[-1],r),())
        if not v:return 2,0,tuple(path)
        if len(v)>1:return 3,0,tuple(path)
        if v[0] in path:return 4,0,tuple(path)
        path.append(v[0])
    return 0,path[-1],tuple(path)

def query(a,*r):
    return a,len(r),*r,*([0]*(4-len(r)))

def malformed():
    return [(0,1,17,0,0,0),(776,1,17,0,0,0),(525,0,0,0,0,0),
            (525,5,17,37,282,36),(525,1,17,37,0,0),(525,1,18,0,0,0),
            (525,3,17,0,282,0),(525,1,2065,0,0,0),(1549,1,17,0,0,0)]

def detail():
    return [query(525,17),query(525,17,37),query(525,17,37,282),query(525,17,36),
            query(232,36,17),query(525,1376),query(705,17),query(72,17,37),query(511,17,37),
            query(641,36),query(36,495,36,17,37),query(525,30),query(1,17),query(775,36),
            query(705,17,37,282),*malformed()]

def every(t):
    def walk(a,rs):
        for r in REL:
            q=query(a,*rs,r)
            yield q
            if len(rs)<3 and reference(t,q)[0]==0:
                yield from walk(a,(*rs,r))
    for a in range(1,776):
        yield from walk(a,())

def panels():
    a,b=priors()
    return sorted(set(every(a))|set(every(b))|set(malformed())),detail()

def artifact(d,h,o,words):
    need(0<h<=1024 and len(words)==(d+1)*h+(h+1)*o and all(-32768<=x<=32767 for x in words))
    return pack('<8s4H2I',b'HMCELL3\0',1,d,h,o,4096,len(words))+pack('<%dh'%len(words),*words)

def sign(k,i):return 1 if (k>>i)&1 else -1
def shard(t,g):
    rows=[(a+(r<<10),1024|v[0] if len(v)==1 else 2048)
          for (a,r),v in sorted(t.items()) if (a-1)//128==g]
    d,o,h=21,12,len(rows)
    w=[1024*sign(k,i) for i in range(d) for k,_ in rows]+[-1024*(d+2)]*h
    out=[4*((v>>i)&1) for _,v in rows for i in range(o)]
    return artifact(d,h,o,w+out+[sum(out[i::o])-1 for i in range(o)])

def limb():
    d,h,o=5,28,29
    w=[2048*sign(k,i) for i in range(d) for k in range(h)]+[-2048*d]*h
    w.extend(8192*int(i==j) for i in range(h) for j in range(o))
    return artifact(d,h,o,w+[4096]*28+[-4096])

def compile_all():
    a,b=priors()
    aa=[shard(a,g) for g in range(7)]
    bb=[shard(b,g) for g in range(7)]
    head=limb()
    need([i for i in range(7) if aa[i]!=bb[i]]==[SHARD])
    blobs=[*aa,bb[SHARD],head]
    old,new=aa[SHARD],bb[SHARD]
    diff=[i for i in range(len(old)) if old[i]!=new[i]]
    meta={'prior_sha256':SRC,'prior_json_bytes':PRIOR.stat().st_size,'coo_sha256':[sha(snapshot(t)) for t in (a,b)],
          'coo_bytes':len(snapshot(a)),'blob_lengths':list(map(len,blobs)),'artifact_sha256':list(map(sha,blobs)),
          'hidden':[unpack('<H',x[12:14])[0] for x in blobs],
          'parent_packed_bytes':sum(map(len,aa))+len(head),'child_additional_packed_bytes':len(new),
          'replaced_shard':SHARD,'changed_bytes':len(diff),'changed_i16':len({i//2 for i in diff})}
    return blobs,meta

def inputs():
    allq,subset=panels()
    need(len(subset)==24 and set(subset)<=set(allq))
    return pack('<II',len(allq),len(subset))+b''.join(pack('<6H',*q) for q in allq+subset)
