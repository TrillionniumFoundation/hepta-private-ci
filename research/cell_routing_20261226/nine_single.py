"""Independent, fixed-size confirmation of ONE actor following a failed mixture.

No search, route coin, repeated score, or candidate replacement. All decisions
on the new sample use only the global test. Historical code owns proposals,
reachable-state enumeration and the paired risk accumulation.
"""
from collections import Counter
from fractions import Fraction as Q
import gzip
import json
import os
from pathlib import Path
import re
import sys
import time
from hashlib import sha256

from nine_marginal import (SPLITS,LAWS,K,check,floor,pin,verify,MANIFEST,FREEZE)
from nine_original import checked
from nine_side import Study
from nine_iut import (Empirical,Panel,Data,LIMIT,ETA,EPS,LOW,RATE,SCALE,
                      lower_log,ceil)
from nine_fresh import wire,retain,names,propose

ACTORS = ("e6","naive_q46_b17_side")
BLOCK = 512
BLOCKS = 512
N = BLOCK*BLOCKS
CUTOFF = 7
NS = "hepta-single-528c-20261229-v2"
PREVIOUS = "829667ee1582023d0fae31f73462c1c39b65320d9b8cbee6cafd3f0e05f1f94c"
DESIGN = "68f870cca59b33d59a94a982e5c10c648428a6ea73d3636374abc8a1587035f8"
FILES = ("nine_single.py","NINE_SINGLE_PLAN.md","nine_fresh.py","nine_marginal.py",
         "nine_iut.py","nine_side.py","nine_original.py","nine_route.py","nine_surface.py",
         "nine_iut_check.py","nine_surface.json","nine_iut_result.json")


class Sample(Data):
    def __init__(self,split,record):
        check(set(record)==set(ACTORS),"one candidate")
        self.split = split
        p,q = [record[a] for a in ACTORS]
        self.mean = q[0]-p[0]
        self.calls = p[1]-q[1]
        self.positive,self.negative = Counter(),Counter()
        self.raw = []
        for j,(score,count,atoms) in enumerate((p,q)):
            check(Q(-LIMIT[split],RATE)<=score<=1 and 1<=count<=7,"moments")
            mass = []
            for gain,prob in atoms:
                x = -RATE*gain
                check(LOW<=x<=LIMIT[split] and 0<prob<=1,"bounds")
                n = floor(K*prob)
                if j:
                    self.negative[ceil(x-EPS)] += ceil(K*prob)
                else:
                    self.positive[floor(x+EPS)] += n
                mass.append((-gain,n))
            self.raw.append(mass)


class SingleTail(Empirical):
    def add(self,r):
        # Same denominator as Empirical.tail, full mass on one active branch.
        self.count += 1
        self.gains[0] += floor(K*r.mean)
        self.gains[1] += floor(K*r.calls)
        for j,support in enumerate(r.raw):
            for loss,n in support:
                self.table[j][loss] += 16*n


def fourth(sums,bound):
    u = Q(2,5*bound)
    a,b,c,d = sums
    return u*a-u**2*b/2+u**3*c/3-5*u**4*d/12


class SinglePanel(Panel):
    def __init__(self,key):
        super().__init__(key)
        self.empirical = SingleTail()
        self.powers = [[0]*4 for _ in range(2)]

    def add(self,rows):
        super().add(rows)
        for i,field in enumerate(("mean","calls")):
            y = sum(floor(K*getattr(r,field)) for r in rows)
            for j in range(4):
                self.powers[i][j] += y**(j+1)

    def summary(self):
        gains = []
        for i,w in enumerate(self.bounds):
            check(self.powers[i][:2]==self.stats[i],"paired moments")
            gains.append(fourth(self.powers[i],w))
        risk = []
        for k,a,b in self.mom.items():
            B = self.bound(k)
            check(a*a<=self.n*b<=self.n**2*B*B,"hinge moments")
            risk.append((lower_log(a,b,B),k))
        val,idx = min(risk)
        scores = [gains[0],val,gains[1]]
        return dict(pairs=self.n,cohort=self.key[0],law=self.key[1],eta=self.eta,
                    empirical=self.empirical.report(),thresholds=len(risk),worst_k=idx,
                    log_lower_floor=[floor(x*SCALE) for x in scores],
                    above=[x>CUTOFF for x in scores],risk_above=sum(x>CUTOFF for x,_ in risk),
                    moment_sums=[[str(x) for x in lane] for lane in self.powers],
                    linear_bounds=[str(w) for w in self.bounds])


