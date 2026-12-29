"""Freeze, one draw, bounded blocks, then one full-sample paired analysis.

The archival seal is used only to load the original frozen model family and
its independent transition table. The new router was selected on BOTH old
evaluation laws. No new selection or prediction feedback occurs here.
"""
from pathlib import Path
from hashlib import sha256
import gzip
import json
import os
import re
import sys
import time

from nine_marginal import check, verify, pin, FREEZE, MANIFEST, SPLITS, LAWS
from nine_original import checked
from nine_side import Study
from nine_iut import ARMS, WEIGHTS, panels, update, finish

BLOCK = 512
BLOCKS = 256
N = BLOCK*BLOCKS
NS = "hepta-route-528c-20261229-v1"
DEV = "7f7da57b151c4edfc88ca0d5bdf83579fe18825d6f27691aa2df9bda615a92c2"
SOURCES = ("nine_marginal.py","nine_original.py","nine_side.py","nine_route.py",
           "nine_iut.py","nine_fresh.py","NINE_IUT_PLAN.md","nine_route.json")


def wire(d):
    return (json.dumps(d,allow_nan=False,sort_keys=True,separators=(",",":"))+"\n").encode()


def retain(path, raw):
    with path.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    return pin(raw)


def source():
    base = Path(__file__).resolve().parent
    files = {p:pin((base/p).read_bytes()) for p in SOURCES}
    check(files["nine_route.json"]["sha256"]==DEV,"development")
    return files


def fixed(root, size=BLOCK):
    old = root/"old"
    study = Study(root,old/"FROZEN_BINDING.private.json",ARMS,2*size)
    inv = json.loads(checked(old/"OUTPUT_MANIFEST.private.json",
                             dict(bytes=485180,sha256=MANIFEST)))["files"]
    tag = "CANDIDATES_BEFORE_TRUTH_AND_ENTROPY.private.json"
    historical = checked(old/tag,inv[tag])
    study.attach(historical,inv[tag])
    check(study.s.api.proposal_identity["choice_call_count"]==6,"generator")
    return study


def intent(root, commit):
    check(re.fullmatch("[0-9a-f]{40}",commit) is not None,"revision")
    study = fixed(root)
    return dict(schema="hepta.route.holdout.intent.v1",namespace=NS,revision=commit,
                files=source(),actors=ARMS,weights=WEIGHTS,selection="archived_both_laws",
                proposals=study.s.api.proposal_identity,original_freeze=FREEZE,blocks=BLOCKS,
                pairs=N,pair_bytes=32,retain_duplicates=True,redraws=0,source="os.urandom",
                external_assumption="independent pairs",first_draw_after_intent=True,
                python=sys.version.split()[0],numpy=study.s.numpy.__version__)


def acquire(root,out,commit):
    out.mkdir(mode=0o700)
    plan = wire(intent(root,commit))
    frozen = retain(out/"intent.json",plan)
    ts = time.time_ns()
    tape = os.urandom(32*N)
    check(len(tape)==32*N,"tape")
    receipt = dict(frozen=frozen,acquired_unix_ns=ts,tape=retain(out/"entropy.private",tape))
    retain(out/"receipt.json",wire(receipt))
    print(json.dumps(dict(receipt=receipt,anchor=pin(wire(receipt))["sha256"]),sort_keys=True),flush=True)


def bind(root,out,anchor):
    raw = (out/"receipt.json").read_bytes()
    check(pin(raw)["sha256"]==anchor,"receipt anchor")
    receipt = json.loads(raw)
    plan = checked(out/"intent.json",receipt["frozen"])
    rev = json.loads(plan)["revision"]
    check(plan==wire(intent(root,rev)),"original frozen intent")
    tape = checked(out/"entropy.private",receipt["tape"])
    check(len(tape)==32*N,"tape extent")
    return rev,tape,receipt


def propose(study, tape, namespace, index, j):
    w = 2*index+j
    split = SPLITS[j]
    s = study.s
    seed = int.from_bytes(tape[16*w:16*(w+1)],"big")
    c = s.counts
    c["PCG64_constructor_attempts"] += 1
    stream = s.numpy.random.default_rng(seed)
    check(type(stream.bit_generator) is s.numpy.random.PCG64,"generator")
    rng = s.d.CountedRng(stream)
    proto = s.api.ctx.protocol
    domain = proto["train_domain" if j==0 else "ood_domain"]
    c["original_single_proposal_attempts"] += 1
    config = dict(namespace=namespace,prior_distances=proto["prior_distances"])
    public = s.api.draw(config,s.api.ctx,domain,rng,split,index)
    c["original_rng_choice_calls"] += rng.calls
    study.budget(c)
    check(rng.calls==6 and public["id"]==f"{namespace}/{split}/{index}","six choices")
    return public


