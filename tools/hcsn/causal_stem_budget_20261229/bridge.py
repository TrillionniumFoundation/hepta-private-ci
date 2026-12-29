"""Offline, single-host HCSN adapter. Costs and snapshots are derived here, not supplied by callers."""
import hashlib
import json
import os
import struct
import sys
import tempfile
import time
from dataclasses import asdict
from pathlib import Path

for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[key]="1"
sys.dont_write_bytecode=True

HERE=Path(__file__).resolve().parent
STEM=HERE.with_name("causal_stem_20261229")
UPSTREAM="a8119162d689c9b5ee950ff85bad29226a501c78"
RELEASE="29a266de424cbe9aee465b47fb329a4e65d176c6bacbdad5d783f313c6fc26d2"
BLOBS={
    "__init__.py":("e63c53f80a2346497f297a9b4145dd50fb5bf7cd","6a632200d5a1c28cb0e73950533dbda12c45536ed20a18fca5f95726e8425e96"),
    "budget_types.py":("b97c8b8e5b12a00a1f0554997f9eb673cf3a4e8a","4a308ee94b3f395b576034cca064064761da908b0d647395ea62b7cb96ea94fc"),
    "shared_budget.py":("251e997b3cbddff90f031ba7635f99bef5e0a2f0","1790bc3823c742271185bf0277940d4b0d97d0e95173771143d63ea35e24a9bb")
}


def ensure(x,why):
    if not x:
        raise ValueError(why)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def checked(p,key):
    b=p.read_bytes()
    ensure(sha(b)==key,p.name)
    return b


def exclusive(path,b):
    with path.open("xb") as f:
        f.write(b)
        f.flush()
        os.fsync(f.fileno())
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


# Load only the three reviewed files. No network and no changes to the upstream tree.
with tempfile.TemporaryDirectory(dir=HERE) as temporary:
    folder=Path(temporary)/"fixed_owner"
    folder.mkdir()
    source=Path(os.environ.get("HCSN_BUDGET_SOURCE",HERE.parent.parent/"extra212"))
    for name,(blob,key) in BLOBS.items():
        path=source/blob if (source/blob).is_file() else source/name
        data=checked(path,key)
        ensure(hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()==blob,"Git identity")
        exclusive(folder/name,data)
    sys.path.insert(0,temporary)
    from fixed_owner.shared_budget import BudgetOwner
    from fixed_owner.budget_types import (Binding,Cost,Frontier,BudgetError,canonical,digest_json,action_set_digest)
    sys.path.pop(0)

INDEX=json.loads(checked(STEM/"RELEASE.json",RELEASE))["files"]
for filename in ("stem.py","native.py","q24_renewal.hepta"):
    checked(STEM/filename,INDEX[filename][1])
sys.path.insert(0,str(STEM))
from stem import Stem,Q,SIZES
from native import Native
import numpy as np
sys.path.pop(0)

SCALES=("0.1B","0.5B","1B")
ACTIONS=("advance",)
# Both synthetic observations are fixed public input values, no request contents.
EVENTS=np.zeros((2,32),dtype="<f4")
EVENTS[0,[0,4,11,18,25]]=[1,-.25,.5,-.125,.75]
EVENTS[1,[0,1,5,8,27]]=[-1,.25,.75,.5,-.5]
EVENTS.flags.writeable=False
SUPPORT=dict(input="one [1,1,32] f32le signed event",output="28 f32le scores in fixed order",
             cache="[layers,2,1,d] u32le Q24 (b,a), initial None",device="cpu",rng="none",
             dtype="numpy-"+np.__version__,authority="DENY_ALL")
GOAL=dict(task="observe two synthetic events with the same physical stem",sequence=sha(EVENTS.tobytes()),
          support=digest_json(SUPPORT),external_actions=False)
OBJECTIVE=digest_json(GOAL)
AXES=tuple(asdict(Cost()))
RATE=dict(dense_macs="32d + 4Ld^2 + 28(d+1)",neural_calls="4L+2 affine evaluations plus L native state calls",
          events="one row at one tick",output_bytes="28 little endian float32 values, no transport overhead",
          excludes="weight reconstruction, codecs, hashes, elementwise operations, owner storage, CPU time, peak RSS",
          version=1)
PROFILE=digest_json(RATE)


