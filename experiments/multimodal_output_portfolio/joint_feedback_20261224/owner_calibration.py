"""Decompose first-action error on the saved actual branches, never choose on test outcomes."""
import argparse
import io
import json
from pathlib import Path
import zipfile

from live_owner import Forecaster,ce,pairwise,best,outcomes,QUARTERS
from analyze import EVAL,TRAIN,COST
from prepare import AFTER, bound, dump, write
from saved import check,position
from stage_select import layout
from test_owner import joint
import numpy as np
import torch


def features(g):
    t = g["t"]["input"]
    return torch.from_numpy(np.frombuffer(bytes.fromhex(t["embedding_f32_le_hex"]),"<f4")
                            .copy().reshape(4,768))


def child_input(g,i):
    t = g["t"]
    s = t["policy_nodes"][i]["state"]
    m = (i-1)//2
    j = s["payload_cache"][m]
    return np.r_[np.frombuffer(bytes.fromhex(s["readout_f32_le_hex"]),"<f4"),
                 np.frombuffer(bytes.fromhex(t["payloads"][j]["feedback_f64_le_hex"]),"<f8")]


def paid_tree(y,mul):
    net = y-np.array(COST)*mul
    return np.array([[*[ce(net[8*i+1+2*j:8*i+3+2*j]) for j in range(4)],net[i]]
                     for i in range(1,9)])


def policies(f,x,g,q):
    mul = q/4
    dist = np.square(f.embed-x.double().numpy()).sum((1,2))/4
    initial = f.root(dist,mul)
    forecast = pairwise(initial,mul,0)-mul/8
    training = f.ys[np.argsort(dist,kind="stable")[:4]]
    # Independent computation from complete path fees for every candidate continuation.
    fixed = ce([paid_tree(y,mul) for y in training],axis=0)
    plan,children = [],[]
    signals = []
    for m in range(4):
        z = ce(fixed[2*m:2*m+2],axis=0)
        b = best(z)
        check(abs(z[b]-forecast[m])<1e-12,"training-assumed continuation")
        plan.extend([b,b])
        for j in range(2):
            idx = 2*m+j+1
            signal = f.child(dist,m,child_input(g,idx))
            signals.append(signal.tolist())
            children.append(best(pairwise(signal,mul,1)))
    return dict(values=forecast.tolist(),root=best(forecast),plan=plan,children=children,
                first=initial.tolist(),second=signals)


def expected_path(r,tape):
    a = r["root"]
    if a==4:
        return [4]
    b = r["children"][2*a+(tape&1)]
    path = [a,1 if tape&1 else -1,b]
    return path if b==4 else [*path,1 if tape&2 else -1]


def check_live(r,g,path,history,tape):
    check(path==expected_path(r,tape),"executed plan")
    ids = [0] if path[0]==4 else [0,position(path[:2])]
    check(len(history)==len(ids),"live frames")
    for (digest,signal),i in zip(history,ids):
        node = g["t"]["policy_nodes"][i]["state"]
        hashes = [g["t"]["payloads"][j]["sha256"] for j in node["payload_cache"]]
        check(joint(hashes)==digest and signal==(r["second"][i-1] if i else r["first"]),"forecast bytes")


def errors(d):
    return dict(bias=float(d.mean()),mae=float(abs(d).mean()),rmse=float(np.mean(d*d)**.5),
                max_abs=float(abs(d).max()),mae_by_action=abs(d).mean(axis=0).tolist())


