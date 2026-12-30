"""Pinned typed source cut. No question labels or case association crosses this boundary."""
import sys,json,hashlib
from pathlib import Path
from collections import defaultdict,Counter
HERE=Path(__file__).resolve().parent
NF=HERE.parent/'neuron_facts'
FP=HERE.parent/'fact_path'
BASE=HERE.parent/'neuron_consumer'
sys.path[:0]=[str(HERE),str(NF),str(FP)]
import contract as C
from contract import need,sha
REL=(6,17,19,20,26,27,30,35,36,37,38,40,50,69,106,108,112,136,140,159,169,170,175,176,178,282,286,364,407,413,449,488,495,641,740,800,937,1037,1308,1376,1412)
N=3775
NULL=(0,0,0,0,0,0)
def pack(x):
    return json.dumps(x,ensure_ascii=False,separators=(',',':'),sort_keys=True,allow_nan=False).encode()
def sig(obj):return sha(pack(obj))
def read(path):return json.loads(path.read_bytes())
def put(path,obj):
    data=pack(obj)+b'\n'
    with path.open('xb') as f:f.write(data)
    need(path.read_bytes()==data)
    return sha(data)
def freeze():
    deps={HERE:'bridge.py front.py compile_route.py vocab.rs role.rs ledger.py proof.py score.py replay.py PROTOCOL_ZH.md',
          NF:'LOCK.json contract.py',
          BASE:'SOURCE.json build.py Cargo.lock',
          FP:'PRIOR.json NATIVE.json model.py native.py graph.py cues.txt names.txt match.json edge.json data.py SEAL.json',
          HERE.parent/'action_native':'DEPENDENCIES.json probe.py'}
    return {str((k/f).relative_to(HERE.parent)):sha((k/f).read_bytes()) for k,s in deps.items() for f in s.split()}
def locked():need(__debug__ and read(HERE/'LOCK.json')==freeze())
def cut(corpus):
    from graph import Dictionary,manual
    edits=read(corpus/'requests.json')
    seal=read(FP/'SEAL.json')
    need(sig(edits)==seal['writes'])
    need([tuple(e) for e in edits]==sorted(set(tuple(e) for e in edits)))
    prior=list(manual())
    old=Dictionary(prior)
    need(sha(C.PRIOR.read_bytes())==C.SRC and sha(C.snapshot(old.encode(prior)[0]))==C.NUM)
    lex=Dictionary(prior+edits)
    p,b=lex.encode(prior)
    u,c=lex.encode(edits)
    need(not b and not c and len(lex.ids)==N and lex.digest==seal['lex'])
    need(len(p)==1354 and len(u)==2764)
    for name,t in (('prior',p),('request',u),('combined',{**p,**u})):
        need(sha(C.snapshot(t))==seal['graphs'][name]['digest'])
        need(all(1<=a<=N and r in REL and all(1<=y<=N for y in ys) for (a,r),ys in t.items()))
    return lex,p,u
def reference(t,q):
    a,n,*tail=q
    if not (1<=a<=N and 1<=n<=4 and all(r in REL for r in tail[:n]) and not any(tail[n:])):
        return 1,0,()
    path=[a]
    for r in tail[:n]:
        v=t.get((path[-1],r),())
        if not v:return 2,0,tuple(path)
        if len(v)>1:return 3,0,tuple(path)
        if v[0] in path:return 4,0,tuple(path)
        path.append(v[0])
    return 0,path[-1],tuple(path)
