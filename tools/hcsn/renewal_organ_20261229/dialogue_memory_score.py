"""Paired, per-dialogue comparison on sealed temporal outputs."""
from pathlib import Path
from collections import Counter,defaultdict
from hashlib import sha256
import argparse
import json
from scipy.stats import binomtest
import dialogue_dev_score as api
from dialogue_memory import ARMS

check=api.require


def compare(obs):
    totals={name:Counter() for name in ARMS}
    per_dialog={name:defaultdict(int) for name in ARMS}
    for uid,target,scores in obs:
        choice=scores[-1]==target
        for name,pred in zip(ARMS,scores,strict=True):
            r=totals[name]
            right=pred==target
            r['correct']+=int(right)
            r['changed']+=int(pred!=scores[-1])
            r['gains']+=int(choice and not right)
            r['losses']+=int(not choice and right)
            per_dialog[name][uid]+=int(choice)-int(right)
    for name,cases in per_dialog.items():
        pos=sum(x>0 for x in cases.values())
        neg=sum(x<0 for x in cases.values())
        p=binomtest(pos,pos+neg,.5,alternative="greater").pvalue if pos+neg else 1.
        totals[name].update(dialogue_wins=pos,dialogue_defeats=neg,dialogue_ties=len(cases)-pos-neg)
        totals[name]["p_greater"]=float(p)
    return dict(n=len(obs),arms={k:dict(v) for k,v in totals.items()})


def score(data,test,base,mem):
    control=(base/"predictions.json").read_bytes()
    ref=json.loads((base/"seal.json").read_text())
    keys=["%03d"%j for j in range(1,21)]
    raw=api.predictions(control,ref,keys)
    receipt=json.loads((mem/"seal.json").read_text())
    encoded=(mem/"predictions.json").read_bytes()
    check(receipt["digest"]==sha256(encoded).hexdigest() and
          receipt["base"]==ref["sha256"] and list(ARMS)==receipt["arms"] and
          receipt["source"]==api.digest(Path(__file__).with_name("dialogue_memory.py").read_bytes()),
          "temporal seal")
    packets=api.parse_json(encoded)
    listing=api.metadata()[1]
    contract=api.contract()
    check(sorted(packets)==keys,"temporal keys")
    known=set()
    for entry in api.plan(listing,'test'):
        b=(test/entry[0]).read_bytes()
        known.update(api.text_key(t["utterance"]) for _,_,t in api._verified(b,entry,listing,'test'))
    bucket=defaultdict(lambda:defaultdict(list))
    count=0
    for entry in api.plan(listing):
        k=entry[0][-8:-5]
        blob=(data/entry[0]).read_bytes()
        uid,flat=raw[k]
        extra=bytes.fromhex(packets[k]["rows"])
        rows=list(api._verified(blob,entry,listing,'dev'))
        check(sha256("".join(a[0] for a in rows).encode()).hexdigest()==packets[k]["uids"]==uid and
              len(flat)==10*len(rows) and len(extra)==14*len(rows),"alignment")
        previous=None
        for j,(u,first,turn) in enumerate(rows):
            if first:
                dialog=u
                previous=None
            count+=1
            row=extra[14*j:14*j+14]
            check(row[:2]==bytes([flat[10*j+2],flat[10*j+9]]) and max(row[::2])<7 and max(row[1::2])<64,
                  "current arm")
            ref=api.reference(turn,contract)
            now=ref.get("service_intent")
            explicit=any(a['act']=="INFORM_INTENT" for frame in turn['frames'] for a in frame['actions'])
            fresh=api.text_key(turn['utterance']) not in known
            for head,width in enumerate(("seven","sixty_four")):
                if ref.get(width,("",))[0]!="mapped":
                    continue
                target=ref[width][1]
                obs=(dialog,target,row[head::2])
                if first:
                    check(len(set(obs[-1]))==1,"state crossed dialogue")
                    bucket[width]["first"].append(obs)
                    continue
                bucket[width]["later"].append(obs)
                if fresh:
                    bucket[width]["fresh"].append(obs)
                    bucket[width]["explicit" if explicit else "implicit"].append(obs)
                    group="previous_unknown" if previous is None else "same" if previous==now else "changed"
                    bucket[width][group].append(obs)
            previous=now
    check(count*16==receipt["calls"],"HIA calls")
    summaries={}
    accepted={}
    for width,panels in bucket.items():
        report={k:compare(v) for k,v in panels.items()}
        summaries[width]=report
        good={}
        for name in ARMS[:-1]:
            item=report["fresh"]["arms"][name]
            good[name]=item["gains"]>item["losses"] and item["p_greater"]<=.05/12
        for name in ["explicit","changed"]:
            good[name]=bool(report.get(name,{}).get("n")) and all(
                r["gains"]>=r["losses"] for r in report[name]["arms"].values())
        accepted[width]=good
    return dict(record_count=count,panels=summaries,gate=accepted,comparison_only=True,
                gate_passed=len(accepted)==2 and all(all(a.values()) for a in accepted.values()),
                production_admission=False,seal=receipt)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    for name in ("dev","test","base","memory"):
        ap.add_argument(name,type=Path)
    a=ap.parse_args()
    print(json.dumps(score(a.dev,a.test,a.base,a.memory),sort_keys=True,indent=2,allow_nan=False))
