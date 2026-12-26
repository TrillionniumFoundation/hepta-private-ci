"""Post-hoc accounting. No oracle outcome is used by the deployed policy."""
from collections import Counter
import json
from pathlib import Path
import sys

from intent_host import SYSTEMS
from sense_prepare import HERE, check, digest
from trace_source import rows


def observe(path, base, d, phase):
    k = SYSTEMS[d]
    if phase=="D":
        file = "follow_"+k+"_orders.json"
        meta = json.loads((HERE/file).read_bytes())["proposal_api"]
        spec = json.loads((HERE/"follow_source.json").read_bytes())["domains"][k]
        channel,judge = path/k/"orders"/"all",path/k/"judge"/"items"
    else:
        part = {"B":"dev","C":"test"}[phase]
        file = "mixed_"+k+"_"+phase.lower()+"_orders.json"
        meta = json.loads((HERE/file).read_bytes())
        spec = json.loads((HERE/("mixed_"+k+"_"+part+".json")).read_bytes())
        channel,judge = base/k/(phase+".bin"),base/k/part/"judge"/"items"
    check(digest(channel)==meta["proposals"] and digest(judge)==spec["judge"],"raw")
    labels = meta["vocabulary"]
    for (_,p,a,_,_),(_,y) in zip(rows(channel),rows(judge),strict=True):
        ranked = [labels[j] for j in sorted(range(len(p)),key=lambda j:(-p[j],j))]
        original = frozenset(a["base"])
        menu = {frozenset(ranked[:l]) for l in range(5)}|{original}
        chosen = {name:frozenset(v) for name,v in a.items()}
        check(chosen["one"]==frozenset(ranked[:1]),"top")
        yield chosen,frozenset(y),menu,set(labels)


def report(*args):
    c = Counter()
    steps = ("vocabulary","multi","booking","prefix","selector")
    exclusions = Counter({k:0 for k in steps})
    for a,y,menu,labels in observe(*args):
        b,s,h = a["base"],a["safe"],a["one"]
        def valid(u):
            return (len(b)<2 or b==u) and "BookRestaurant" not in u-b
        check(s in menu and valid(s),"guard")
        c["n"]+=1
        c["base"]+=b==y
        c["chosen"]+=s==y
        c["top"]+=h==y
        c["top_guarded"]+=(h if valid(h) else b)==y
        c["exact_guarded"]+=a["exact_safe"]==y
        c["sensitive"]+=("BookRestaurant" in h-y)
        c["forced_multi"]+=len(b)>1
        c["preserved_hits"]+=len(b)>1 and b==y
        c["forced_multi_single_truth"]+=len(b)>1 and len(y)==1
        c["top_right_rejected"]+=h==y and not valid(h)
        c["top_wrong_accept"]+=h!=y and valid(h) and s==y
        c["one_truth"]+=len(y)==1
        c["unrestricted_menu"]+=y in menu
        c["legal_any"]+=y<=labels and valid(y)
        c["legal_menu"]+=y in menu and valid(y)
        # A perfect external single-intent certificate lifts only the multi guard.
        c["cert_single"]+=y in menu and (len(y)==1 or len(b)<2 or b==y) and "BookRestaurant" not in y-b
        if s==y:
            continue
        if not y<=labels:
            why = "vocabulary"
        elif len(b)>1:
            check(b!=y,"forced row")
            why = "multi"
        elif "BookRestaurant" in y-b:
            why = "booking"
        elif y not in menu:
            why = "prefix"
        else:
            why = "selector"
        exclusions[why]+=1
    check(c["n"]==c["chosen"]+sum(exclusions.values()),"disjoint")
    check(c["legal_menu"]==c["chosen"]+exclusions["selector"],"reachable")
    check(c["legal_any"]==c["legal_menu"]+exclusions["prefix"],"vocabulary bound")
    need = max(0,c["top"]+1-c["legal_menu"])
    return dict(counts=dict(c),excluded=dict(exclusions),extra_hits_needed_to_beat_top=need,
                sufficient_oracle_certificates=(c["cert_single"]>c["top"]))


if __name__=="__main__":
    data = {k:{p:report(Path(sys.argv[1]),Path(sys.argv[2]),i,p) for p in "BCD"}
            for i,k in enumerate(SYSTEMS)}
    print(json.dumps(dict(domains=data,code=digest(Path(__file__))),indent=2,sort_keys=True))
