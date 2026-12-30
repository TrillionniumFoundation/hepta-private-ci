"""Check the independent JS reference against frozen old counts and optional fresh Calc receipts."""
from pathlib import Path
import json,sys
from audit import audit


def ensure(v):
    if not v:raise ValueError("mismatched ledger")


def run():
    root=Path(__file__).resolve().parent
    previous=json.loads((root.parent/"action_bridge"/"RESULTS.json").read_bytes())
    samples=json.loads((root.parent/"action_bridge"/"JOBS.json").read_bytes())
    ref=json.loads((root/"REFERENCE.json").read_bytes())
    ensure(ref["kind"]=="js_reference")
    checked=0
    for scene,arms in ref["groups"].items():
        for key,v in arms["previous"].items():
            ensure(v==previous["groups"][scene]["hia"][key])
            checked+=1
    ensure(checked==84==ref["prior_fields_checked"])
    for name,row in ref["total"].items():
        ensure(row["tasks"]==48 and row["tasks"]==row["completed"]+row["false_claim"]+row["stopped"])
        ensure(row["value"]==row["completed"]-4*row["false_claim"])
        ensure(row["net_visible"]==row["value"]-4*row["wrong_exposure"])
        for k,v in row.items():ensure(v==sum(g[name][k] for g in ref["groups"].values()))
    old=[["Product","Site","On hand","In transit","Per box","Unit fee per box","Draft A","Draft B","Projected","Spend","Redirect","Revision"],
         ["Bolt","North",9,3,6,8,0,0,12,0,0,1],["Clip","North",6,2,4,5,0,0,8,0,0,1],
         ["Clip","South",11,1,4,7,0,0,12,0,0,1],["Bolt","South",7,2,5,9,0,0,9,0,0,1]]
    for col in (6,7):
        book=[row.copy() for row in old]
        for j in (1,2):
            book[j][col]=4
            book[j][8]+=4*old[j][4]
            book[j][9]=4*old[j][5]
        text=samples[0][0]
        ensure(audit(text,old,book,"unbound")=="ok")
        ensure(audit(text,old,book,"registered")==("ok" if col==7 else "role"))
        ensure(audit(text,old,book,"missing")=="missing_contract")
        book[4][-1]+=1
        ensure(audit(text,old,book,"unbound")=="revision_or_input")
    if len(sys.argv)==2:
        live=json.loads(Path(sys.argv[1]).read_bytes())
        ensure(live["kind"]=="calc" and live["native_calls"]>0)
        for key in ("total","groups","reasons"):ensure(live[key]==ref[key])
        print("actual Calc receipts match")
    print("reference and boundary checks passed")


if __name__=="__main__":run()
