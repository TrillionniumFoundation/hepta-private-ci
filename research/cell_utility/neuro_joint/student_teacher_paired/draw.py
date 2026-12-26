"""Target-prefix simulation and independent peer ranks. The selector sees neither role nor outcome."""
from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha256
from math import comb
from pathlib import Path
import json

from ..student_teacher_invariance import tables as model

k,t,m,fit,l,b,np,check=model.k,model.t,model.audit,model.fit,model.l,model.b,model.np,model.check
g=fit.g
HERE=Path(__file__).parent
BATCHES=256
ROWS=6144
TOTAL=ROWS*BATCHES
KINDS=m.NAMES
PREFIX,TEACHER,LOCAL,PEER,SUFFIX=range(5)
U=1<<64


@dataclass
class Trial:
    states:np.ndarray
    teachers:np.ndarray
    keys:np.ndarray
    peers:np.ndarray
    evidence:dict


def entropy():
    raw=(HERE/"seed.txt").read_bytes()
    check(len(raw)==65 and raw[-1:]==b"\n" and all(c in b"0123456789abcdef" for c in raw[:-1]))
    seed=bytes.fromhex(raw[:-1].decode())
    check(len(seed)==32)
    return np.frombuffer(seed,dtype="<u4").astype(np.uint32).tolist(),sha256(raw).hexdigest()


def rng(seed,kind,batch,role):
    check(kind in KINDS and 0<=batch<BATCHES and 0<=role<=SUFFIX)
    check(len(seed)==8 and all(type(x)==int and 0<=x<1<<32 for x in seed))
    seq=np.random.SeedSequence([0x50414952,*seed,KINDS.index(kind),batch,role])
    return np.random.Generator(np.random.PCG64(seq))


def thresholds(letters):
    check(len(letters)==4 and min(letters)>0)
    den=sum(letters)
    limits=[divmod(U*sum(letters[:j]),den) for j in (1,2,3)]
    check(0<limits[0][0]<limits[1][0]<limits[2][0]<U)
    return den,limits


def cdf():
    projection,law=k.public()
    previous=json.loads((m.HERE/"marginals.json").read_bytes())
    check(previous["files"]==m.identity())
    unit=k.M*k.D**k.N
    tables=[]
    for size in range(1,4):
        digest=sha256()
        row=[0]*4
        for z,prior in enumerate(k.PRIOR):
            hist=k.previous.bit.histogram(law[(size-1)*96+z].tolist(),k.D,32)
            check(sum(hist)==unit)
            for j,w in enumerate(hist):
                digest.update(w.to_bytes((unit.bit_length()+7)//8,"little"))
                row[int(j>0)+int(j>=2)+int(j>=6)]+=prior*w
        check(sum(row)==576*unit and digest.hexdigest()==previous["sources"][size-1]["letters"])
        tables.append(row)
    mixed=[sum(v) for v in zip(*tables,strict=True)]
    out={}
    for tag,weights in zip(KINDS,(tables[0],mixed),strict=True):
        den,limits=thresholds(weights)
        check(k.digest(k.peers(weights,den))==previous["proof"][tag]["peer"])
        out[tag]=(den,limits)
    return g.tables(projection),out


def tail_bit(source,rem,den):
    # Strict comparison U < rem/den inside one 64-bit bin. Exact equality
    # with an endpoint at finite precision belongs to the upper category.
    while rem:
        part,rem=divmod(rem*U,den)
        word=int(source.bit_generator.random_raw())
        if word!=part:
            return word<part
    return False


def below(source,raw,den,cut):
    pivot,rem=cut
    mask=raw<np.uint64(pivot)
    ties=np.flatnonzero(raw==np.uint64(pivot))
    if rem:
        for j in ties:
            mask.flat[j]=tail_bit(source,rem,den)
    return mask,len(ties)


def ranks(totals,n):
    # Counts of the first j symbols, in order.
    check(len(totals) in (3,4))
    out=np.zeros_like(totals[0],dtype=np.int64)
    for i,x in enumerate(totals,1):
        check(x.min()>=0 and x.max()<=n)
        weights=np.array([comb(v+i-1,i) for v in range(n+1)],dtype=np.int64)
        out+=weights[x]
    check(out.min()>=0 and out.max()<comb(n+len(totals),len(totals))<=65536)
    return out.astype("<u2")


def draw_peers(source,cut,n):
    den,edges=cut
    raw=source.bit_generator.random_raw((n,47))
    groups=[]
    matches=0
    for point in edges:
        mask,count=below(source,raw,den,point)
        matches+=count
        groups.append(mask.sum(axis=1))
    check((groups[0]<=groups[1]).all() and (groups[1]<=groups[2]).all())
    return ranks(groups,47),matches


def population(source,kind,n):
    segment=source.integers(0,3,n)
    z=source.integers(np.array([0,8,32])[segment],np.array([8,32,96])[segment],dtype=np.int32)
    if kind==KINDS[1]:
        z+=96*source.integers(0,3,n,dtype=np.int32)
    check(z.shape==(n,) and 0<=z.min() and z.max()<(288 if kind==KINDS[1] else 96))
    return z


def observed(fn,law,cut,seed,kind,batch,n=ROWS):
    states=population(rng(seed,kind,batch,PREFIX),kind,n)
    actor=rng(seed,kind,batch,TEACHER).integers(0,132,n,dtype=np.int32)
    draws=rng(seed,kind,batch,LOCAL).integers(0,law[0],size=(n,32),dtype=np.uint64)
    prefix,current=g.simulate(fn,law,states,actor,draws)
    local=ranks([(prefix<i).sum(axis=1) for i in range(1,5)],32)
    peer,rare=draw_peers(rng(seed,kind,batch,PEER),cut,n)
    evidence=dict(rows=n,ties=rare,prefix=sha256(prefix.tobytes()).hexdigest(),
                  keys=sha256(local.tobytes()+peer.tobytes()).hexdigest())
    return Trial(states,current,local,peer,evidence)


def frozen(path):
    meta=json.loads((m.HERE/"tables.json").read_bytes())
    check(meta["files"]==model.identity())
    raw=path.read_bytes()
    check(sha256(raw).hexdigest()==meta["sha256"])
    return model.decode(raw)


def choose(table,keys,peers):
    local,posterior,values,solo=table
    check(keys.shape==peers.shape and keys.ndim==1 and len(keys)%48==0)
    arm=np.empty((len(keys),2),dtype=np.int8)
    arm[:,1]=solo[keys]
    for pos in range(0,len(keys),48):
        ix=keys[pos:pos+48]
        peer=posterior[peers[pos:pos+48]]
        arm[pos:pos+48,0]=fit.select((local[ix],values[ix]),peer)
    check(arm.min()>=-1 and arm.max()<=6)
    return arm


def describe(evidence,arm):
    return dict(**evidence,choices=sha256(arm.tobytes()).hexdigest(),changed=int((arm[:,0]!=arm[:,1]).sum()))


@contextmanager
def library():
    record=json.loads((g.HERE/"projection.json").read_bytes())
    with g.library() as (fn,compiler):
        check(record["compiler"]==compiler)
        yield fn
