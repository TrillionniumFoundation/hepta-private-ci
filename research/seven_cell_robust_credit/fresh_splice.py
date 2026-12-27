"""New paired worlds. All inputs are authorized historical source bundles and frozen models."""
from collections import Counter
from fractions import Fraction as F
import gzip
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import sys
from time import process_time_ns as cpu,perf_counter_ns as clock

import numpy as np

from quarter_bare import mapped
from scale_audit import check
from terminal_side_test import PIN,S

PAIRS = 512
NS = "hepta-seven-f6484b50/splice-forward-1"
ARMS = ("E6","Q46","B17","composed","parent_interval","interval")
LAWS = ("learned","independent")
COHORTS = ("iid","ood")
SOURCES = {
    "reference/original_loader.py": "92924e1dcc0cf731cc3294c3bd3959e5651f565abad661155e9ad598d1669c03",
    "reference/original_ASSETS.json": "04a3948d2f0217d06af76fabcffedcd4c0bbbe72302fa32ae9509394a383077d",
    "policy_flow.py": "5a3dd88f85fdef864d1bb1d8372141367da5a891bbd698f82901beea81d70282",
    "domain.py": "5925149bcb90e9e9f33ecc6efdd7012a358326536d3f6e191d9adc4b40ced42c",
    "actor_loader.py": "cf63b42e25752d5d23bd11b76bb8edae6704aa0999a99d161c05918c04bc35bc",
    "reference/common.py": "bcf5c98fd4079891ceb725d90b3f6c4a8e910c0e9b9d5c097c9e5aa41d708d6a"
}
WEIGHTS = {
    "E6": "da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d",
    "Q46": "5a7026e5fd92611eba0cadf8d71b54082413fa6fe2bd27b04611d1bf441fac6b",
    "B17": "cbf8412a0633853f97f4b7aa284e2afca9f38c79e8f8d6d0a6bd0b4711e6af54",
    "composed": "c0287ce3f567376332f3656c76d77c0e05f553f8a5121af05f111194ffe28c7d"
}
HERE = Path(__file__).resolve().parent


def pin(raw):
    return sha256(raw).hexdigest()


