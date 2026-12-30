"""Frozen all-user comparison using specialist proposals and a typed projection.
No external actions. References are loaded only after validating a separate seal.
"""
import argparse
from collections import Counter
from datetime import timedelta
from hashlib import sha256
import json
from pathlib import Path
import argument_field as field
import argument_replay as prior
import argument_score as scoring
import hia_q38 as h

ROOT=Path(__file__).resolve().parent
check=prior.check
def code(v):
    return json.dumps(v,sort_keys=True,separators=(",",":")).encode()

def grid(split,rows):
    engine=h.CarryNative()
    def adapt(version,normal,offset=0):
        return [field.apply(x,engine,version,normal,field.ANCHOR+timedelta(days=offset)) for x in rows]
    v=int(split=="dev")
    base=adapt(0,False)
    check(rows==base,"identity projection")
    return dict(raw=base,schema=adapt(v,False),values=adapt(0,True),joint=adapt(v,True),
                earlier=adapt(v,True,-1),later=adapt(v,True,1)),engine.calls

def evaluate(split,folder,arms,uids):
    fixed={k:tuple(map(scoring.freeze,v)) for k,v in arms.items()}
    refs=tuple(scoring._references(split,folder,scoring.load_plan(split)))
    reports={}
    for k,v in fixed.items():
        stats=scoring._evaluate(split,v,refs)
        check(stats["uids_sha256"]==uids,"scoring mismatch")
        full=stats["all"]
        pairs=Counter()
        for x,y,(_,phase,reason,gold) in zip(fixed['raw'],v,refs,strict=True):
            if x!=y:
                pairs["changed"]+=1
                if gold is None:
                    pairs["outside_changed"]+=1
                elif x==gold:
                    pairs["lost"]+=1
                elif y==gold:
                    pairs["fixed"]+=1
        check(pairs["fixed"]-pairs["lost"]==full["strict"]["exact"]-reports.get(
              'raw',{'strict':full['strict']})['strict']['exact'],"delta")
        reports[k]=dict(strict=full["strict"],emitted=full["emitted"],
            comparison_to_raw={i:pairs[i] for i in ("changed","outside_changed","lost","fixed")},
            by_api={j:t["strict"]["exact"] for j,t in full["by_api"].items()},
            phases={p:stats[p]["strict"]["exact"] for p in ("first","later")},
            predictions=stats["predictions_sha256"])
    return reports

def overview(arms):
    return {n:dict(sha256=sha256(code(rows)).hexdigest(),emitted=sum(x is not None for x in rows))
            for n,rows in arms.items()}

def main(args):
    origins={"test":(args.test,args.test_seal),"dev":(args.dev,args.dev_seal)}
    frozen=json.loads((ROOT/"results/argument_seal.json").read_text())
    start=json.loads((ROOT/"results/argument_score.json").read_text())
    report={"pins":{f:sha256((ROOT/f).read_bytes()).hexdigest() for f in [
        "argument_experiment.py","argument_field.py","argument_field_test.py",
        "results/argument_score.json","results/argument_seal.json"]}}
    for k,pin in frozen["pins"].items():
        check(sha256((ROOT/k).read_bytes()).hexdigest()==pin,"predictor pin")
    pre={}
    for split,(folder,words) in origins.items():
        orig,proposals=prior.predict(split,folder,words)
        check(frozen[split]==orig,"baseline seal")
        pre[split],calls=grid(split,proposals)
        report[split]=dict(uids=orig["uids"],arms=overview(pre[split]),hia_calls=calls)
    if args.score is None:
        return report
    check(report==json.loads(args.score.read_bytes()),"arms seal")
    result={"sealed":sha256(args.score.read_bytes()).hexdigest(),"actions":0,"production_admission":False}
    for split,(folder,_) in origins.items():
        q=evaluate(split,folder,pre[split],report[split]["uids"])
        check(start[split]["all"]["strict"]==q["raw"]["strict"],"baseline metrics")
        result[split]=q
    return result

def parser():
    p=argparse.ArgumentParser()
    for name in ("test","dev","test_seal","dev_seal"):
        p.add_argument(name,type=Path)
    p.add_argument("--score",type=Path)
    return p
if __name__=="__main__":
    print(json.dumps(main(parser().parse_args()),sort_keys=True,indent=2))
