"""Offline, non-executing snapshots of all three roles. Includes support for causal replay."""
import base64,zlib,struct,hashlib,sys
from types import MappingProxyType
from dataclasses import dataclass
from eval_growth import *
BLOB=HERE/'COLUMNS.u32.z.base64'
RECORD=struct.Struct('<B3B3I128s')
PREFIX=b'HCSN-role-v1\0'
def token(s):return hashlib.sha256(s.encode('utf8')).digest()

@dataclass(frozen=True)
class Book:
    slots:object
    def __contains__(self,w):return token(w) in self.slots
    def get(self,w,default=None):return self.slots.get(token(w),default)
    def __getitem__(self,w):return self.slots[token(w)]

@dataclass(frozen=True)
class FrozenView:
    address:Book
    weights:object
    version:str
    support:tuple
    disabled:frozenset=frozenset()
    def active(self,w):return KNOWN[w] if w in KNOWN else self.address.get(w,-1)

def blob(snapshots,streams):
    seen=set()
    supports=[]
    for docs in streams:
        cnt=Counter()
        for doc in docs:
            if fold(doc) in seen:continue
            seen.add(fold(doc))
            cnt.update(evidence([doc]))
        supports.append(cnt)
    require(len(snapshots)==len(supports)==3)
    raw=bytearray(PREFIX)
    for key,ix,_ in snapshots[-1].rows:
        keys=family(key)
        require(len(keys)==4)
        born=next(g+1 for g,v in enumerate(snapshots) if ix in v.weights)
        hits=tuple(min(c[key],2) for c in supports)
        values=tuple(v.weights.get(ix,0) for v in snapshots)
        raw+=RECORD.pack(born,*hits,*values,b''.join(token(s) for s in keys))
    return base64.b64encode(zlib.compress(bytes(raw),9))+b'\n'

def read_views(b):
    require(len(b)<250000 and b.endswith(b'\n'))
    z=zlib.decompressobj()
    raw=z.decompress(base64.b64decode(b[:-1],validate=True),160000)
    require(z.eof and not z.unused_data and not z.unconsumed_tail and raw.startswith(PREFIX))
    require(len(raw)==len(PREFIX)+912*RECORD.size)
    snapshot=[]
    for gen in range(1,4):
        idx={}
        strengths={}
        ledger=[]
        for k,row in enumerate(RECORD.iter_unpack(raw[len(PREFIX):])):
            start,*t=row
            require(1<=start<=3 and all(0<=x<=2 for x in t[:3]))
            require(start==1+next(i for i,x in enumerate(t[:3]) if x))
            require(all(0<=x<=65536 for x in t[3:6]))
            require(not any(t[3:3+start-1]))
            if gen<start:continue
            col=k+len(KNOWN)
            require(col==len(KNOWN)+len(strengths))
            for j in range(0,128,32):
                item=t[-1][j:j+32]
                require(item not in idx)
                idx[item]=col
            strengths[col]=t[gen+2]
            ledger.append(tuple(t[:gen]))
        require(len(strengths)==(693,693,912)[gen-1])
        # Bind only to information already public to this generation.
        identity=sha(pack([gen,[(v.hex(),i) for v,i in idx.items()],strengths,ledger]))
        snapshot.append(FrozenView(Book(MappingProxyType(idx)),MappingProxyType(strengths),identity,tuple(ledger)))
    return snapshot

def build(cache=None):
    lock=locked()
    streams,archive=inputs(cache)
    old=json.loads((HERE/'RESULTS.json').read_bytes())
    fresh,raw,report=grow(streams)
    require([x.version for x in fresh]+[raw.version]==old['versions'])
    b=blob(fresh,streams)
    views=read_views(b)
    for x,y in zip(fresh,views,strict=True):
        require(x.weights==y.weights and all(y.active(q)==n for q,n in x.address.items()))
        require(len(x.address)==len(y.address.slots))
    check=0
    # Independent support ledger replay across all the generations.
    for v in views:
        memory=ThetaMemory(backend='hia')
        for drive in np.asarray(v.support).T:
            z=memory.step(.5*drive,dt=.27)
        require(np.array_equal(np.rint(np.minimum(1.,z*2.)*65536),list(v.weights.values())))
        check+=memory.native_calls
    data=json.loads(test_bytes(archive))['data']
    out,docs,stats=infer(data,streams,views,views[-1])
    # All admitted families passed the template check, so unscreened + full amplitude is the same lookup.
    require(sha(pack(out))==old['predictions'])
    receipt=dict(parent=lock,views=[v.version for v in views],keys=len(views[-1].address.slots),
            row_bytes=RECORD.size,encoded_length=len(b),encoded_sha256=sha(b),hia_check_calls=check,
            predictions=sha(pack(out)),n=len(out),authority='DENY_ALL')
    return b,receipt

def load():
    locked()
    m=json.loads((HERE/'EXPORT.json').read_bytes())
    b=BLOB.read_bytes()
    require(sha(b)==m['encoded_sha256'])
    vs=read_views(b)
    require([v.version for v in vs]==m['views'])
    return [EMPTY,*vs]

def answer(doc,q,g=0):
    require(type(g)==int and 0<=g<=3 and isinstance(doc,str) and isinstance(q,str))
    require(len(doc)<=16000 and len(q)<=1024)
    require(sum(1 for _ in TOK.finditer(doc))<=1024 and sum(1 for _ in TOK.finditer(q))<=96)
    v=load()[g]
    m=Relation(doc)
    (a,b),role,trigger=read(m,q,v)
    return dict(generation=g,version=v.version,event=role,triggered=trigger,span=[a,b],
        candidate=doc[a:b],authority='DENY_ALL',external_actions=0)
if __name__=='__main__':
    if sys.argv[1:]==['check']:
        b,rp=build()
        require(read_views(b)==load()[1:])
        print(json.dumps(rp,sort_keys=True,indent=1))
    elif sys.argv[1:]==['ask']:
        data=json.loads(sys.stdin.buffer.read(131073))
        require(set(data)=={'context','question','generation'})
        print(json.dumps(answer(data['context'],data['question'],data['generation']),ensure_ascii=False,sort_keys=True))
    else:raise SystemExit('use check or ask')
