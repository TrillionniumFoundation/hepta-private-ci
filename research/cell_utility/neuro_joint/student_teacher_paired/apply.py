"""Price all predeclared renewal moments with independent I and S intervals."""
from fractions import Fraction as Q
from hashlib import sha256
import json

from . import audit
from ..student_teacher_invariance import transfer as old

check,G,prior,HERE=audit.check,audit.G,old.prior,audit.HERE


def bands(evidence,deterministic):
    low=dict(deterministic)
    joint=dict(deterministic)
    upper={}
    flags={}
    for name in (prior.I,prior.S):
        rec=evidence["records"][name]
        low[name],upper[name]=Q(rec["low"],G),Q(rec["high"],G)
        check(low[name]<=upper[name])
        flags[name]=deterministic[name]>upper[name]
        joint[name]=max(low[name],deterministic[name])
    return low,joint,upper,flags


def ceiling(first,last,row,upper):
    # H/O evidence is lower-only. Report no upper bound if it is used.
    good,bad=(("before","after") if last in upper else ("after","before"))
    check((first in upper)!=(last in upper))
    if row[good][1]:
        return None
    slope=upper[last if last in upper else first]
    occupation=Q(row[bad][int(slope>=0)],G)
    return prior.ceil(slope*occupation/64)


def tabulate(jobs,reference,evidence):
    check(tuple(jobs["columns"])==prior.COLUMNS and jobs["grid"]==reference["grid"]==evidence["grid"]==G)
    deterministic={k:Q(x) for k,x in reference["evidence"][-1].items()}
    proof,combined,upper,flags=bands(evidence,deterministic)
    output={}
    for name,source in jobs["methods"].items():
        check(all(x["steps"]==0 for x in source["copied"].values()))
        anchor=reference["tables"][name]
        check(source["key"]==anchor["method"] and source["cap"]==anchor["cap"])
        rows={}
        for direction,book in source["records"].items():
            first,last=direction.split("_to_")
            raw=book["rows"]
            check([line[0] for line in raw]==list(range(65)))
            verified=anchor["results"][direction]
            levels=[old.score(first,last,prior.COLUMNS,raw,values) for values in (deterministic,proof,combined)]
            previous,sampled,revised=([x[0] for x in series] for series in levels)
            check(previous==verified["lower"] and old.regions(previous)==verified["regions"][-1])
            check(all(max(a,b)==c for a,b,c in zip(previous,sampled,revised,strict=True)))
            top=[ceiling(first,last,dict(zip(prior.COLUMNS,line,strict=True)),upper) for line in raw]
            check(all(y is None or x<=y for x,y in zip(sampled,top,strict=True)))
            if not any(flags.values()):
                check(all(y is None or x<=y for x,y in zip(revised,top,strict=True)))
            rows[direction]=dict(original=verified["regions"][0],invariance=verified["regions"][-1],
                                 sampled=old.regions(sampled),positive=old.regions(revised),
                                 negative=old.regions([0 if x is None else -x for x in top]),
                                 low=sampled,combined=revised,upper=top,
                                 wire=[x[1] for x in levels[2]],cpu=[x[2] for x in levels[2]])
        check(len(rows)==8)
        output[name]=rows
    check(len(output)==3)
    return dict(grid=G,conflict=flags,confidence=evidence["including_good"],
                lower={k:str(x) for k,x in combined.items()},tables=output)


def run():
    raw=(HERE/"audit.json").read_bytes()
    fixed=json.loads(raw)
    check(fixed==audit.run())
    reference=prior.b.read("invariance","transfer")
    jobs=prior.b.read("renewal","results")
    check(jobs["files"]==prior.identity() and reference["files"]==old.identity())
    check(jobs["proof"]["lower"]==reference["evidence"][0])
    return dict(audit=sha256(raw).hexdigest(),**tabulate(jobs,reference,fixed))


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,separators=(",",":")))
