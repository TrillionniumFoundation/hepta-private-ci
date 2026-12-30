"""Check fixed receipts, HIA arithmetic and control conditions. Full replay still needs Parquet."""
from pathlib import Path
import itertools,json
from suite import verify,HERE,ARMS
from neuron import P,Motor,Q
from split import check,digest
from test_events import test


def probe():
    core=Motor()
    words=states=0
    for k in ("entry","wait","route","end"):
        check(len(P[k+"_bits"])==len(P[k]),"axes")
        for v in itertools.product((0,1),repeat=len(P[k])):
            check(core.weighted(k,v,True)==core.weighted(k,v,False),"native gate")
            words+=1
    for x in itertools.product((0,1),repeat=10):
        a=b=(0,0)
        for v in x:
            a=core.update(a,v,True)
            b=core.update(b,v,False)
            check(a==b and all(0<=k<=Q for k in a),"native trace")
            states+=1
    return dict(masks=words,products=core.products,dual_updates=states)


def dual(main,single):
    check(main["mode"]=="all" and single["mode"]=="held","independent run types")
    check(main["split"]==single["split"] and main["lock"]==single["lock"],"binding")
    for k in ("reserved","weather"):
        check(main["seal"][k]==single["seal"][k],"prediction mismatch")
    for part in ("groups","population","paired"):
        for k,v in single[part].items():check(main[part][k]==v,"count mismatch")
    return dict(repeat=digest(json.dumps(single,sort_keys=True,separators=(",",":")).encode()),
                seal=single["seal"]["reserved"],weather=single["seal"]["weather"],counts=True)


def counts(a):
    check(a["teacher_rows"]==a["teacher_hits"]+a["teacher_errors"]+a["teacher_pauses"],"rows")
    check(a["tasks"]==sum(a[k] for k in ("first_error","first_pause","first_gap","completed","unverified_tail")),"tasks")
    check(a["teacher_net"]==a["teacher_hits"]-4*a["teacher_errors"],"frame net")
    check(a["task_net"]==a["completed"]-4*a["first_error"],"whole net")
    check(a["at_least_one"]>=a["at_least_two"]>=a["at_least_three"]>=a["three_nonwait"],"operations")
    check(a["at_least_two"]>=a["two_nonwait"]>=a["three_nonwait"],"interactions")
    check(a["completed"]==a["step_and_marker"]+a["all_with_two"],"completion arms")
    check(a["all_with_two"]>=a["all_with_two_nonwait"] and a["completed"]<=a["all_operations"],"full")
    check(a["teacher_bad_terminal"]>=a["terminal_overclaim"],"declarations")


def inspect():
    b=json.loads((HERE/"RESULTS.json").read_bytes())
    check(b["lock"]==list(verify()),"locks")
    for g,v in b["groups"].items():
        check(v["hia"]==v["integer"],"direct")
        for arm in ARMS:
            counts(v[arm])
            check(v[arm]["tasks"]==b["population"][g]["tasks"],"group")
    for arm in ARMS:
        part=b["groups"]
        for k,v in part["all"][arm].items():
            check(v==part["development"][arm][k]+part["reserved"][arm][k],"full group")
    previous=json.loads((HERE.parent/"action_trajectory"/"RESULTS.json").read_bytes())
    mapping={"rows":"teacher_rows","hit":"teacher_hits","error":"teacher_errors","pause":"teacher_pauses"}
    for prev,now in mapping.items():
        check(b["groups"]["all"]["v1"][now]==previous["groups"]["all"]["en"]["hia"][prev],"legacy score")
    check(json.loads((HERE/"REPLAY.json").read_bytes())["seal"]==b["seal"]["reserved"],"repeat")
    test()
    print(probe())

if __name__=="__main__":
    import sys
    if len(sys.argv)==3:
        print(json.dumps(dual(*(json.loads(Path(p).read_bytes()) for p in sys.argv[1:])),sort_keys=True,indent=2))
    else:inspect()