def rate(size):
    layers,d=SIZES[size]
    return Cost(32*d+4*layers*d*d+28*(d+1),5*layers+2,1,112)


def generation(size):
    ensure(size in SCALES,"scale")
    rel=f"results/{size}/"
    raw=checked(STEM/rel/"weights.npz",INDEX[rel+"weights.npz"][1])
    man=json.loads(checked(STEM/rel/"manifest.json",INDEX[rel+"manifest.json"][1]))
    identity=dict(preset=size,release=RELEASE,packed=sha(raw),expanded=man["sha256"],
                  source=INDEX["stem.py"][1],kernel=INDEX["q24_renewal.hepta"][1],
                  engine=INDEX["native.py"][1],adapter=sha(Path(__file__).read_bytes()))
    return identity,man


def bind(size):
    identity,man=generation(size)
    binding=Binding(digest_json(identity),OBJECTIVE,action_set_digest(ACTIONS),digest_json(SUPPORT),
        digest_json(dict(profile=PROFILE,size=size,vector=asdict(rate(size)))))
    return binding,man


def op_id(run,size,k):
    return "step."+digest_json([run,size,k,OBJECTIVE,sha(EVENTS[k].tobytes())])


def pack(run,size,binding,k,state,scores):
    layers,d=SIZES[size]
    ensure(type(k) is int and 0<=k<=2,"step")
    if k==0:
        ensure(state is None and scores==b"","cold state")
        body=b""
    else:
        ensure(state.shape==(layers,2,1,d) and state.dtype==np.int64 and
               state.min()>=0 and state.max()<=Q,"Q24 shape or range")
        ensure(len(scores)==112 and np.isfinite(np.frombuffer(scores,dtype="<f4")).all(),"readout")
        body=state.astype("<u4").tobytes()+scores
    h=dict(version=1,run=run,size=size,identities=asdict(binding),cursor=k,
           input_prefix=sha(EVENTS[:k].tobytes()),phase="done" if k==2 else "ready",
           last_operation=op_id(run,size,k-1) if k else None,raw_payload=sha(body))
    return canonical(h).encode()+b"\n"+body


def unpack(front,size,binding,blob):
    k=front.revision
    ensure(front.process_id==size and sha(blob)==front.state_digest,"checkpoint identity")
    header,body=blob.split(b"\n",1)
    layers,d=SIZES[size]
    if k==0:
        state,scores=None,b""
    else:
        ensure(len(body)==8*layers*d+112,"exact state bytes")
        state=np.frombuffer(body[:-112],dtype="<u4").astype(np.int64).reshape(layers,2,1,d)
        scores=body[-112:]
    ensure(blob==pack(front.run_id,size,binding,k,state,scores),"noncanonical or unbound snapshot")
    return state,scores


def save(folder,blob):
    exclusive(folder/sha(blob),blob)


def register(owner,folder,run,size):
    binding,_=bind(size)
    blob=pack(run,size,binding,0,None,b"")
    save(folder,blob)
    return owner.register(run,size,binding,sha(blob),ACTIONS)


def read_snapshot(folder,front,size):
    binding,_=bind(size)
    blob=checked(folder/front.state_digest,front.state_digest)
    return unpack(front,size,binding,blob)


def reopen(owner,folder,front,size):
    # Never derive an epoch from a cache. The owner validates the caller's committed frontier.
    binding,_=bind(size)
    read_snapshot(folder,front,size)
    return owner.restore(front,binding)


class Witness(np.ndarray):
    """Intercept the actual NumPy products, leaving operands and accumulation dtype unchanged."""
    def __array_finalize__(self,source):
        self.meter=getattr(source,"meter",None)
        self.label=getattr(source,"label",None)

    def __rmatmul__(self,left):
        weight=np.asarray(self)
        right=weight.T
        self.meter.tensor(self.label,right)
        a=np.asarray(left)
        ensure(a.shape[-1]==weight.shape[0] and a.dtype==np.float32,"affine input")
        value=a@weight
        self.meter.products.append((self.label,a.size*weight.shape[1]))
        return value