def consume(panels,pair):
    for law in LAWS:
        rows = [Sample(s,pair[s][law]) for s in SPLITS]
        for row in rows:
            panels[row.split,law].add([row])
        panels["pooled",law].add(rows)


def new():
    return {(s,l):SinglePanel((s,l)) for s in (*SPLITS,"pooled") for l in LAWS}


def result(panels,n):
    check(list(panels)==list(new()) and all(p.n==n for p in panels.values()),"all pairs")
    rows = [p.summary() for p in panels.values()]
    return dict(rows=rows,joint=all(all(p["above"]) for p in rows),
                log_scale=SCALE,display_scale=10**18,threshold=CUTOFF)


def fixed(root,n=BLOCK):
    old = root/"old"
    study = Study(root,old/"FROZEN_BINDING.private.json",ACTORS,2*n)
    locked = checked(old/"OUTPUT_MANIFEST.private.json",dict(bytes=485180,sha256=MANIFEST))
    tag = "CANDIDATES_BEFORE_TRUTH_AND_ENTROPY.private.json"
    expected = json.loads(locked)["files"][tag]
    study.attach(checked(old/tag,expected),expected)
    check(study.s.api.proposal_identity["choice_call_count"]==6,"sampler")
    return study


def source():
    base = Path(__file__).resolve().parent
    book = {name:pin((base/name).read_bytes()) for name in FILES}
    check(book["nine_surface.json"]["sha256"]==DESIGN and
          book["nine_iut_result.json"]["sha256"]==PREVIOUS,"development files")
    return book


def intent(root,commit):
    check(re.fullmatch("[0-9a-f]{40}",commit),"commit")
    s = fixed(root).s
    return dict(schema="hepta.single.v2",revision=commit,namespace=NS,files=source(),
                source="os.urandom",pair_bytes=32,pairs=N,blocks=BLOCKS,redraws=0,
                actors=ACTORS,original_freeze=FREEZE,proposals=s.api.proposal_identity,
                retain_duplicates=True,python=sys.version.split()[0],numpy=s.numpy.__version__,
                prior="failed v1 is development",cutoff=CUTOFF,eta=ETA,
                external_assumption="independent new pairs conditional on design")


def acquire(root,out,commit):
    out.mkdir(mode=0o700)
    shown = wire(intent(root,commit))
    stamp = retain(out/"intent.json",shown)
    t = str(time.time_ns())
    tape = os.urandom(32*N)
    check(len(tape)==32*N,"draw")
    receipt = dict(frozen=stamp,acquired_unix_ns=t,tape=retain(out/"entropy.private",tape))
    anchor = retain(out/"receipt.json",wire(receipt))
    print(wire(dict(intent=json.loads(shown),receipt=receipt,anchor=anchor["sha256"])).decode(),
          end="",flush=True)


def bind(root,out,anchor):
    raw = (out/"receipt.json").read_bytes()
    check(pin(raw)["sha256"]==anchor,"anchor")
    receipt = json.loads(raw)
    shown = checked(out/"intent.json",receipt["frozen"])
    rev = json.loads(shown)["revision"]
    check(shown==wire(intent(root,rev)),"bound source")
    tape = checked(out/"entropy.private",receipt["tape"])
    check(len(tape)==N*32,"extent")
    return tape,receipt,rev


