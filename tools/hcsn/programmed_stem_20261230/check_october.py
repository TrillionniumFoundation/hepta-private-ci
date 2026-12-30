"""Second frozen calendar, unchanged models and score function. Offline only."""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path

from check_transfer import HERE, ROSTER, base, guard, mode4, report, require


def read_data(path):
    roster = json.loads(base.pinned(HERE/"TRANSFER_ROSTER.json",ROSTER))["repositories"]
    start, split, stop = [int(datetime.fromisoformat(s+"T00:00:00+00:00").timestamp())
                          for s in ("2026-10-02","2026-10-16","2026-11-01")]
    rows = json.loads(path.read_bytes())
    require(len(rows)==len(roster)==43,"roster count")
    used = set()
    for j,(r,meta) in enumerate(zip(rows,roster),1):
        require(r["id"]==meta["id"] and r["order"]==j and
                r["status"] in ("ok","ineligible","unknown_history","unknown_target"),"source pin")
        for key,lo,hi,cap in (("history",start,split,80),("targets",split,stop,24)):
            converted = []
            for rid,t,u,y in r[key]:
                require(all(type(x) is int for x in (rid,t,u,y)) and rid>0 and rid not in used
                        and lo<=t<=u<hi and y in (0,1),"unqualified event")
                used.add(rid)
                converted.append(dict(created_at=t,updated_at=u,id=rid,
                                      conclusion="success" if y else "failure"))
            require(len(converted)<=cap and
                    converted==sorted(converted,key=lambda x:(x["created_at"],x["id"])),"event order")
            r[key]=converted
        require(not r["targets"] or (len(r["history"])>=8 and r["status"]=="ok"),"eligibility")
    return rows


def execute(grid, data):
    for name in ("OCTOBER_LOCK.json","TRANSFER_LOCK.json"):
        for k,v in json.loads((HERE/name).read_bytes()).items():
            base.pinned(HERE/k,v)
    cells = read_data(data)
    kernel, hia = base.programmed()
    kernel.update(base.controls(grid))
    old, net = mode4.load_weights()
    kernel.update(reset_hidden=old.tree(8)@old.success,edited=net.tree(8)@net.success)
    groups, audit, error, late = [],hashlib.sha256(),0.,0
    for r in cells:
        if not r["targets"]:
            continue
        predictions,_,_,overlap = base.replay(r,kernel,audit)
        independent,_,_ = guard.alternate(r,kernel,False)
        projected,_,_ = guard.alternate(r,kernel,True)
        late += overlap
        prior = list(r["history"])
        for (pred,_),alt,new,tgt in zip(predictions,independent,projected,r["targets"],strict=True):
            error=max(error,abs(pred["online"]-alt))
            pred["guarded"] = new
            visible = base.visible(prior,tgt["created_at"])
            bits = [base.label(e) for e in visible]
            require(abs(pred["edited"] - net.forward(bits[-8:]))<1e-12,"prefix")
            pred["continuous"] = net.forward(bits)
            prior.append(tgt)
        groups.append(predictions)
    require(error<1e-12,"event scheduling")
    status={k:sum(r["status"]==k for r in cells) for k in
            ("ok","unknown_history","unknown_target","ineligible")}
    return dict(scope="Independent October cross-source historical replay",
                model_lock=base.digest((HERE/"OCTOBER_LOCK.json").read_bytes()),
                data=base.digest(data.read_bytes()),collected=status,off_first_lane=late,
                second_queue_max_abs=error,HIA=hia,online_digest=audit.hexdigest(),**report(groups))


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("grid",type=Path)
    parser.add_argument("panel",type=Path,nargs="?",default=HERE/"OCTOBER_PANEL.json")
    args=parser.parse_args()
    print(json.dumps(execute(args.grid,args.panel),sort_keys=True,indent=2,allow_nan=False))