def wire(v):
    return (json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def persist(path,raw):
    with path.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    check(path.read_bytes()==raw)


def module(name,path):
    spec = importlib.util.spec_from_file_location(name,path)
    obj = importlib.util.module_from_spec(spec)
    sys.modules[name] = obj
    spec.loader.exec_module(obj)
    return obj


def setup(gen,archive,image,fd):
    for name,digest in SOURCES.items():
        check(pin((gen/name).read_bytes())==digest)
    recorded = json.loads((gen/"reference/original_ASSETS.json").read_bytes())
    common = module("common",gen/"reference/common.py")
    adapter = module("original_loader",gen/"reference/original_loader.py")
    domain = module("domain",gen/"domain.py")
    flow = module("policy_flow",gen/"policy_flow.py")
    loader = module("actor_loader",gen/"actor_loader.py")
    interfaces = adapter.load_learned(np,gen/"reference/assets/learned",
                                      recorded["learned_sources"],recorded["generator"])
    check(interfaces.truth_numeric_files_opened==0)
    req = json.loads((archive/"REQUEST.private.json").read_bytes())
    paths = {k:Path(req["parent" if k=="E6" else k]) for k in ("E6","Q46","B17")}
    paths["composed"] = archive/"evaluated_v1/CANDIDATE.private.json.gz"
    actors = {}
    counts = Counter()
    source = {n:(gen/"reference"/n).read_bytes() for n in loader.PINS}
    policy,legal,argmax,receipt = loader.load(np,source,counts)
    for k,p in paths.items():
        blob = p.read_bytes()
        check(pin(blob)==WEIGHTS[k])
        actors[k] = policy(json.loads(gzip.decompress(blob)))
    choose = mapped(image,PIN,"terminal",fd)["choose_side"]
    def fingerprints():
        return {k:{n:pin(v.tobytes(order="C")) for n,v in a.network.items()} for k,a in actors.items()}
    prior = fingerprints()
    def attach(eval_root,seal):
        return adapter.load_independent_tables(np,interfaces,actors["E6"],eval_root,
                                               recorded["evaluation_sources"],seal,common.identity(seal))
    def recheck():
        check(prior==fingerprints())
        for name,digest in SOURCES.items():
            check(pin((gen/name).read_bytes())==digest)
        for name,path in paths.items():
            check(pin(path.read_bytes())==WEIGHTS[name])
    return interfaces,flow,actors,legal,argmax,choose,attach,counts,recheck


class Calls:
    def __init__(self,seed):
        self.rng = np.random.default_rng(seed)
        check(type(self.rng.bit_generator) is np.random.PCG64)
        self.n = 0

    def choice(self,*args,**kwargs):
        self.n += 1
        return self.rng.choice(*args,**kwargs)


def proposal(interfaces,tape,split,index):
    side = COHORTS.index(split)
    pos = 16*(2*index+side)
    rng = Calls(int.from_bytes(tape[pos:pos+16],"big"))
    ctx = interfaces.ctx
    params = dict(namespace=NS,prior_distances=ctx.protocol["prior_distances"])
    public = interfaces.draw(params,ctx,ctx.protocol["ood_domain" if side else "train_domain"],rng,split,index)
    check(rng.n==6 and public["id"]==f"{NS}/{split}/{index}")
    return public,pin(interfaces.signature(public).encode())


def budget(counts):
    check(counts["unique_physical_states"]<=30_000_000 and
          counts["positive_flow_edge_visits"]<=150_000_000 and counts["policy_callback_attempts"]<=30_000_000)


def decide(arm,actors,legal,argmax,choose,counts,decisions):
    model = {"interval":"Q46","parent_interval":"E6"}.get(arm,arm)
    def callback(label,public,state,mask,key):
        check(label==("e6" if arm=="E6" else "candidate") and legal(public,state)==mask)
        y = actors[model].predict(public,state)
        counts[arm+"_full"] += 1
        a = argmax(y,mask)
        check(type(a) is int and 0<=a<=5 and mask[a])
        b = a
        if arm in ("parent_interval","interval"):
            x = F(float(y["bank"][7]))
            check(0<=x<=1)
            scaled = x*S
            l,h = max(0,scaled//1-3),min(S,-(-scaled//1)+3)
            b = choose(a,l,h)
            counts[arm+"_hia"] += 1
            check(b in range(6) and mask[b] and (a==b or min(a,b)>=4))
            decisions[key] = (a,b,l,h)
        return b
    return callback


def encode(law):
    return [[str(r),t,str(p)] for (r,t),p in sorted(law.items())]


def test_world(item,public,ordered,info,independent):
    interfaces,flow,actors,legal,argmax,choose,_,counts,_ = info
    laws = {k:{} for k in LAWS}
    quality = {}
    for arm in ordered:
        decisions = {}
        f = decide(arm,actors,legal,argmax,choose,counts,decisions)
        env = flow.ReachableOriginalPolicy(public,interfaces,actors["E6"],independent,f,counts,budget)
        for law in LAWS:
            result = env.evaluate(law,"e6" if arm=="E6" else "candidate")
            laws[law][arm] = encode(result["joint"])
        for law in LAWS:
            if arm in ("interval","parent_interval"):
                q = Counter()
                for (which,key),p in env.posteriors.items():
                    if which!=law:
                        continue
                    a,b,l,h = decisions[key]
                    check(min(a,b)>=4)
                    q["submit"] += 1
                    q["outside"] += int(not l<=S*p<=h)
                    q["wrong"] += int(p!=F(1,2) and (p>F(1,2))!=(b==5))
                    if b!=a:
                        q["edits"] += 1
                        q["harmful"] += int((p-F(1,2))*(b-a)<0)
                quality[law+"/"+arm] = dict(q)
    return dict(**item,laws=laws,coverage=quality)


def protocol():
    return dict(stage="candidates_frozen",selection_law="learned",sources=SOURCES,weights=WEIGHTS,
                namespace=NS,pairs=PAIRS,order=list(ARMS),numpy=np.__version__,manifest=PIN,
                source=pin(Path(__file__).read_bytes()),plan=pin((HERE/"FRESH_SPLICE.md").read_bytes()),
                report=pin((HERE/"fresh_compare.py").read_bytes()))


def main(mode,gen,archive,image,eval_root,dest,fd):
    t,u = clock(),cpu()
    info = setup(gen,archive,image,fd)
    env,_,_,_,_,_,attach,counts,recheck = info
    if mode=="check":
        recheck()
        print(dict(models=list(WEIGHTS),numpy=np.__version__,prepared=True))
        return
    check(mode in ("run","resume"))
    sealed = wire(protocol())
    if mode=="run":
        dest.mkdir(mode=0o700)
        persist(dest/"seal",sealed)
    else:
        check((dest/"seal").read_bytes()==sealed and (dest/"entropy").is_file() and not (dest/"complete").exists())
    independent = attach(eval_root,sealed)
    size = 32*PAIRS
    if mode=="run":
        persist(dest/"entropy",os.urandom(size))
    tape = (dest/"entropy").read_bytes()
    check(len(tape)==size)
    print("draw",pin(tape),flush=True)
    signatures = set()
    for i in range(PAIRS):
        record = []
        path = dest/f"{i:04d}.gz"
        if path.exists():
            check(mode=="resume")
            record = json.loads(gzip.decompress(path.read_bytes()))
        for j,split in enumerate(COHORTS):
            public,sig = proposal(env,tape,split,i)
            meta = dict(index=i,split=split,signature=sig,public=pin(wire(public)))
            signatures.add(sig)
            if path.exists():
                check(all(record[j][k]==v for k,v in meta.items()))
                continue
            offset = (2*i+j)%len(ARMS)
            record.append(test_world(meta,public,ARMS[offset:]+ARMS[:offset],info,independent))
        if not path.exists():
            persist(path,gzip.compress(wire(record),mtime=0))
        if (i+1)%32==0:
            print("pairs",i+1,counts["complete_conditional_PMFs"],flush=True)
    recheck()
    receipt = dict(mode=mode,counts=counts,pairs=PAIRS,signature_count=len(signatures),
                   seal=pin(sealed),entropy=pin(tape),cpu_ns=cpu()-u,wall_ns=clock()-t)
    persist(dest/"complete",wire(receipt))
    print(json.dumps(receipt,sort_keys=True))


if __name__=="__main__":
    os.umask(0o077)
    handles = []
    try:
        main(sys.argv[1],*map(Path,sys.argv[2:]),handles)
    finally:
        while handles:
            os.close(handles.pop())