def generate(root,tape,namespace,lo,n):
    check(0<n<=BLOCK and lo>=0 and len(tape)>=32*(lo+n),"range")
    study = fixed(root,n)
    chunks = []
    for i in range(lo,lo+n):
        for j,s in enumerate(SPLITS):
            world = propose(study,tape,namespace,i,j)
            ident = sha256(study.s.api.signature(world).encode()).hexdigest()
            table = study.run(world)
            law = {k:{a:study.s.domain.distribution_wire(p) for a,p in z.items()}
                   for k,z in table.items()}
            chunks.append(wire(dict(index=i,split=s,public=pin(wire(world)),signature=ident,
                                    laws=law)))
    check(study.s.counts["original_rng_choice_calls"]==12*n,"six choices per world")
    return gzip.compress(b"".join(chunks),compresslevel=2,mtime=0),study.report()


def batch(root,out,anchor,start,end):
    tape,_,_ = bind(root,out,anchor)
    check(0<=start<end<=BLOCKS,"interval")
    for i in range(start,end):
        f,g = names(out,i)
        if g.exists():
            m = json.loads(g.read_bytes())
            check((m["index"],m["anchor"])==(i,anchor),"old block")
            checked(f,m["data"])
        else:
            raw,info = generate(root,tape,NS,i*BLOCK,BLOCK)
            if f.exists():
                check(f.read_bytes()==raw,"exact interruption replay")
            else:
                retain(f,raw)
            retain(g,wire(dict(anchor=anchor,index=i,data=pin(raw),**info)))
        if i==start or i%16==15:
            print("complete",i+1,"of",BLOCKS,flush=True)


def read(raw,lo,n,seen):
    lines = gzip.decompress(raw).splitlines()
    check(len(lines)==2*n,"coverage")
    for j in range(n):
        pair = {}
        for k,s in enumerate(SPLITS):
            d = json.loads(lines[2*j+k])
            check((d["index"],d["split"])==(lo+j,s) and set(d["laws"])==set(LAWS),"order")
            seen.add(d["signature"])
            pair[s] = {law:{a:verify(r) for a,r in table.items()}
                       for law,table in d["laws"].items()}
        yield pair


def score(root,out,anchor,dest):
    _,receipt,rev = bind(root,out,anchor)
    states = new()
    seen = set()
    blocks = []
    start = time.monotonic()
    for i in range(BLOCKS):
        f,g = names(out,i)
        m = json.loads(g.read_bytes())
        check((m["anchor"],m["index"],m["pmfs"],m["worlds"])==
              (anchor,i,BLOCK*8,BLOCK*2),"block")
        raw = checked(f,m["data"])
        for pair in read(raw,i*BLOCK,BLOCK,seen):
            consume(states,pair)
        blocks.append(m)
        if i%32==31:
            print("read",i+1,flush=True)
    output = dict(schema="hepta.single.score.v2",source=source(),revision=rev,
                  receipt=receipt,anchor=anchor,pairs=N,worlds=2*N,
                  blocks=blocks,pmfs=8*N,forwards=sum(r["forwards"] for r in blocks),
                  rng_calls=12*N,retained_duplicates=2*N-len(seen),
                  comparison=result(states,N),score_seconds=time.monotonic()-start,
                  conditional_generator_only=True,settlement=False,active=False)
    retain(dest,wire(output))
    print("joint",output["comparison"]["joint"],flush=True)


def mechanics(root):
    source()
    tape = bytes(range(256))
    raw,info = generate(root,tape,NS+"-mechanics",0,8)
    check(generate(root,tape,NS+"-mechanics",0,8)[0]==raw,"mechanics replay")
    state = new()
    for pair in read(raw,0,8,set()):
        consume(state,pair)
    check(len(result(state,8)["rows"])==6,"panels")
    print(wire(dict(mechanics=pin(raw),**info)).decode(),flush=True)


if __name__=="__main__":
    os.umask(0o077)
    op,path,*args = sys.argv[1:]
    root = Path(path).resolve(strict=True)
    if op=="mechanics":
        mechanics(root)
    elif op=="acquire":
        acquire(root,Path(args[0]),args[1])
    elif op=="batch":
        batch(root,Path(args[0]),args[1],int(args[2]),int(args[3]))
    elif op=="score":
        score(root,Path(args[0]),args[1],Path(args[2]))
    else:
        raise ValueError("command")
