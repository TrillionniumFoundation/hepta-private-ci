"""Native training, scoring and sampling against previously recorded corpus panels."""
from hashlib import sha256
from math import fsum,log2
import json
import multiprocessing as mp
from pathlib import Path
from random import Random
from struct import iter_unpack
import sys
from time import perf_counter_ns

from massive_panel import body,digest,require,tidy
from utf8_equal import prepare
from utf8_equal_samples import samples
from utf8_native_suffix import Native,Reference,PIN
from utf8_content import STOP,UNIT,encode
from utf8_parallel import panel
from utf8_suffix import fingerprint

PRIOR="cbe6f2c68666bafb8e33ccf05f7a4bf3403fc0bda01006aefca9eb1b54a0ef84"


def batches(words):
    row=[]
    for w in words:
        v=encode([w])
        if len(row)+len(v)>32000:
            yield row
            row=[]
        row.extend(v)
    if row:
        yield row


def emit_one(net,lib,index,trainset):
    r=Random(91817+index)
    tickets=[r.randrange(UNIT**2) for _ in range(1024)]
    raw,elapsed,_=net.run(lib,tickets,True,False)
    buf=bytearray()
    full=[]
    for x,a,p,h in iter_unpack("<Qddd",raw):
        if x==STOP:
            full.append(buf.decode("utf8"))
            buf.clear()
        else:
            buf.append(x)
    unseen={tidy(w) for w in full if w.isprintable() and tidy(w)}-trainset
    return dict(events=len(tickets),complete=len(full),remaining=len(buf),distinct_unseen=len(unseen),
                hash=sha256(raw).hexdigest(),native_ns=elapsed)


def run_one(args):
    j,so,phrases,prior,panels,universe=args
    lib=Native(so)
    reference=Reference(phrases)
    require(fingerprint(reference.params)==prior["suffix"] and
            prior["raw"]==dict(events=len(reference.training),
                sha256=sha256(reference.native.raw()).hexdigest()),"prior parameters")
    _,elapsed,probe=reference.run(lib,[])
    record=dict(index=j,training=elapsed,maximum_probe=probe,panels={})
    for name,words in panels.items():
        h=sha256()
        times=[]
        stop=[]
        base=[]
        suff=[]
        for seq in batches(words):
            raw,dt,_=reference.run(lib,seq,False,False)
            h.update(raw)
            times.append(dt)
            for x,q,p,z in iter_unpack("<Qddd",raw):
                if x==STOP:
                    stop.append(-log2(z))
                else:
                    base.append(-log2(q))
                    suff.append(-log2(p))
                    if z:
                        stop.append(-log2(1-z))
        record["panels"][name]=dict(events=len(words)+len(base),bytes=len(base),
            boundary=len(stop),stop=fsum(stop),base=fsum(base),suffix=fsum(suff),
            digest=h.hexdigest(),elapsed=times)
    record["draws"]=emit_one(reference,lib,j,universe)
    return record


def trial(so,old,a,b,initial,catalog):
    require(sha256(catalog.read_bytes()).hexdigest()==PRIOR,"prior")
    doc=json.loads(catalog.read_bytes())
    cells,_=prepare(old,a,initial)
    original,_,_=panel(a)
    groups=cells+original[1:]
    require(len(groups)==28,"all cells")
    phrases=sum(groups,[])
    universe={tidy(w) for w in phrases}
    panels={}
    for k,(ids,words,keep,classes) in samples(a,b,phrases).items():
        sample=doc["panels"][k]
        require(digest(words)==sample["phrases"] and digest(ids)==sample["ids"] and
            sum(keep)==sample["eligible"] and classes==sample["classes"],"test")
        panels[k]=words
    jobs=[(j,so,w,doc["models"][j],panels,universe) for j,w in enumerate(groups)]
    runs=[]
    start=perf_counter_ns()
    with mp.get_context("spawn").Pool(4) as pool:
        for row in pool.imap(run_one,jobs,chunksize=1):
            runs.append(row)
            print(len(runs),row["draws"]["complete"],row["maximum_probe"],file=sys.stderr,flush=True)
    return dict(kernel=PIN,source=PRIOR,wall_ns=perf_counter_ns()-start,runs=runs)


if __name__=="__main__":
    sys.stdout.buffer.write(body(trial(*map(Path,sys.argv[1:])))+b"\n")
