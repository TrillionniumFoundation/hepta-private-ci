"""Subset and signed-score checks without storing original questions or coordinates."""
from collections import Counter
from types import SimpleNamespace
import json,sys
from data import HERE,Input,Object,check,digest,observe
from evaluate import locked
from head import evaluate,ARMS
from native import compile_native

def verify_panel(d,name,counts,identity,lock):
    check(d["frozen"]==lock and d["native"]["table"]==identity["table"],"weights or word results")
    check((d["calls"],d["candidates"],d["titles"])==counts,"coverage")
    for group,r in d["groups"].items():
        den=r["denominator"]
        check(den["n"]>=den["positive"]>=den["reachable"],"denominators")
        check(set(r["arms"])==set(ARMS),"missing arm")
        for a,s in r["arms"].items():
            wrong=s["wrong_box"]+s["nonclick"]
            check(0<=s["near"]<=s["hit"]<=den["reachable"],"hit range")
            check(s["hit"]+s["wrong_box"]<=den["positive"] and s["nonclick"]<=den["n"]-den["positive"],"wrong range")
            check(s["hit"]+wrong==s["proposed"] and s["hit"]-4*wrong==s["net"],"score")
            check(s["net"]-5*(s["hit"]-s["near"])==s["net_near"] and s["net"]-6*wrong==s["net10"],"sensitivity")
            if group in d["pairs"]:
                hist=d["pairs"][group][a]
                check(sum(hist.values())==den["n"],"pair denominator")
                check(sum(v for k,v in hist.items() if k.endswith("_hit"))==s["hit"],"paired row")
        primary=r["arms"]["hia"]
        check(primary==r["arms"]["same_rule"],"not equivalent")
        for k in ("hit","proposed","net","near"):
            check(sum(v[k] for v in r["by_role"].values())==primary[k],"role subtotal")
    for k in ("hit","proposed","wrong_box","nonclick","net"):
        check(sum(d["groups"][g]["arms"]["hia"][k] for g in name)==d["groups"]["all"]["arms"]["hia"][k],"partitions")


def test(f):
    def controls(labels):
        return tuple(Object((2,i*48,220,i*48+40),True,"button",(z,)) for i,z in enumerate(labels))
    def decide(q,names):
        return evaluate(Input(q,(0,0,220,240),controls(names)),f)[0]
    base=["Clock","Stopwatch","Timer"]
    check(decide("Set a timer",base)["navigation"]==2,"timer")
    check(decide("Set a timer",base[::-1])["navigation"]==0,"permutation")
    check(decide("Set a timer",base+["Timer"])["hia"]==-1,"duplicate")
    check(decide("Do not set a timer",base)["hia"]==-1,"negation")
    check(decide("Set a timer",["Timer"])["hia"]==-1,"missing sibling")
    check(decide("Delete the item",["Cancel","Delete"])["navigation"]==-1,"scope")
    # Replace a synthetic assistant answer, task and historical metadata.
    def sample(v):
        return [dict(role="instruction",content="Set a timer"),dict(role="screen_description",content=""),
                dict(role="assistant",content=v),dict(role="previous_actions",content=v)]
    check(observe(sample("a"))==observe(sample("b")),"answer isolation")
    # A negation not in this vocabulary can slip through; retain the counterexample.
    check(decide("Refrain from starting a timer. The timer is set.",base)["hia"]>=0,"unlisted negation counterexample")


def run(deps):
    lock=locked()
    f,proof=compile_native(deps)
    test(f)
    first=json.loads((HERE/"TEST.json").read_bytes())
    last=json.loads((HERE/"LAST.json").read_bytes())
    verify_panel(first,("development","reserved"),(68742,165752,180217),proof,lock)
    verify_panel(last,("overlap","new_group"),(103071,249159,271131),proof,lock)
    ui=json.loads((HERE/"UI.json").read_bytes())
    check(ui["rows"]==108 and all(digest((HERE/k).read_bytes())==v for k,v in ui["sources"].items()),"replay")
    check(first["groups"]["all"]["arms"]["old_static"]["net"]==-666,"old baseline")
    check(first["groups"]["reserved"]["denominator"]["n"]==3274 and last["groups"]["new_group"]["denominator"]["n"]==6210,"mask")
    for g,c in ui["cases"].items():
        check(c["requested"]==c["reset"]==9 and c["refused"]==18 and c["stopped_by_scope"]==6,"coverage")
        check(c.get("hit",0)==(9 if g in ("stable","moved_reread") else 0),"UI outcome")
    print("verified")

if __name__=="__main__":
    run(sys.argv[1])