def calculate(plans,y,q,live):
    proj,assumed,replan,oracle,selected,matched = [],[],[],[],[],[]
    differences = 0
    for i in EVAL:
        r = plans[q][i]
        v = paid_tree(y[i],q/4)
        def aggregate(decisions):
            vals = v[np.arange(8),decisions]
            return np.r_[ce(vals.reshape(4,2),axis=1),y[i][0]-COST[0]*q/4]
        a,b = aggregate(r["plan"]),aggregate(r["children"])
        opt = aggregate(v.argmax(1))
        check(np.min(opt-b)>=-1e-12,"hindsight order")
        m = r["root"]
        earned = ce([y[i][j]-COST[j]*q/4 for j in (position(expected_path(r,u)) for u in range(4))])
        check(abs(earned-b[m])<1e-12,"path integration")
        proj.append(r["values"])
        assumed.append(a)
        replan.append(b)
        oracle.append(opt)
        selected.append(b[m])
        matched.append(a[m])
        differences += sum(x!=y for x,y in zip(r["plan"],r["children"]))
    p,s,h,o = map(np.array,(proj,assumed,replan,oracle))
    selected = np.asarray(selected)
    regret = h.max(1)-selected
    # Subtracting emission removes any action-independent level error.
    pred = p[:,:4]-p[:,4:]
    uplift = h[:,:4]-h[:,4:]
    gap = np.max(abs(pred-uplift),axis=1)
    check(np.all(regret<=2*gap+2e-12),"regret bound")
    near = ce(selected)
    check(abs(live["policy"]["adaptive"]["pooled"]-near)<1e-12,"live CE")
    return dict(predicted_minus_assumed=errors(p-s),replanned_minus_assumed=errors(h-s),
                predicted_minus_replanned=errors(p-h),uplift_error=errors(pred-uplift),
                changed_second_decisions=differences,total_second_decisions=64,
                positive_actions=int(np.sum(uplift>1e-12)),
                missed_positive=int(np.sum((uplift>1e-12)&(pred<=1e-12))),
                false_positive=int(np.sum((uplift<=1e-12)&(pred>1e-12))),
                solved_people=int(np.sum(regret<1e-12)),max_root_regret=float(max(regret)),
                live_pooled=float(near),assumed_policy_pooled=float(ce(matched)),
                best_root_pooled=float(ce(h.max(1))),full_oracle_pooled=float(ce(o.max(1))),
                selected_root_regret=float(ce(h.max(1))-near),
                remaining_second_regret=float(ce(o.max(1))-ce(h.max(1))))


def study(offline,owner,report,seal):
    idx = json.loads((offline/"index.json").read_bytes())
    full = zipfile.ZipFile(io.BytesIO(bound((offline/"panel.zip").read_bytes(),idx["archive"]["sha256"])))
    check(json.loads(full.read("run.json"))["arms"]["11"]["checkpoint"]==AFTER,"baseline")
    graphs = [layout(full.read(f"11_{i:02d}.zip")) for i in range(16)]
    def labels(i):
        return outcomes(graphs[i],json.loads(full.read(f"11_{i:02d}.json")))
    x = list(map(features,graphs))
    forecaster = Forecaster([(graphs[j],labels(j)) for j in TRAIN],x)
    check(json.loads((owner/"fit.json").read_bytes())["rule"]==forecaster.contract,"trained estimator")
    plans = {q:{i:policies(forecaster,x[i],graphs[i],q) for i in EVAL} for q in QUARTERS}
    write(seal,dump(plans))
    paths = json.loads((owner/"paths.json").read_bytes())
    seen = set()
    for q,i,tape,path,history,cache in paths:
        check_live(plans[q][i],graphs[i],path,history,tape)
        seen.add((q,i,tape))
    check(len(seen)==len(paths)==160,"all live decisions")
    y = {i:labels(i) for i in EVAL}
    live = json.loads(report.read_bytes())["results"]
    return dict(cases=8,live_matches=len(seen),action_order=["text","image","audio","video","emit"],
                results={q:calculate(plans,y,q,live[str(q)]) for q in QUARTERS})


if __name__=="__main__":
    p = argparse.ArgumentParser()
    for k in ("offline","owner","report","seal","result"):
        p.add_argument(k,type=Path)
    a = p.parse_args()
    r = study(a.offline,a.owner,a.report,a.seal)
    with a.result.open("x") as f:
        print(json.dumps(r,indent=2,sort_keys=True,allow_nan=False),file=f)
