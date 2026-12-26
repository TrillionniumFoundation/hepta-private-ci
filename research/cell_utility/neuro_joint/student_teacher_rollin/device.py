"""Versioned local host, with independent history, baseline and retry decisions."""
from contextlib import contextmanager
import ctypes as ct
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from shutil import which
import struct
import subprocess
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from ..student_teacher_suffixbound import price as p
from ..student_teacher_survey import device as prior

HERE=Path(__file__).parent
t,check,np,g=prior.t,prior.check,prior.np,p.g
read=p.s.read


@contextmanager
def compiled():
    compiler=Path(which("g++"))
    flags=["-std=c++17","-O3","-Wall","-Wextra","-Werror","-shared","-fPIC"]
    with TemporaryDirectory() as tmp:
        target=Path(tmp)/"future.so"
        subprocess.run([compiler,*flags,"receiver.cc","-o",target],cwd=HERE,check=True)
        meta=t.metadata(target.read_bytes())
        meta.update(flags=flags,compiler=sha256(compiler.read_bytes()).hexdigest(),
                    version=subprocess.check_output([compiler,"-dumpfullversion"]).decode().strip())
        dll=ct.CDLL(str(target))
        raw,num=ct.c_char_p,ct.c_int
        u8=np.ctypeslib.ndpointer(np.uint8,flags="C_CONTIGUOUS")
        u16=np.ctypeslib.ndpointer(np.uint16,flags="C_CONTIGUOUS")
        dll.key_for.argtypes=[num,num]
        dll.validate.argtypes=[raw,num,num]
        dll.recover.argtypes=[raw,num,num,raw,num,u16,u8,u8,num,num,u8,u8]
        dll.suffix_history.argtypes=[raw,num,raw,num,num,u16,u8,u16,u8,u8,u8,num,num,num,ct.POINTER(ct.c_int64)]
        yield SimpleNamespace(historical=dll.suffix_history,validate=dll.validate,recover=dll.recover,key_for=dll.key_for),meta


def roster(schedule,body):
    records={}
    digest=sha256()
    for n in (*g.N,1625):
        for k in g.K:
            for delta in g.DROP:
                row=schedule["records"][str(n)]["application"][str(k)][str(delta)]
                cfg=g.HEADER.pack(12,delta,n,k,*row["cuts"])+body
                check(len(cfg)==166)
                records[n,k,delta]=cfg
                digest.update(cfg)
    check(digest.hexdigest()==schedule["config"])
    return records


def install(dll,packet):
    check(type(packet) is bytes and sha256(packet).hexdigest()==read("../student_teacher_duo/selection")["packet"]["digest"])
    check(dll.validate(packet,len(packet),535)==0)
    receipt=read("price")
    check(receipt["files"]==p.identity() and receipt["version"]==12 and receipt["extra"]==1625)
    profile=read("../student_teacher_round/polish")
    body=bytes.fromhex(profile["packet"])
    check(list(struct.unpack("<64h",body[14:]))==profile["chosen"]["model"]["score"])
    tables={key:roster(book,body) for key,book in receipt["options"].items()}
    versions={tag:prior.policy(tag) for tag in (0,75,90)}
    return SimpleNamespace(dll=dll,packet=packet,k=535,book=receipt["options"],tables=tables,body=body,
                           controls=versions,score=profile["chosen"]["model"]["score"])


@dataclass(frozen=True)
class Grant:
    history:bool
    baseline:bool
    retry:bool
    current:bool
    drift:int


def admit(model,key,wire,inputs,grant):
    # Inputs are already licensed board summaries. A failed or stale calibration
    # cannot give access to the retry path, even if the numerical total is high.
    roster_=model.tables["166"]
    if grant.history is not True or grant.current is not True or key not in roster_ or wire!=roster_[key]:
        return 0,0
    n,_,shift=key
    if type(grant.drift)!=int or not 0<=grant.drift<=shift or len(inputs)!=48:
        return 0,0
    outcomes=[]
    for fields in inputs:
        if len(fields)!=6 or any(x.shape!=(2*n,) for x in fields):
            return 0,0
        if not (fields[4]==1).all() or not (fields[5]==1).all():
            return 0,0
        outcomes.append(prior.recommend(model.dll,model.packet,roster_,key,wire,fields,grant.drift,True))
    return outcomes[0] if len(set(outcomes))==1 else (0,0)


def route(recommendation,grant,limit):
    # This is a local simulation decision, never an external permission issuer.
    check(recommendation in (0,75,90) and limit in g.K)
    if grant.baseline is not True or grant.current is not True:
        return None
    return recommendation if grant.history is True and grant.retry is True else 0


def valid_vectors(peer,own):
    check(peer.dtype==np.uint16 and own.dtype==np.uint8)
    check(peer.shape==own.shape and peer.ndim==2 and peer.shape[1]==48)
    return ((peer<19600)&(own<4)).all(axis=1)


def stream(model,tag,count,reader,*,offset=0,budget=4096,withdraw=None):
    # Each period is independent of other simulated periods. Advancing the same slot
    # across the batch is equivalent to running each period in chronological order.
    check(tag in (None,0,75,90) and 0<count<=4096 and 0<=offset<=budget-count and budget in g.K)
    check(withdraw is None or (type(withdraw)==int and 0<=withdraw<=budget*64))
    size=count*64
    sent=np.zeros(size,dtype=np.uint8)
    arrived=np.zeros(size,dtype=np.uint8)
    active=np.zeros(size,dtype=np.uint8)
    if tag is None:
        return sent,arrived,active
    ranks=np.full((size,48),65535,dtype=np.uint16)
    tags=np.full((size,48),255,dtype=np.uint8)
    ready=np.zeros((size,48),dtype=np.uint8)
    settings=model.controls[tag]
    prior_needs=np.zeros_like(sent)
    for slot in range(64):
        pts=np.arange(slot,size,64)
        demand,_=prior.d.baseline.apply(model,settings,ranks,tags,ready)
        requested=demand[pts]
        check((requested==requested[:,:1]).all())
        prior_needs[pts]=requested[:,0]
        ids=pts[requested[:,0]!=0]
        if withdraw is not None:
            ids=ids[ids+offset*64<withdraw]
        if not len(ids):
            continue
        sent[ids]=prior_needs[ids]
        peer,own=reader(ids+offset*64)
        check(len(peer)==len(ids))
        complete=valid_vectors(peer,own)
        keep=ids[complete]
        ranks[keep]=peer[complete]
        tags[keep]=own[complete]
        ready[keep]=1
        arrived[keep]=1
    needs,actions=prior.d.baseline.apply(model,settings,ranks,tags,ready)
    check((needs==prior_needs[:,None]).all() and (actions==actions[:,:1]).all())
    active[:]=(actions[:,0]==2)
    check(np.array_equal(active.astype(bool),(sent==2)&(arrived==1)))
    return sent,arrived,active
