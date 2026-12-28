"""Rebuild all readouts from typed public bytes and verify each native event."""
from hashlib import sha256
from itertools import chain
from math import fsum,log2
from pathlib import Path
from random import Random
from struct import iter_unpack,pack
import sys

from byte_local import Local
from clinc_panel import TEST,TRAIN,VALID,extract
from hazard_replay import inputs
from massive_panel import LANG,body,digest,require,tidy
from utf8_content import (IMAGE,Kernel,LETTERS,LIMIT,Prefix,SETS,SIZE,STOP,UNIT,
                          encode,frame,replay,size,train)

SCALE=(22,44,89,178)
MEASURES=("uniform","global","local","native")


def controls(table,word):
    mem=Local()
    p=Prefix()
    for x in encode([word]):
        key=p.slot()
        s=key[0]
        global_row=table.rows[s,-1]
        def values(y):
            u=1./len(LETTERS[s])
            g=(global_row[y]+1)/(global_row[-1]+len(LETTERS[s]))
            l=mem.predict(SETS[s],y)
            a,b=table.factors(key,y)
            return u,g,l,a/b
        probabilities=values(x)
        stops=values(STOP) if s==0 and x!=STOP else (0.,)*4
        yield x,probabilities,stops
        mem.learn(SETS[s],x)
        p.append(x)


def metrics(table,word,native):
    joint=[[] for _ in range(4)]
    content=[[] for _ in range(4)]
    for x,p,stop in controls(table,word):
        y,prob=next(native)
        require(x==y and prob==p[3] and 0<prob<=1,"native symbol and probability")
        for i,v in enumerate(p):
            joint[i].append(-log2(v))
            if x!=STOP:
                content[i].append(-log2(v/(1-stop[i])))
    return dict(length=len(joint[0]),joint=list(map(fsum,joint)),content=list(map(fsum,content)))


def summary(rows):
    length=sum(r["length"] for r in rows)
    result=dict(strings=len(rows),bytes=length-len(rows))
    for name,n in (("joint",length),("content",length-len(rows))):
        result[name]={}
        for i,arm in enumerate(MEASURES):
            bits=fsum(row[name][i] for row in rows)
            values=[r[name][i]-r[name][3] for r in rows]
            result[name][arm]=dict(bits_per_event=bits/n,
                native_wins=sum(d>0 for d in values),native_losses=sum(d<0 for d in values))
    return result


def batch(words):
    store=[]
    n=0
    for w in words:
        m=len(w.encode())+1
        require(m<=LIMIT,"input length")
        if n+m>LIMIT:
            yield store
            n=0
            store=[]
        store.append(w)
        n+=m
    if store:
        yield store


def evaluate(call,training,table,words,group):
    lab=sha256()
    rows=[]
    runs=0
    for items in batch(words):
        symbols=encode(items)
        data=call(training,symbols,0)
        require(data[:SIZE]==table.raw(),"trained table")
        events=data[SIZE:]
        lab.update(events)
        native=iter_unpack("<Qd",events)
        rows.extend(metrics(table,w,native) for w in items)
        require(next(native,None) is None,"no extra events")
        runs+=1
    output=dict(calls=runs,events=lab.hexdigest(),overall=summary(rows))
    if group:
        output["languages"]={lang:summary(rows[i::10]) for i,lang in enumerate(LANG)}
        output["seen"]=summary([r for i,r in enumerate(rows) if i%10<4])
        output["transfer"]=summary([r for i,r in enumerate(rows) if i%10>=4])
    return output


