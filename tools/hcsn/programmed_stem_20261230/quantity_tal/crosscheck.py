"""After authorization to score. Independent post hoc aggregation from sealed arrays."""
from pathlib import Path
from fractions import Fraction as F
import json,sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from fixed import (paths,read_fixed,SOURCE,verified,ARMS,MAIN,SIZE,need,sha,display,pack,lock)
from quantity_external.rules import scalar

def review(w,panel,seal,digest):
    p,a=paths(w)
    info=json.loads(verified(p/"panel.json",panel))
    run=json.loads(verified(a/"first/SEALED.json",seal))
    stats=json.loads(verified(D/"RESULTS.json",digest))
    need(info["plan"]==run["plan"]==stats["plan"]==lock(w))
    need(stats["panel"]==panel and stats["submission"]==seal)
    links=json.loads(verified(p/"mapping.json",info["mapping"]))
    texts=json.loads(verified(a/"heldout.json",info["questions"]))
    arrays={}
    for arm in ARMS:
        body=verified(a/"first"/(arm+".json"),run["runs"][arm]["digest"])
        value=json.loads(body)
        need(pack(value)==body and len(value)==len(links))
        arrays[arm]=value
    records=read_fixed(p,SOURCE["files"][1]).decode("utf-8-sig").splitlines()
    records=[r for r in records if r.strip()]
    need(len(records)==SIZE)
    seen=set()
    gold=[]
    for q,r in zip(texts,links,strict=True):
        j=r["at"]
        need(j not in seen and 0<=j<SIZE)
        seen.add(j)
        raw=json.loads(records[j])
        need(q==raw["problem"])
        z=None
        if r["numeric"]:
            responses=[]
            for group in raw["answer_option_list"]:
                for opt in group if type(group) is list else [group]:
                    num,unit=scalar(opt["content"])
                    responses.append((opt["aoVal"].strip(),F(num),unit))
            need(len(set(x[1] for x in responses))==len(responses))
            need(len(set(x[2] for x in responses))==1)
            matches=[y for tag,y,_ in responses if type(raw["answer_value"]) is str and
                     tag==raw["answer_value"].strip()]
            need(len(matches)<=1)
            if matches:z=matches[0]
        gold.append(z)
    union=0
    lookup={}
    for group,locs in [("all",range(len(gold))),("numeric",[i for i,l in enumerate(links) if l["numeric"]])]:
        rows=stats["groups"][group]
        for name,stream in arrays.items():
            attempts=[i for i in locs if stream[i] is not None]
            net=sum(1 if F(stream[i])==gold[i] else -4 for i in attempts)
            hits=(net+4*len(attempts))//5
            need(rows["arms"][name]==[len(attempts),hits,len(attempts)-hits,net])
        union=sum(gold[i] is not None and any(seq[i] is not None and F(seq[i])==gold[i] for seq in arrays.values()) for i in locs)
        lookup[group]=dict(oracle_issued=sum(any(v[i] is not None for v in arrays.values()) for i in locs),
                           oracle_correct=union,oracle_net_if_reject_every_miss=union)
    return dict(results=digest,verified_streams=len(arrays),positions=SIZE,origin_replayed=len(seen),
                kept_references=sum(x is not None for x in gold),post_hoc_only=lookup)

if __name__=="__main__":
    _,w,panel,seal,digest=sys.argv
    sys.stdout.buffer.write(display(review(Path(w).resolve(),panel,seal,digest)))
