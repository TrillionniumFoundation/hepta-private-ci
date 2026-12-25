"""Reconcile the actual traces and exercise the segmentation invariant on all small words."""
from collections import Counter
from itertools import product
import json

from object_score import HERE,digest,check,read,summary,groups


def cases():
    n=0
    for width in range(2,5):
        target=tuple(range(width))
        for length in range(6):
            for symbols in product((*target,None,-1),repeat=length):
                seq=[symbols[:1],symbols[1:3],symbols[3:]]
                z=summary(target,[s for s in seq if s])
                check(z["ordered"]<=z["bag"]<=z["methods"],"inclusion")
                n+=1
    t=dict(role="tool")
    u=dict(role="user")
    a=dict(role="assistant",tool_calls=[dict(name="get_order_details",arguments={"order_id":"x"})])
    b=dict(role="assistant",tool_calls=[dict(name="get_order_details",arguments={"unknown":"z"})])
    other=dict(role="assistant",tool_calls=[dict(name="get_user_details")])
    check(groups(1,[a,t,u,b],0)==[("x",)] and groups(1,[a,t,other,t,b],0)==[("x",)] and
          groups(1,[a,t,b],0)==[("x",),(None,)],"stop rule")
    return n


def review():
    saved=read(HERE/"history_scores.json")
    data=read(HERE/"object_scores.json")
    check(data["source"]==digest((HERE/"history_scores.json").read_bytes()),"input")
    result={}
    for key in ("combined","live"):
        total=Counter()
        for d,parts in data["domains"].items():
            check(set(parts)=={"gpt","claude","o4"},"teachers")
            for t,value in parts.items():
                trial="transfer" if t=="o4" else "reference"
                ref=saved["domains"][d][trial]["sources"][t]["arms"][key]
                c=Counter(value[key])
                check(ref["hits"]==c["method_match"] and ref["proposed"]==c["available"]+c["unavailable"],
                      "retained method outcomes")
                check(c["single_methods"]<=ref["hits"] and c["mistake_split"]<=ref["errors"],
                      "explainable")
                for k in ("single","span"):
                    check(0<=c[k+"_ordered"]<=c[k+"_bag"]<=c[k+"_methods"]<=c["available"] and
                          c[k+"_missing"]<=c[k+"_not_read"],"multiplicity")
                check(c["span_bag"]==c["single_bag"]-c["exact_then_extended"]+c["span_split"],
                      "adjacency")
                total.update(c)
        result[key]=dict(total)
    return dict(aggregates=result,synthetic=cases())


if __name__=="__main__":
    print(json.dumps(review(),indent=2,sort_keys=True))
