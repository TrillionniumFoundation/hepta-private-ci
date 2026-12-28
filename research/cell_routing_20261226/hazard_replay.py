"""Generate boundary events from public UTF-8 strings and compare two summation rules."""
from hashlib import sha256
from math import fsum,log2
from pathlib import Path
from struct import pack
import json
import sys

from hazard import BASE,PRIORS,boundaries,channels,previous,readout,train
from hazard_input import PANEL,TEXT
from massive_panel import LANG,body,digest,flatten,read,require,views

ROOT=Path(__file__).resolve().parent


def load(name,pin):
    data=(ROOT/name).read_bytes()
    require(sha256(data).hexdigest()==pin,"pinned "+name)
    return json.loads(data)


def inputs(path):
    docs=read(path)
    panel,words=views(docs)
    require(sha256(body(panel)+b"\n").hexdigest()==PANEL and
            sha256(body(words)+b"\n").hexdigest()==TEXT,"initial panel")
    per_cell=[[] for _ in range(4)]
    rows=[]
    for (part,i,j,label),text in zip(flatten(panel),words,strict=True):
        if part=="train" and len(per_cell[j])<178:
            per_cell[j].append(text)
        if part=="test":
            rows.append(text)
    def get(sample):
        result=[docs[lang][str(i)][-1] for i,k in sample["selection"] for lang in LANG]
        require(digest(result)==sample["text"],"held out inputs")
        return result
    h=load("massive_h.json","374f19ca707bc93b78ebb6cb21e26b907fe159f663d6a705d9e780ef07614c38")
    z=load("hazard_eighth.json","1c46743534eb0c056ab715580c3c4f24203e5361c9643b1f1c019f37d1c82bab")
    test=[rows,get(h["sixth"]),get(z)]
    require(list(map(len,per_cell))==[178]*4 and list(map(len,test))==[2320,2900,1600],"counts")
    return sum(per_cell,[]),test


def code(word):
    return [4*len(c.encode())+previous(c) for c in word]+[0]


def events(words):
    return [x for word in words for x in code(word)]


def frame(first,second):
    return pack(f"<{2+len(first)+len(second)}Q",len(first),len(second),*first,*second)


def ordered(head,word):
    ws=ps=PRIORS
    losses=[]
    exact=[]
    result=bytearray()
    for event in boundaries(word):
        likelihood=channels(head,*event)[0]
        x,y,z=[p*mass for p,mass in zip(ws,likelihood,strict=True)]
        prob=(x+y)+z
        ws=x/prob,y/prob,z/prob
        result.extend(pack("<4d",prob,*ws))
        faithful=[p*mass for p,mass in zip(ps,likelihood,strict=True)]
        den=fsum(faithful)
        ps=tuple(t/den for t in faithful)
        exact.append(-log2(den))
        losses.append(-log2(prob))
    return bytes(result),abs(fsum(losses)-fsum(exact)),fsum(exact)


def tables(training):
    state=train(training)
    head=readout(state)
    return state,head,pack("<256Q128d",*state,*head)


def packets(words,limit):
    row=[]
    n=0
    for w in words:
        cost=len(w)+1
        require(cost<=limit,"bounded string")
        if n+cost>limit:
            yield row
            row=[]
            n=0
        row.append(w)
        n+=cost
    if row:
        yield row


def exercise(archive,machine=None):
    import time
    training,tests=inputs(archive)
    state,head,before=tables(training)
    data=events(training)
    previous_run=json.loads((ROOT/"hazard_trial.json").read_text())
    require(digest(state)=="d891d8553d983d4aa3b5a2a5480b30d52efa817232433764e6375c014bfcce1a"
            and len(data)==26963,"actual training sufficient statistics")
    elapsed=[]
    def check(raw,expected):
        if machine is not None:
            t=time.perf_counter_ns()
            rc,actual=machine.invoke(raw,len(expected),len(expected))
            elapsed.append(time.perf_counter_ns()-t)
            require(rc==0 and actual==expected,"native stream")
    check(frame(data,[]),before)
    reports={}
    for name,words in zip(("first","sixth","eighth"),tests,strict=True):
        prev=previous_run["panels"][name]["178"]["all"]
        ref=[ordered(head,w) for w in words]
        worst=max(r[1] for r in ref)
        require(worst<=1e-8,"stepwise rounding")
        for group in ("seen","new"):
            total=fsum(r[2] for j,r in enumerate(ref) if (j%10<4)==(group=="seen"))
            require(abs(total-prev[group]["stop_bits"][1])<=1e-8,"earlier scores")
        all_output=b"".join(r[0] for r in ref)
        runs=[]
        for limit in (4000,1831):
            calls=i=0
            acc=sha256()
            for batch in packets(words,limit):
                block=events(batch)
                next_i=i+len(batch)
                expected=b"".join(r[0] for r in ref[i:next_i])
                require(len(block)*32==len(expected),"step count")
                check(frame(data,block),before+expected)
                acc.update(expected)
                i=next_i
                calls+=1
            require(i==len(words) and acc.digest()==sha256(all_output).digest(),"cut equivalence")
            runs.append(calls)
        reports[name]=dict(strings=len(words),events=len(all_output)//32,calls=runs,
                           output=sha256(all_output).hexdigest(),max_bits=worst)
    return dict(training=digest(state),table=sha256(before).hexdigest(),reports=reports),elapsed


if __name__=="__main__":
    machine=None
    if len(sys.argv)>2:
        from hazard_checks import Machine
        machine=Machine(sys.argv[2])
    result,elapsed=exercise(Path(sys.argv[1]),machine)
    if machine:
        print("native calls",len(elapsed),"time_ns",sum(elapsed),file=sys.stderr)
    sys.stdout.buffer.write(body(result)+b"\n")
