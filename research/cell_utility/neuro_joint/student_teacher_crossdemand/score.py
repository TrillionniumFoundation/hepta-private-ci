"""After action lock, pair both designs and the entire 24-label schedule with the old evaluator."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

from .replay import (INTENTS, MODES, RANK, PARTS, TEACHERS, HERE, LEGACY, hash_file, require,
                     LEVELS, MASKS, ARMS, clock)
from ..student_teacher_crossstream.score import (
    paired, metrics, judge, rounded, TAGS, COLUMNS, TESTS, PRIMARY)

LEARNERS=tuple(f"{level}/{m}" for level in LEVELS for m in MASKS)
FIELDS=(*COLUMNS,"raw","wire_fee","index_fee")
GATES=(*TESTS[:-1],"full24","same_count","passed")
RESOURCES=("labels","wire","scan","index","peak","calls","empty")


def transfer(rows,arm):
    volume=sum(r["requests"]+r[arm] for r in rows)
    return (sum(r["labels"] for r in rows),volume,sum(r["scan"] for r in rows),
            sum(r["bytes"] for r in rows),max(r["peak_bytes"] for r in rows),
            sum(r.get("calls",0) for r in rows),sum(r.get("empty",0) for r in rows))


def ceiling(row,resources):
    raw=4*(row[4]+row[5])-row[6]
    return (*row,raw,*[F(raw,c) if raw>0 and c else None for c in (resources[1],resources[3])])


def decision(rows,teacher,total,matched):
    old=judge(rows,teacher)
    value=rows[PRIMARY][0]
    return (*old[:-1],value>total,value>matched,old[-1] and value>max(total,matched))


def measure(demand,matched,static,lock):
    variants=dict(demand=demand,matched=matched)
    outputs={arm:{} for arm in ARMS}
    for mode in MODES:
        for order in RANK:
            for scope in PARTS:
                summary=f"{mode}/{order}/{scope}"
                tally=Counter()
                sections={k:dict(cells={},load={}) for k in ARMS}
                for intent in (*INTENTS,"all"):
                    domains=[d for d in INTENTS if intent in (d,"all")]
                    for arm,section in sections.items():
                        section["load"][intent]=[transfer(
                            [lock["results"][f"{mode}/{order}/{d}"]["students"][f"{scope}/{tag}"]
                             for d in domains],arm) for tag in LEARNERS]
                    for t,teacher in enumerate(TEACHERS):
                        name=f"{teacher}/{intent}"
                        def select(bank):
                            return [x for d in domains for x in bank[mode,order,scope,d,teacher]]
                        passive=select(static)
                        full24=metrics(passive,PRIMARY,24*sum(x[0] for x in passive))[0]
                        for arm,section in sections.items():
                            panel=select(variants[arm])
                            require(all(a[:2]==b[:2] and (a[2]==b[2]).all()
                                        for a,b in zip(panel,passive,strict=True)))
                            fees=section["load"][intent]
                            scores=[ceiling(metrics(panel,j,fees[j//2][0]),fees[j//2])
                                    for j in range(len(TAGS))]
                            section["cells"][name]=dict(metrics=scores,tasks=len(panel),
                                steps=sum(r[1] for r in panel),active=sum(r[0] for r in panel),
                                eligible=sum(r[1] for r in panel if r[0]),full24=full24)
                        focus=sections["demand"]["cells"][name]
                        matched_gain=sections["matched"]["cells"][name]["metrics"][PRIMARY][0]
                        test=decision(focus["metrics"],t,full24,matched_gain)
                        focus["tests"]=test
                        if intent!="all":
                            tally.update({k:int(v) for k,v in zip(GATES,test,strict=True)})
                sections["demand"]["passed"]=tally
                for arm,section in sections.items():
                    outputs[arm][summary]=section
    return outputs


def run(repo,demand,matched,passive):
    check=json.loads((HERE/"actions.json").read_bytes())
    for file,stamp in check["files"].items():
        require(hash_file(HERE/file)==stamp)
    require(hash_file(LEGACY/"actions.json")==check["prior"])
    old=json.loads((LEGACY/"actions.json").read_bytes())
    require(old["reader"]==check["reader"])
    for path,tag in zip((demand,matched),ARMS,strict=True):
        require(path.stat().st_size==check["bytes_each"])
        require(hash_file(path)==check["tapes"][tag])
    active=[paired(repo,path,dict(old,tape=check["tapes"][tag])) for path,tag in
            zip((demand,matched),ARMS,strict=True)]
    outputs=measure(*active,paired(repo,passive,old),check)
    result={}
    for arm in ARMS:
        data=outputs[arm]
        proof=sha256(json.dumps(data,sort_keys=True,separators=(",",":"),default=str).encode())
        result[arm]=dict(files={f:hash_file(HERE/f) for f in ("actions.json","score.py","test_score.py")},
                        fields=FIELDS,gates=GATES,models=TAGS,primary=PRIMARY,resources=RESOURCES,
                        budget_order=LEARNERS,raw_fraction_digest=proof.hexdigest(),groups=rounded(data))
    return result


if __name__=="__main__":
    require(len(sys.argv)==7)
    start=clock()
    report=run(*map(Path,sys.argv[3:]))
    for name,row in report.items():
        with Path(sys.argv[2]+"."+name).open("x") as stream:
            print(json.dumps(row,sort_keys=True,separators=(",",":")),file=stream)
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(dict(total=[x-y for x,y in zip(clock(),start)])),file=out)
