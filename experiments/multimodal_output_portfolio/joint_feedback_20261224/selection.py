"""Select input subsets only on training. Compare represented and integer root laws."""
import argparse
import io
import json
from math import fsum
from pathlib import Path
from statistics import fmean
import struct
import zipfile

from analyze import TRAIN,EVAL,measure,summary,paired,pooled
from saved import check,counts,position,fraction
from prepare import write,dump,bound,AFTER

MODES = ("text","image","audio","video")
QUALITY = ("gross",*MODES)


def read(directory,full,index):
    reg = json.loads((directory/"generated.json").read_bytes())
    obs,root = {},{}
    for mask in range(1,16):
        obs[mask],root[mask] = [],[]
        for i in index:
            if mask==15:
                name = f"11_{i:02d}"
                data = full.read(name+".zip")
                scores = json.loads(full.read(name+".json"))
            else:
                name = f"{mask:02d}_{i:02d}"
                data = bound((directory/(name+".zip")).read_bytes(),reg[name])
                scores = json.loads((directory/(name+".json")).read_bytes())
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                t = json.loads(bound(z.read("GENERATION.json"),scores["generation_sha256"]))
            check(struct.unpack("<4f",bytes.fromhex(t["policy_nodes"][0]["state"]["mask_f32_le_hex"]))==
                  tuple((mask>>j)&1 for j in range(4)), "mask bits")
            node = t["policy_nodes"][0]
            p = struct.unpack("<5f",bytes.fromhex(node["policy_f32_le_hex"]))
            root[mask].append(([x/fsum(p) for x in p],[x/16 for x in counts(node)]))
            rows,law = {},{}
            for leaf,v in zip(t["leaves"],scores["leaves"],strict=True):
                j = position(leaf["private_path"])
                law[j] = leaf["count"]/1024
                rows[j] = dict(gross={i:fraction(v["joint_quality"])},
                               q=list(map(fraction,v["modal_quality"])),valid=v["all_payloads_valid"],
                               text=v["text_valid_nonempty"])
            check(len(rows)==73,"complete")
            obs[mask].append(measure(rows,i,law))
    result = {}
    for m in range(1,15):
        result[m] = {}
        for k,label in enumerate(("represented","integer")):
            tv = [fsum(abs(x-y) for x,y in zip(a[k],b[k]))/2 for a,b in zip(root[m],root[15])]
            result[m][label] = dict(mean=fmean(tv),maximum=max(tv),changed=sum(v>0 for v in tv))
    return obs,result


def fit(records):
    results = {m:summary(xs) for m,xs in records.items()}
    def ok(m,avail):
        cur = results[m]
        return cur["nonempty"]==cur["valid"]==1 and all(cur[k]>=results[avail][k] for k in QUALITY)
    def rank(m):
        return results[m]["pooled"],m.bit_count(),-m
    decision = {}
    for a in range(1,16):
        candidates = [m for m in range(1,16) if m&a==m]
        feasible = [m for m in candidates if ok(m,a)]
        decision[a] = dict(unrestricted=max(candidates,key=rank),
                           quality_preserving=max(feasible,key=rank) if feasible else None)
    return decision


def evaluate(training,evaluation,offline,seal):
    idx = json.loads((offline/"index.json").read_bytes())
    with zipfile.ZipFile(io.BytesIO(bound((offline/"panel.zip").read_bytes(),idx["archive"]["sha256"]))) as z:
        check(json.loads(z.read("run.json"))["arms"]["11"]["checkpoint"]==AFTER,"full")
        tr,tv0 = read(training,z,TRAIN)
        decision = fit(tr)
        write(seal,dump(decision))
        ev,tv1 = read(evaluation,z,EVAL)
    result = {}
    for field in ("unrestricted","quality_preserving"):
        sel = decision[15][field]
        def mix(data):
            base,chosen = [],[]
            for a in range(1,16):
                base.extend(data[a])
                # Infeasibility is explicit. The aggregate charges the unchanged default.
                chosen.extend(data[decision[a][field] or a])
            return dict(base=pooled(base),selected=pooled(chosen),delta=pooled(chosen)-pooled(base),
                        infeasible_retained=[a for a in decision if decision[a][field] is None])
        result[field] = dict(chosen_when_all_available=sel,training=paired(tr[15],tr[sel]),
                             evaluation=paired(ev[15],ev[sel]),training_uniform=mix(tr),
                             evaluation_uniform=mix(ev))
    return dict(decisions=decision,root_tv_train=tv0,root_tv_evaluation=tv1,full=result,
                training={k:summary(v) for k,v in tr.items()},
                evaluation={k:summary(v) for k,v in ev.items()})


if __name__=="__main__":
    ap = argparse.ArgumentParser()
    for name in ("training","evaluation","offline","seal","result"):
        ap.add_argument(name,type=Path)
    a = ap.parse_args()
    r = evaluate(a.training,a.evaluation,a.offline,a.seal)
    with a.result.open("x") as f:
        print(json.dumps(r,indent=2,allow_nan=False,sort_keys=True),file=f)