def generate(root,tape,namespace,lo,size):
    study = fixed(root,size)
    check(size<=BLOCK and 0<=lo and len(tape)>=32*(lo+size),"bounds")
    data = bytearray()
    for i in range(lo,lo+size):
        for j,split in enumerate(SPLITS):
            p = propose(study,tape,namespace,i,j)
            signature = sha256(study.s.api.signature(p).encode()).hexdigest()
            laws = study.run(p)
            records = {law:{a:study.s.domain.distribution_wire(r) for a,r in arms.items()}
                       for law,arms in laws.items()}
            data.extend(wire(dict(index=i,split=split,public=pin(wire(p)),signature=signature,
                                  laws=records)))
    report = study.report()
    check(study.s.counts["original_rng_choice_calls"]==12*size,"sampling budget")
    return gzip.compress(bytes(data),compresslevel=2,mtime=0),report


def names(out,i):
    return out/f"block_{i:03}.jsonl.gz",out/f"block_{i:03}.json"


def batch(root,out,anchor,first,last):
    _,tape,_ = bind(root,out,anchor)
    check(0<=first<last<=BLOCKS,"range")
    for i in range(first,last):
        f,g = names(out,i)
        if g.exists():
            done = json.loads(g.read_bytes())
            check(done["index"]==i and done["anchor"]==anchor,"prior block")
            checked(f,done["data"])
            continue
        raw,r = generate(root,tape,NS,i*BLOCK,BLOCK)
        if f.exists():
            check(f.read_bytes()==raw,"interrupted block bytes")
        else:
            retain(f,raw)
        retain(g,wire(dict(anchor=anchor,index=i,data=pin(raw),**r)))
        if i%8==7 or i==first:
            print("complete",i+1,"of",BLOCKS,"time",time.time_ns(),flush=True)


def decode(raw,lo,size,signatures):
    lines = gzip.decompress(raw).splitlines()
    check(len(lines)==2*size,"record count")
    for i in range(size):
        pair = {}
        for j,split in enumerate(SPLITS):
            d = json.loads(lines[2*i+j])
            check((d["index"],d["split"])==(lo+i,split) and set(d["laws"])==set(LAWS),
                  "order and laws")
            signatures.add(d["signature"])
            pair[split] = {}
            for law,m in d["laws"].items():
                check(set(m)==set(ARMS),"panel")
                pair[split][law] = {a:verify(r) for a,r in m.items()}
        yield pair


def score(root,out,anchor,dest):
    rev,tape,receipt = bind(root,out,anchor)
    book = panels()
    sig = set()
    pmfs = calls = 0
    all_blocks = []
    start = time.monotonic()
    for i in range(BLOCKS):
        f,g = names(out,i)
        r = json.loads(g.read_bytes())
        check((r["anchor"],r["index"],r["worlds"],r["pmfs"])==
              (anchor,i,2*BLOCK,12*BLOCK),"complete block")
        raw = checked(f,r["data"])
        pmfs += r["pmfs"]
        calls += r["forwards"]
        all_blocks.append(r)
        for pair in decode(raw,i*BLOCK,BLOCK,sig):
            update(book,pair)
        if i%16==15:
            print("read",i+1,flush=True)
    check(pmfs==12*N and all(p.n==N for p in book.values()),"complete fixed sample")
    result = dict(schema="hepta.route.holdout.summary.v1",revision=rev,source=source(),
                  receipt=receipt,anchor=anchor,blocks=all_blocks,pairs=N,worlds=2*N,
                  retained_duplicates=2*N-len(sig),rng_calls=12*N,pmfs=pmfs,forwards=calls,
                  scope="conditional_generator_only",active=False,settlement=False,
                  comparison=finish(book),score_seconds=time.monotonic()-start)
    retain(dest,wire(result))
    print("joint",result["comparison"]["joint"],pmfs,calls,flush=True)


def mechanics(root):
    # Deterministic implementation check only. Never inspect an effect.
    probe = bytes(range(256))
    data,r = generate(root,probe,NS+"-mechanics",0,8)
    check(generate(root,probe,NS+"-mechanics",0,8)[0]==data,"byte replay")
    book = panels()
    for pair in decode(data,0,8,set()):
        update(book,pair)
    check(len(finish(book)["rows"])==6,"mechanics")
    print(json.dumps(dict(mechanics=pin(data),**r),sort_keys=True))


if __name__=="__main__":
    os.umask(0o077)
    cmd,root,*args = sys.argv[1:]
    root = Path(root).resolve(strict=True)
    if cmd=="mechanics":
        mechanics(root)
    elif cmd=="acquire":
        acquire(root,Path(args[0]),args[1])
    elif cmd=="batch":
        batch(root,Path(args[0]),args[1],int(args[2]),int(args[3]))
    elif cmd=="score":
        score(root,Path(args[0]),args[1],Path(args[2]))
    else:
        raise ValueError("operation")
