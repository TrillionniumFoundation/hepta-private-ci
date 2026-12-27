"""Coordinator constructs the training-only feedback. Do not pass targets to the learner."""
import json
from pathlib import Path
import sys
import zlib
from .wide_archive import samples,read,digest,letters,REVISION
from .wide_peer import BITS,FIELD,decode,need
from .identify import learn


def inputs(a,fixture):
    training = list(samples(dict(train=a["three_words.json"]["train"],held=[])))
    vocab = sorted(set().union(*(x for x,y in training)))
    need(len(vocab)==BITS and digest(vocab)==fixture["basis"],"vocabulary")
    bits = [sum((t in x)<<j for j,t in enumerate(vocab)) for x,y in training]
    ledger = a["three_ledger.json"]["methods"]
    candidates = []
    for key in "sqm":
        teacher = a["three_"+key+".json"]
        log = ledger[key]
        need(log["file"]==digest(teacher),"archive")
        margins = teacher["margins"][:192]
        old = list(map(sum,zip(*margins[:64],strict=True)))
        pred = [sum((64*v>b)<<c for c,(v,b) in enumerate(zip(row,old,strict=True))) for row in margins[64:]]
        need(digest([letters(v) for v in pred])==log["arms"]["tool"]["first"],"actions")
        candidates.append(pred)
    rows = []
    for j,(_,y) in enumerate(training):
        row = [(a[j],a[j]==y) for a in candidates]
        rows.append(row)
    packed = zlib.decompress(decode(fixture["queries"]))
    need(len(packed)==512*FIELD,"queries")
    xs = [int.from_bytes(packed[i:i+FIELD],"little") for i in range(0,len(packed),FIELD)]
    return bits,rows,xs


def fit(archive,fixture):
    xs,logs,queries = inputs(archive,fixture)
    # Remove ordering information within each batch before accessing the learner.
    order = [i for start in range(0,128,16) for i in sorted(range(start,start+16),key=xs.__getitem__)]
    # Identical features have identical coordinates in every candidate world.
    # Stable ties therefore do not disclose a different latent assignment.
    acts,report = learn([xs[i] for i in order],[logs[i] for i in order],queries)
    report.update(revision=REVISION,inputs=digest([xs,logs,queries]),order=digest(order),distinct=len(set(xs)))
    return acts,report,order


if __name__=="__main__":
    a = read(*sys.argv[1:3])
    _,report,_ = fit(a,json.loads(Path(sys.argv[3]).read_bytes()))
    print(json.dumps(report,indent=2,sort_keys=True))