def independent(call,training,table,words):
    # Each 3,000-ticket segment has a fresh prefix. Count unfinished suffixes too.
    rng=Random(52823887)
    known={tidy(w) for w in words}
    seen=set()
    complete=novel=nonempty=printable=prefixes=events=0
    record=sha256()
    for _ in range(16):
        tickets=[rng.randrange(UNIT) for _ in range(LIMIT)]
        data=call(training,tickets,1)
        require(data[:SIZE]==table.raw(),"rollout parameters")
        seq=data[SIZE:]
        require(b"".join(pack("<Qd",y,p) for y,p in replay(table,tickets,1))==seq,"rollout identity")
        record.update(seq)
        text=bytearray()
        for y,p in iter_unpack("<Qd",seq):
            events+=1
            if y==STOP:
                w=text.decode("utf8","strict")
                complete+=1
                nonempty+=int(bool(tidy(w)))
                if tidy(w) and w.isprintable():
                    printable+=1
                    if tidy(w) not in known and tidy(w) not in seen:
                        novel+=1
                seen.add(tidy(w))
                text.clear()
            else:
                text.append(y)
        prefixes+=int(bool(text))
    return dict(calls=16,tickets=events,complete=complete,nonempty=nonempty,printable=printable,
                printable_unique_new=novel,nonempty_unfinished_suffixes=prefixes,
                outputs=record.hexdigest())


def verify(kernel,archive,src):
    words,sets=inputs(archive)
    _,all_words,_=extract(src)
    b=all_words[TRAIN+VALID:TRAIN+VALID+TEST]
    require(len(b)==4500,"domain B")
    groups=dict(zip(("first","sixth","eighth","clinc"),[*sets,b],strict=True))
    cells=[words[i:i+178] for i in range(0,len(words),178)]
    require(len(cells)==4 and all(len(w)==178 for w in cells),"cells")
    calls=0
    def call(training,items,sample=0):
        nonlocal calls
        length=size(len(items))
        rc,data=kernel.invoke(frame(training,items,sample),length,length)
        calls+=1
        require(rc==0 and len(data)==length,"HIA")
        return data
    results={}
    for count in SCALE:
        parts=[encode(w[:count]) for w in cells]
        total=list(chain.from_iterable(parts))
        table=train(total)
        combined=train([])
        for part in parts:
            c=train(part)
            require(call(part,[])==c.raw(),"cell table")
            combined=combined.merge(c)
        require(combined.raw()==table.raw(),"additivity")
        for j,p in enumerate(parts):
            remainder=list(chain.from_iterable(parts[:j]+parts[j+1:]))
            require(combined.merge(train(p),-1).raw()==call(remainder,[]),"withdrawal")
        results[str(count)]=dict(training_events=len(total),table=sha256(table.raw()).hexdigest(),
            panels={name:evaluate(call,total,table,w,name!="clinc") for name,w in groups.items()})
        print("verified",count,calls,file=sys.stderr,flush=True)
    sampled=independent(call,total,table,words)
    last=results["178"]["panels"]
    comparisons={}
    for name,panel in last.items():
        tests={"all":panel["overall"]} if name=="clinc" else panel["languages"]
        for label,z in tests.items():
            failed=[]
            for mode in ("joint","content"):
                for control in ("global","local"):
                    c=z[mode][control]
                    if (z[mode]["native"]["bits_per_event"]>=c["bits_per_event"]
                        or c["native_wins"]<=c["native_losses"]):
                        failed.append(mode+"/"+control)
            comparisons[name+"/"+label]=failed
    curves={}
    for name in groups:
        for key in (("overall",) if name=="clinc" else ("seen","transfer")):
            p=[results[str(n)]["panels"][name][key]["content"]["native"]["bits_per_event"]
               for n in SCALE]
            curves[name+"/"+key]=all(a>b for a,b in zip(p,p[1:]))
    return dict(kernel=IMAGE,calls=calls,training=digest(words),panels={k:digest(v) for k,v in groups.items()},
                sizes=results,generation=sampled,descending=curves,failures=comparisons,
                content_gate=not any(comparisons.values()),growth_gate=all(curves.values()),
                rollout_gate=sampled["complete"]>=256 and sampled["printable_unique_new"]>=256)


if __name__=="__main__":
    sys.stdout.buffer.write(body(verify(Kernel(sys.argv[1]),Path(sys.argv[2]),Path(sys.argv[3])))+b"\n")
