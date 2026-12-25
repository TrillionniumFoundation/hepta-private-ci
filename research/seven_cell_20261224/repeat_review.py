"""Check the fixed gates and counterfactual coverage separately from actual proposals."""
from fractions import Fraction
import json

from repeat_score import HERE,check,digest,read,key_inputs,DOMAINS


def review():
    lock=read(HERE/"repeat_lock.json")
    scores=read(HERE/"repeat_scores.json")
    original=read(HERE/"intent_mismatch.json")
    check(scores["lock"]==digest((HERE/"repeat_lock.json").read_bytes()),"fit sha")
    check(lock["inputs"]==key_inputs(lock["inputs"]),"code sha")
    results={}
    for d,name in enumerate(DOMAINS):
        training=lock["domains"][name]
        configs=training["configs"]
        top=max(configs,key=lambda a:(Fraction(a["mean"]),a["hits"]))
        check(len(configs)==32 and training["selected"].items()<=top.items(),"trained config")
        r=scores["domains"][name]
        a=r["proposals"]
        multi=r["known_method"]["all"]
        check(r["steps"]==(1476,3727)[d] and multi["totals"]["rows"]==(59,165)[d],"scope")
        for col in ("multiple","rows","available","unavailable","mixed","same"):
            check(multi["totals"][col]==sum(r["known_method"][k]["totals"][col] for k in ("same","mixed")),
                  "diagnostic partition")
        for item in [a,*r["known_method"].values()]:
            t=item["totals"]
            cap=item["ceiling"]["best"]
            check(cap<=t["available"]<=t["same"]<=t["rows"] and
                  t["available"]+t["unavailable"]==t["rows"]==t["mixed"]+t["same"],"coverage")
            for model,line in item["models"].items():
                check(0<=line["exact"]<=cap and line["absolute"]>=line["over"]+line["under"] and
                     0<=Fraction(line["macro"])<=1 and line["tasks"]<=t["tasks"],"scores")
                if item is a:
                    check(line["exact"]==original[name]["exact"]+line["gained"]-line["broken"]
                          and line["exact"]+line["over"]+line["under"]==t["rows"],"proposal delta")
                elif item is multi:
                    check(line["exact"]==sum(r["known_method"][k]["models"][model]["exact"]
                                              for k in ("same","mixed")),"mixed denominator")
        check(a["totals"]["rows"]==a["totals"]["available"]==original[name]["declared"]
              and a["totals"]["tasks"]==original[name]["distinct_tasks"],"proposal identity")
        models=a["models"]
        gates={}
        for k in ("learned","direct"):
            m=models[k]
            gates[k]=dict(kept=m["broken"]==0,
                     **{f"beats_{j}":m["exact"]>models[j]["exact"] for j in ("original","two","mode")})
        results[name]=gates
    def passed(k):
        return all(all(item[k].values()) for item in results.values())
    return dict(primary=passed("learned"),control=passed("direct"),domains=results,
                autonomously_proposed=sum(r["proposals"]["totals"]["rows"] for r in scores["domains"].values()),
                total=sum(r["known_method"]["all"]["totals"]["rows"] for r in scores["domains"].values()))


if __name__=="__main__":
    print(json.dumps(review(),indent=2,sort_keys=True))
