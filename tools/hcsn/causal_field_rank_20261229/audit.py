"""Audit stored summary consistency. Full numerical replay is in verify.py."""
import json
from pathlib import Path
import hashlib
import numpy as np

HERE = Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE/name).read_bytes())


def need(value):
    if not value:
        raise ValueError("inconsistent field report")


def main():
    physical,tangent,first,post = [read(k+".json") for k in ("PHYSICAL","TANGENT","INCREMENT","DELAY")]
    need(len(physical["results"])==3 and tangent["cuts"]==physical["cuts"])
    for data in (physical,first,post):
        need(data["native"]["pairs"] > 0 and data["native"]["source_sha256"]==physical["native"]["source_sha256"])
    for a,b,c,d in zip(*(r["results"] for r in (physical,tangent,first,post)),strict=True):
        name = a["size"]
        need(name==b["size"]==c["size"]==d["size"])
        h,L = a["width"],a["layers"]
        need(a["total_weights"]==32*h+4*L*h*(h+1)+28*(h+1))
        need(a["state_words"]==2*h*L)
        f = a["finite"]
        for v in (a["head_minor"],f["first_layer_b"],f["first_layer_a"],f["future_minor"]):
            need(v["rank"]==len(set(v["columns"])) and int(v["numerator"])<int(v["denominator"]))
        need(f["future_minor"]["rank"]==64 and a["head_minor"]["rank"]==28)
        need(f["reference"]["rank"]==[4]*len(physical["cuts"]))
        need(b["reachable_transpose"]["shape"]==b["observable"]["shape"]==[96,2*L*h])
        need(b["hankel_error"]<1e-11 and b["impulse_error"]<1e-11)
        for chart in [a["head"],f["reference"],f["future"],b["hankel"],b["observable"],b["reachable_transpose"]]:
            s = np.asarray(chart["sv"])
            need(chart["rank"]==[int((s>r*s.max()).sum()) for r in physical["cuts"]])
        actions = a["interventions"]
        need(actions["visible"]["changed_states"]==actions["null"]["changed_states"]==0)
        need(actions["visible"]["peak_head"]>actions["null"]["peak_head"]>0)
        need((actions["shared_slot_d"]["peak_head"]==0)==(h in (1024,2048)))
        need(c["status"]=="evaluated" and c["old_output_change"]==0)
        for suffix,report in (("-aux.npy",c),("-odd.npy",d)):
            source = read("AUXILIARY.json")[name+suffix]
            need(source["shape"]==[28,h+1] and source["array_sha256"]==report["stored"])
            if (HERE/(name+suffix)).exists():
                need(hashlib.sha256((HERE/(name+suffix)).read_bytes()).hexdigest()==source["npy_sha256"])
        need(c["edit"]["keep_rank"]==18 and c["edit"]["projected_edit_rank"]==112)
        need(c["all_groups_pass"]==all(v["edited"]["normalized"]<=c["threshold"] for v in c["groups"].values()))
        need(all(v["direct"]["normalized"]==0 and v["zero"]["normalized"]==1 for v in c["groups"].values()))
        for x in d["methods"].values():
            need(x["all_groups_pass"]==all(t["normalized"]<=d["threshold"] for t in x["groups"].values()))
        print(name,"ok")


if __name__=="__main__":
    main()
