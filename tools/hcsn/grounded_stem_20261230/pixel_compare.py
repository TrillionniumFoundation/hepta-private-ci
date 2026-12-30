"""One pass over sealed records. No predictions, identifiers or content are exported."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json
import math
from pathlib import Path

from pixel_data import DEV, HELD, records, observation, references
from pixel_eval import word_overlap
from pixel_policy import split

HERE=Path(__file__).resolve().parent
MODELS=("policy","reset","set")
ALL=(*MODELS,"words","first")


def sealed(folder,model):
    report=json.loads((folder/"summary.json").read_text())
    raw=(folder/"predictions.jsonl").read_bytes()
    if report["panel"]!="test" or report["shards"]!=list(HELD):
        raise ValueError("panel")
    if report["decisions_sha256"]!=sha256(raw).hexdigest():
        raise ValueError("unsealed")
    if report["model_sha256"]!=sha256((HERE/("pixel_"+model+".py")).read_bytes()).hexdigest():
        raise ValueError("wrong weights")
    return iter(raw.splitlines()),report


def pair(rows,a,b):
    win=sum(int(a in r["perfect"] and b not in r["perfect"]) for r in rows)
    lost=sum(int(b in r["perfect"] and a not in r["perfect"]) for r in rows)
    n=win+lost
    p=2*sum(math.comb(n,k) for k in range(min(win,lost)+1))/(2**n)
    return dict(left=a,right=b,left_only=win,right_only=lost,
                both=sum(int(a in r["perfect"] and b in r["perfect"]) for r in rows),
                exact_two_sided_unadjusted=min(1,p))


def metrics(rows):
    out=dict(tasks=len(rows),steps=sum(r["steps"] for r in rows),models={})
    for m in ALL:
        out["models"][m]=dict(perfect=sum(m in r["perfect"] for r in rows),
                              exact=sum(r["hits"][m] for r in rows))
    out["paired_perfect"]=[pair(rows,"policy",m) for m in ALL[1:]]
    return out


def run(data,out):
    dev={observation(raw)["instruction"] for raw in records(data, DEV)}
    logs={m:sealed(out/m,m) for m in MODELS}
    differences=Counter()
    verbs=Counter()
    first_errors=Counter()
    rows=[]
    for s in HELD:
        for k,raw in enumerate(records(data,s)):
            obs=observation(raw)
            text=obs["instruction"]
            screens=obs["screens"]
            hits=Counter()
            bad=False
            for t,(nodes,ref) in enumerate(zip(screens,references(raw),strict=True)):
                verbs[ref[0]]+=1
                decision={}
                for m,(stream,_) in logs.items():
                    i,j,u,status,p=json.loads(next(stream))
                    if (s,k,t)!=(i,j,u) or status not in ("proposal","abstain"):
                        raise ValueError("inconsistent decisions")
                    decision[m]=tuple(p or ())
                for a,b in combinations(MODELS,2):
                    differences[a+" vs "+b]+=int(decision[a]!=decision[b])
                decision["first"]=(2,next((x["index"] for x in nodes if x["clickable"]),None))
                decision["words"]=(2,word_overlap(text,nodes))
                for m,answer in decision.items():
                    hits[m]+=int(answer==ref)
                if decision["policy"]!=ref and not bad:
                    first_errors["wrong" if decision["policy"] else "abstain"]+=1
                    bad=True
            perfect=[m for m in ALL if hits[m]==len(screens)]
            rows.append(dict(hits=hits,perfect=perfect,steps=len(screens),seen=text in dev,
                             count_equal=len(split(text))==len(screens),text=text))
    for m,(stream,r) in logs.items():
        if next(stream,None) is not None or sum(x["hits"][m] for x in rows)!=r["overall"]["exact"]:
            raise ValueError("log tail or score")
    return dict(all=metrics(rows),seen=metrics([r for r in rows if r["seen"]]),
                unseen=metrics([r for r in rows if not r["seen"]]),
                matched_count=metrics([r for r in rows if r["count_equal"]]),
                mismatched_count=metrics([r for r in rows if not r["count_equal"]]),
                distinct_instructions=len(set(r["text"] for r in rows)),
                log_differences=differences,first_error=first_errors,verbs=verbs,
                label_inputs_at_inference=False,real_device_actions=0,
                summaries={m:r for m,(_,r) in logs.items()})


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("data",type=Path)
    parser.add_argument("log_directory",type=Path)
    a=parser.parse_args()
    print(json.dumps(run(a.data,a.log_directory),ensure_ascii=False,indent=2,sort_keys=True))