class Measured:
    def __init__(self,model,manifest,native):
        self.expected=manifest
        self.records=[]
        self.products=[]
        self.native=native
        self.rows=[]
        self.chain=hashlib.sha256()
        self.calls=[]
        matrix,bias=model.matrix,model.bias
        def get_matrix(l,s):
            return self.observe(matrix(l,s),f"block.{l}.{s}.W")
        def get_bias(l,s):
            value=bias(l,s)
            self.rows.append((f"block.{l}.{s}.bias",value))
            return value
        model.input=self.observe(model.input,"input")
        model.head=self.observe(model.head,"head")
        model.matrix=get_matrix
        model.bias=get_bias

    def observe(self,v,label):
        out=v.view(Witness)
        out.meter=self
        out.label=label
        return out

    def tensor(self,label,value):
        data=memoryview(np.ascontiguousarray(value,dtype="<f4")).cast("B")
        self.chain.update(data)
        self.records.append([label,list(value.shape),value.size,sha(data)])
        if self.rows:
            name,row=self.rows.pop(0)
            ensure(name==label.removesuffix(".W")+".bias","bias association")
            self.tensor(name,row)

    def __call__(self,q,b,a,layer,tick):
        result=self.native(q,b,a,layer,tick)
        self.calls.append((layer,tick,b.size))
        return result

    def verify(self,size,events,out):
        metrics=self.native.report
        layers,d=SIZES[size]
        ensure(not self.rows and self.records==self.expected["tensors"] and
               self.chain.hexdigest()==self.expected["sha256"],"actual parameter stream")
        ensure(self.calls==[(l,0,d) for l in range(layers)] and metrics["pairs"]==layers*d and
               metrics["calls"]==len(self.calls),"native path")
        actual=Cost(sum(n for _,n in self.products),len(self.products)+metrics["calls"],
                    events.size//32,len(out))
        ensure(actual==rate(size),"observed shape cost")
        return dict(actual=asdict(actual),affine_calls=len(self.products),native_calls=metrics["calls"],
                    pairs=metrics["pairs"],tensor_count=len(self.records),physical_sha256=self.chain.hexdigest(),
                    product_sequence=digest_json(self.products),native=metrics.copy())


def infer(size,state,event,manifest,folder):
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        native=Native(tmp)
        model=Stem.load(STEM/"results"/size/"weights.npz")
        ensure(model.preset==size,"preset")
        probe=Measured(model,manifest,native)
        keys,new=model.run(event,state=state,native=probe)
        payload=model.predict(keys).astype("<f4").tobytes()
        evidence=probe.verify(size,event,payload)
    return payload,new,evidence


def advance(owner,folder,front,size,event,cut=None):
    start=time.monotonic_ns()
    binding,manifest=bind(size)
    k=front.revision
    ensure(k in (0,1) and event.shape==(1,1,32) and event.dtype==np.float32 and
           event.tobytes()==EVENTS[k].tobytes(),"input or phase")
    state,_=read_snapshot(folder,front,size)
    ledger=owner.inspect(front.run_id)
    proc,=[r for r in ledger["processes"] if r["process_id"]==size]
    ensure(proc["binding"]==asdict(binding) and ledger["run"]["objective"]==OBJECTIVE,"live binding")
    ticket=owner.admit(front,op_id(front.run_id,size,k),"advance",rate(size))
    if cut=="reserved":
        os._exit(23)
    try:
        prepared=time.monotonic_ns()
        payload,new,observed=infer(size,state,event,manifest,folder)
        done=time.monotonic_ns()
        blob=pack(front.run_id,size,binding,k+1,new,payload)
        save(folder,blob)
        witness=dict(reserved=asdict(ticket.cost),operation=ticket.operation_id,
                     input=sha(event.tobytes()),output=sha(payload),previous=front.state_digest,
                     snapshot=sha(blob),snapshot_bytes=len(blob),state_bytes=4*new.size,
                     state_sha256=sha(new.astype("<u4").tobytes()),observed=observed,
                     preflight_ns=prepared-start,compute_and_check_ns=done-prepared)
        exclusive(folder/(ticket.operation_id+".json"),canonical(witness).encode())
    except Exception:
        owner.complete(ticket,front.state_digest,"failed")
        raise
    # Checkpoint and local evidence are durable before the authoritative commit.
    next_front=owner.complete(ticket,sha(blob),"succeeded" if k==0 else "stopped")
    if cut=="committed":
        os._exit(37)
    return next_front,payload
