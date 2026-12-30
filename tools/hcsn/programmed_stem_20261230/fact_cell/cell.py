"""Explicit address and fact weights. Runtime contains no hand-authored graph."""
from dataclasses import dataclass,replace
import hashlib,json,sys
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent)]
from grammar import parse,normalize
PINS={'stem.py':'ceffc3bd724bc4c1ce120678b502d27782057e9fb0c225aae18881809f55da25',
      'hia_theta.py':'f67fe08b53e875d30ea919b33634603a19daf5479293f7d3fd4b9ec586daa1e7'}


def need(ok,label):
    if not ok:
        raise ValueError(label)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


for p,d in PINS.items():
    need(sha((HERE.parent/p).read_bytes())==d,p)
import stem

TYPES=('project','room','terminal','card')
Q=2**24


def array(x):
    x=np.ascontiguousarray(x)
    return np.frombuffer(x.tobytes(),x.dtype).reshape(x.shape)


def feature(alias):
    """The bytes determine all numerical activations. No alias table is read here."""
    raw=alias.encode('utf-8')
    need(1<=len(raw)<=64,'alias length')
    seq=np.frombuffer(bytes([len(raw)])+raw,'u1')
    drive=.6*(np.unpackbits(seq[:,None],axis=1).astype('f8')*2-1)
    z,_=stem.recurrent(drive[None],backend='f64',dt=.75,use_theta=True)
    h=np.r_[z[0,-1],z[0].mean(0)]
    q=np.rint(Q*h/np.linalg.norm(h)).astype('i8')
    need(q.shape==(48,) and max(abs(q))<=Q,'key')
    return q


@dataclass(frozen=True)
class Shard:
    ids: tuple
    rows: np.ndarray
    revision: np.ndarray


