"""Replay the held-out original ten-head denominator from ten raw HIA trainings."""
from hashlib import sha256
from math import log2,fsum
import json
import multiprocessing as mp
from pathlib import Path
from random import Random
from struct import iter_unpack
import sys
from time import perf_counter_ns

from massive_panel import body,digest,require,tidy
from utf8_content import STOP,UNIT
from utf8_equal import prepare
from utf8_native_all import batches,PRIOR
from utf8_parallel import panel
from utf8_protected import Kernel,Oracle,FORMAT
from utf8_split_history import bits
from utf8_suffix import JOINED,fingerprint
from utf8_switch_samples import samples

from utf8_switch_fixture import verified


def sample(net,lib,j,known):
    rng=Random(91817+j)
    seq=[rng.randrange(UNIT**2) for _ in range(1024)]
    raw,duration,_=net.run(lib,seq,True,False)
    words=[]
    buf=bytearray()
    for y,*_ in iter_unpack(FORMAT,raw):
        if y==STOP:
            words.append(buf.decode())
            buf.clear()
        else:
            buf.append(y)
    new={tidy(w) for w in words if w.isprintable() and tidy(w)}-known
    return dict(events=len(seq),complete=len(words),remaining=len(buf),novel=len(new),
                elapsed=duration,outputs=sha256(raw).hexdigest())


def score(net,lib,words):
    h=sha256()
    times=[]
    lengths=[]
    terms=[]
    gaps=[0.,0.]
    for seq in batches(words):
        raw,duration,_=net.run(lib,seq,False,False)
        times.append(duration)
        h.update(raw)
        for y,a,b,stop,f,g,q in iter_unpack(FORMAT,raw):
            if y==STOP:
                t=[fsum(v) for v in zip(*terms,strict=True)]
                require(len(t)==5 and t[3]<=t[2]+1+1e-8 and t[4]<=t[2]+2+1e-8,"floor")
                gaps[0]=max(gaps[0],abs(t[4]-bits([t[1],t[3]])))
                gaps[1]=max(gaps[1],t[4]-t[2])
                lengths.append(t)
                terms=[]
            else:
                terms.append([-log2(p) for p in (a,b,f,g,q)])
        require(not terms,"batch")
    require(len(lengths)==len(words) and gaps[0]<1e-8,"sequence mixture")
    v=sum(len(w.encode()) for w in words)
    return dict(rows=len(lengths),octets=v,events=v+len(words),outputs=h.hexdigest(),
                totals=[fsum(c) for c in zip(*lengths,strict=True)],gaps=gaps,elapsed=times),lengths


def single(args):
    so,j,text,meta,panels,known=args
    net=Oracle(text)
    lib=Kernel(so)
    require(fingerprint(net.params)==meta["suffix"] and meta["raw"]==
            dict(events=len(net.training),sha256=sha256(net.native.raw()).hexdigest()),"tables")
    _,elapsed,probe=net.run(lib,[])
    result=dict(index=j,train=elapsed,depth=probe,panels={})
    scores={}
    for name,words in panels.items():
        result["panels"][name],scores[name]=score(net,lib,words)
    result["draws"]=sample(net,lib,j,known)
    return result,scores


def run(so,old,a,b,initial,catalog,folder):
    require(sha256(catalog.read_bytes()).hexdigest()==PRIOR,"prior")
    models=json.loads(catalog.read_bytes())["models"]
    content=(folder/"utf8_switch_trial.json").read_bytes()
    frozen=verified(content)
    cells,_=prepare(old,a,initial)
    base,_,_=panel(a)
    past=sum(cells+base[1:],[])
    known=set(map(tidy,past))
    panels={}
    baseline={}
    for name,(ids,words,keep,k) in samples(a,b,past).items():
        ref=frozen[name]
        saved=(folder/(name+".switch")).read_bytes()
        flags,rows=json.loads(saved)
        require(sha256(saved).hexdigest()==ref["rows"] and flags==keep and k==ref["classes"]
            and digest(words)==ref["phrases"] and digest(ids)==ref["ids"],"sample")
        panels[name]=words
        baseline[name]=[r[1] for r in rows]
    jobs=[(so,j,cells[j],models[j],panels,known) for j in JOINED]
    result=[]
    scores=[]
    start=perf_counter_ns()
    with mp.get_context("spawn").Pool(4) as pool:
        for meta,values in pool.imap(single,jobs,chunksize=1):
            result.append(meta)
            scores.append(values)
            print(meta["index"],meta["draws"]["complete"],flush=True,file=sys.stderr)
    elapsed=perf_counter_ns()-start
    checks={}
    for key in panels:
        combined=[]
        for row in zip(*[v[key] for v in scores],strict=True):
            require(len({r[2] for r in row})==1,"shared local")
            combined.append([bits(t) for t in zip(*row,strict=True)])
        err=max(abs(r[4]-target) for r,target in zip(combined,baseline[key],strict=True))
        require(err<1e-8,"original full read")
        checks[key]=dict(max_error=err,totals=[fsum(t) for t in zip(*combined,strict=True)],
                rows=digest(combined))
    return dict(image=Kernel.pin,source=sha256(content).hexdigest(),checks=checks,wall_ns=elapsed,runs=result)


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(*map(Path,sys.argv[1:])))+b"\n")
