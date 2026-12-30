"""Read only the local public-metadata projection. No network access."""
import argparse
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path

import mode4
import trace804 as base
import trace804_guard as guard

HERE = Path(__file__).resolve().parent
ROSTER = "f86ed6a42800ce6c4f07ef7a59ac9f6e1773706a6566216d3d7ec549dbafe9f2"
PROTOCOL = "2bbff9163b0b4bfd20b95f631f75ebf22af5f94e8713837065b5023220eea576"
require = base.require


def read_panel(path):
    base.pinned(HERE/"TRANSFER_PROTOCOL_ZH.md", PROTOCOL)
    roster = json.loads(base.pinned(HERE/"TRANSFER_ROSTER.json", ROSTER))["repositories"]
    a,b,c = [int(datetime.fromisoformat(f"2026-{m:02d}-01T00:00:00+00:00").timestamp())
             for m in (9,10,11)]
    ids, out = set(), []
    data = json.loads(path.read_bytes())
    require(len(data)==len(roster)==43, "roster")
    for j,(r,name) in enumerate(zip(data,roster),1):
        require(r["order"]==j and r["id"]==name["id"] and
                r["status"] in ("ok","ineligible","unknown_history","unknown_target"), "status")
        row = {"order":j, "status":r["status"]}
        for key,lo,hi,size in (("history",a,b,80),("targets",b,c,24)):
            rows = []
            for rid,t,u,y in r[key]:
                require(all(type(x) is int for x in (rid,t,u,y)) and rid>0 and rid not in ids
                        and lo<=t<=u<hi and y in (0,1), "record")
                ids.add(rid)
                rows.append({"created_at":t,"updated_at":u,"id":rid,
                             "conclusion":"success" if y else "failure"})
            require(len(rows)<=size and rows==sorted(rows,key=lambda x:(x["created_at"],x["id"])),
                    "creation order")
            row[key] = rows
        require((not row["targets"]) or (len(row["history"])>=8 and r["status"]=="ok"),
                "training availability")
        out.append(row)
    return out


def report(rows):
    flat = [x for r in rows for x in r]
    cover = {"scored":len(rows), "targets":len(flat),
             "failures":sum(1-y for _,y in flat),
             "failure_sources":sum(any(not y for _,y in r) for r in rows)}
    enough = (len(rows)>=12 and len(flat)>=120 and cover["failures"]>=12
              and cover["failure_sources"]>=4)
    if not rows:
        return {"coverage":cover,"qualified":False}
    by_arm, metrics = {}, {}
    for k in flat[0][0]:
        by_arm[k] = [base.avg((p[k]-y)**2 for p,y in r) for r in rows]
        stats = {"brier_macro":base.avg(by_arm[k]),"nll_micro":base.avg(base.nll(p[k],y) for p,y in flat)}
        for c in (1,5):
            stats[f"cost{c}"] = {
                "FP":sum(y and base.alarm(p[k],c) for p,y in flat),
                "FN":sum(not y and not base.alarm(p[k],c) for p,y in flat),
                "new_FN":sum(not y and base.alarm(p["four"],c) and not base.alarm(p[k],c)
                             for p,y in flat),
                "changed":sum(base.alarm(p["four"],c)!=base.alarm(p[k],c) for p,y in flat)}
        metrics[k] = stats
    d = [p-q for p,q in zip(by_arm["guarded"],by_arm["four"])]
    wins,losses = sum(x<0 for x in d),sum(x>0 for x in d)
    n = wins+losses
    p = sum(math.comb(n,k) for k in range(wins,n+1))/(2**n)
    leave = [base.avg(d[:j]+d[j+1:]) for j in range(len(d))] if len(d)>1 else []
    gates = {"coverage":enough, "improvement":base.avg(d)<-.001,
             "leave_one":bool(leave and max(leave)<0), "paired_sign":p<.05,
             "decisions":all(metrics["guarded"][key]["changed"]==0 for key in ("cost1","cost5"))}
    return dict(coverage=cover,metrics=metrics,guarded_minus_four=base.avg(d),
                wins_ties_losses=[wins,len(d)-n,losses],sign_p=p,
                leave_one_range=[min(leave),max(leave)] if leave else None,
                gates=gates,qualified=all(gates.values()))


def run(root, panel):
    lock = json.loads((HERE/"TRANSFER_LOCK.json").read_bytes())
    for k,sha in lock.items():
        base.pinned(HERE/k,sha)
    cells = read_panel(panel)
    kernel, hia = base.programmed()
    kernel.update(base.controls(root))
    old, net = mode4.load_weights()
    kernel["reset_hidden"] = old.tree(8) @ old.success
    kernel["edited"] = net.tree(8) @ net.success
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
            require(abs(pred["edited"] - net.forward(bits[-8:]))<1e-12, "prefix")
            pred["continuous"] = net.forward(bits)
            prior.append(tgt)
        groups.append(predictions)
    require(error<1e-12, "event scheduling")
    status = {k:sum(r["status"]==k for r in cells) for k in
              ("ok","unknown_history","unknown_target","ineligible")}
    return dict(scope="Frozen retrospective cross-source audit",model_lock=base.digest(
                (HERE/"TRANSFER_LOCK.json").read_bytes()),data=base.digest(panel.read_bytes()),
                collected=status,off_first_lane=late,second_queue_max_abs=error,
                HIA=hia,online_digest=audit.hexdigest(),**report(groups))


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path,help="previously frozen GRID.json and four BANK files")
    parser.add_argument("panel",type=Path,nargs="?",default=HERE/"TRANSFER_PANEL.json")
    args=parser.parse_args()
    print(json.dumps(run(args.root,args.panel),sort_keys=True,indent=2,allow_nan=False))