@dataclass(frozen=True)
class Cell:
    names: tuple
    aliases: tuple
    keys: np.ndarray
    binding: np.ndarray
    shards: tuple
    index_version: str

    @classmethod
    def load(cls,path):
        b=Path(path).read_bytes()
        raw=json.loads(b)
        need(raw['schema']=='fact-cell.v1' and raw['pins']==PINS,'artifact')
        names=tuple(tuple(v) for v in raw['labels'])
        aliases=tuple(raw['aliases'])
        need(len(set(aliases))==len(aliases) and all(a==normalize(a) for a in aliases),'aliases')
        need(all(len(v)==3 and v[0] in TYPES for v in names),'labels')
        m,n=len(aliases),len(names)
        key=np.asarray(raw['keys'])
        binding=np.asarray(raw['binding'])
        rows=np.asarray(raw['facts'])
        need(key.shape==(m,48) and key.dtype==np.dtype('i8') and
             key.min()>=-Q and key.max()<=Q,'key bounds')
        need(len(np.unique(key,axis=0))==m and
             np.array_equal(key,np.stack([feature(a) for a in aliases])),'key identity')
        need(binding.shape==(m,n) and np.isin(binding,[0,1]).all() and
             binding.sum(1).min()>0,'binding')
        need(rows.shape==(3,n,n) and np.isin(rows,[0,1]).all(),'rows')
        for r,i,j in zip(*np.nonzero(rows),strict=True):
            need(names[i][0]==TYPES[r] and names[j][0]==TYPES[r+1],'type')
        part=Shard(tuple(range(n)),array(rows.astype('i8')),array(np.zeros((3,n),'i8')))
        return cls(names,aliases,array(key),array(binding.astype('i8')),(part,),sha(b))

    def address(self,alias,q=None,guard=True):
        q=feature(alias) if q is None else q
        need(q.shape==(48,) and q.dtype==np.dtype('i8') and q.min()>=-Q and q.max()<=Q,
             'query bounds')
        # One affine address head, exact Q48 logits, and a hard winner unit.
        score=(2*self.keys)@q-np.sum(self.keys*self.keys,axis=1)
        winners=np.flatnonzero(score==score.max())
        if len(winners)!=1:
            return 'address_tie',None
        j=int(winners[0])
        if guard and self.aliases[j]!=alias:
            return 'unknown_alias',None
        active=np.zeros(len(self.aliases),'i8')
        active[j]=1
        entities=active@self.binding
        if entities.sum()!=1:
            return 'ambiguous_alias',None
        return 'ok',int(np.argmax(entities))

    def split(self):
        need(len(self.shards)==1,'already split')
        base=self.shards[0]
        children=[]
        for d in (0,1):
            ids=base.ids[d::2]
            children.append(Shard(ids,array(base.rows[:,ids,:]),array(base.revision[:,ids])))
        return replace(self,shards=tuple(children))

    def owner(self,r,i):
        need(type(r) is int and type(i) is int and 0<=r<3 and 0<=i<len(self.names)
             and self.names[i][0]==TYPES[r],'source type')
        k=i%len(self.shards)
        j=i//len(self.shards)
        need(self.shards[k].ids[j]==i,'local layout')
        return k,j

    def receipt(self,r,i):
        k,j=self.owner(r,i)
        child=self.shards[k]
        # Content as well as generation disambiguates divergent sibling versions.
        return r,i,int(child.revision[r,j]),child.rows[r,j].tobytes()

    def edit(self,op,r,i,expected,target,receipt):
        k,j=self.owner(r,i)
        child=self.shards[k]
        need(type(target) is int and 0<=target<len(self.names) and
             self.names[target][0]==TYPES[r+1], 'destination type')
        need(receipt==self.receipt(r,i),'stale receipt')
        old=tuple(map(int,np.flatnonzero(child.rows[r,j])))
        need(type(expected) is tuple and old==expected,'old support')
        weights=child.rows.copy()
        row=weights[r,j]
        if op=='insert':
            need(not old,'occupied')
        elif op=='replace':
            need(len(old)==1 and target not in old,'replace singleton')
            row.fill(0)
        elif op=='evidence':
            need(old and target not in old,'duplicate evidence')
        elif op=='revoke':
            need(target in old,'not present')
        else:
            raise ValueError('operation')
        row[target]=int(op!='revoke')
        rev=child.revision.copy()
        need(rev[r,j]<2**62,'generation')
        rev[r,j]+=1
        shards=list(self.shards)
        shards[k]=Shard(child.ids,array(weights),array(rev))
        return replace(self,shards=tuple(shards))

    def walk(self,i,path):
        need(path and len(path)<=3 and 0<=i<len(self.names),'path')
        cursor=np.zeros(len(self.names),'i8')
        cursor[i]=1
        seen=[]
        for r in path:
            if self.names[i][0]!=TYPES[r]:
                return ('wrong_type',None),tuple(seen)
            seen.append(self.receipt(r,i))
            # Both children participate in the same matrix read before thresholding.
            cursor=sum(cursor[list(s.ids)]@s.rows[r] for s in self.shards)
            count=int(cursor.sum())
            if not count:
                return ('unknown_fact',None),tuple(seen)
            if count!=1:
                return ('conflict',None),tuple(seen)
            i=int(cursor.argmax())
        return ('ok',i),tuple(seen)

    def read(self,i,path,cache=None):
        k=(self.index_version,i,path)
        if cache is not None and k in cache:
            old,deps=cache[k]
            if all(self.receipt(d[0],d[1])==d for d in deps):
                return old
        result,proof=self.walk(i,path)
        if cache is not None:
            cache[k]=(result,proof)
        return result

    def ask(self,text,cache=None):
        parsed=parse(text)
        if not parsed:
            return {'status':'unparsed','answer':None}
        lang,path,alias=parsed
        status,i=self.address(alias)
        if status=='ok':
            status,i=self.read(i,path,cache)
        answer=None if i is None else self.names[i][1 if lang=='en' else 2]
        return {'status':status,'answer':answer}

    def canonical(self):
        a=np.zeros((3,len(self.names),len(self.names)),'i8')
        for s in self.shards:
            a[:,s.ids,:]=s.rows
        return a
