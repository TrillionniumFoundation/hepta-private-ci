"""Validate the saved content-only controls against every prior grouped score."""
from hashlib import sha256
from itertools import product
import json
import math
from pathlib import Path
from statistics import mean

BASE = Path(__file__).resolve().parent
OLD = ("zero","edit","composed","length","no_length","pair")
NOW = ("pair","edit","composed","length")
SCALES = ("language","column")
SCENES = ("shared","excluded")


def need(v):
    if not v:
        raise ValueError("inconsistent coordinate audit")


def read(path):
    return json.loads((BASE/path).read_bytes())


def check(data):
    prior = read("matched_readout.json")
    need(data["plan"]=="e8ba84e07ab377615a9e25ea92e7a1f6e350023f" and data["meta"]==prior["meta"])
    need(data["active"] is False and data["settlement"] is False)
    for k,n in [("source","matched_content.py"),("reference","matched_readout.json")]:
        need(data[k]==sha256((BASE/n).read_bytes()).hexdigest())
    after = data["rows"]
    need(len(after)==len(prior["runs"])==9)
    def vector(v):
        need(len(v)==3 and all(math.isfinite(a) and a>=0 for a in v))
    differences = []
    for obs,ref in zip(after,prior["runs"],strict=True):
        need((obs["n"],obs["seed"])==(ref["n"],ref["seed"]))
        rm = obs["removal"]
        need(0<=rm["weight_max_gap"]<1e-8 and 0<=rm["same_scale_max_gap"]<1e-8)
        need(0<=rm["changed_coordinates"]<=rm["coordinates"]==256*28*29)
        need(0<=rm["refit_rms_gap"]<=rm["refit_max_gap"]<math.inf)
        need(set(obs["content"])==set(SCALES) and set(obs["parts"])==set(SCENES))
        need(all(set(src)==set(SCENES) for src in obs["content"].values()))
        for name in SCENES:
            scores = obs["parts"][name]["scores"]
            need(set(scores)==set(OLD) and 0<=obs["parts"][name]["max_gap"]<1e-10)
            for k,e in scores.items():
                vector(e["length"])
                vector(e["symbols"])
                panel = ref["dev"][name]["mse"][k]
                for n in range(1,4):
                    avg = mean(v for i,v in enumerate(panel,1) if i.bit_count()==n)
                    differences.append(abs(avg-e["length"][n-1]-e["symbols"][n-1]))
            for kind in SCALES:
                v = obs["content"][kind][name]
                need(set(v)=={"mean"}|{key+suf for key in NOW for suf in ["","_offset"]})
                for e in v.values():
                    vector(e)
                for suf in ("","_offset"):
                    need(abs(v["composed"+suf][0]-v["edit"+suf][0])<1e-12)
                for key in ("mean","length","length_offset"):
                    need(max(abs(a-b) for a,b in zip(v[key],obs["content"]["language"][name][key],
                                                        strict=True))<1e-12)
    need(max(differences)<1e-10)
    old = {k:[mean(v for row in after for src in row["parts"].values()
                   for v in src["scores"][k][part]) for part in ["length","symbols"]] for k in OLD}
    summary = []
    for kind,n in product(SCALES,[16,64,256]):
        panels = [v["content"][kind][name] for v in after if v["n"]==n for name in SCENES]
        losses = {key:mean(e for p in panels for e in p[key]) for key in panels[0]}
        wins = {k:{base:sum(x<y for p in panels for x,y in zip(p[k],p[base],strict=True))
                   for base in ("mean",k+"_offset","length")} for k in NOW}
        summary.append(dict(scale=kind,n=n,losses=losses,wins=wins,groups=18))
    removed = [r["removal"] for r in after]
    return dict(decomposition=old,secondary=summary,grouped_error=max(differences),
                max_fixed=max(s["same_scale_max_gap"] for s in removed),
                min_rms=min(s["refit_rms_gap"] for s in removed),
                max_rms=max(s["refit_rms_gap"] for s in removed),
                max_difference=max(s["refit_max_gap"] for s in removed),
                reported_coordinates=sum(s["coordinates"] for s in removed),
                changed=sum(s["changed_coordinates"] for s in removed))


if __name__=="__main__":
    print(json.dumps(check(read("matched_content.json")),sort_keys=True,separators=(",",":"),
                     allow_nan=False))
