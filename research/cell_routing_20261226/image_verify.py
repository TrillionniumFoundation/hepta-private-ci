"""Check all image arms, proof of matching inputs, and grouped image deltas."""
from hashlib import sha256
import json
from math import fsum
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = "7f5e6565a0469191eada7c67964d8e121ef01973"
PAIRS = "3220fcb6bd59dd33c499064f8075028b46aa5a89a53b31dc30bf2c5920a851fd"
REPLAY = "c6bb3d88cfd814378001b4cadb3b8681b710b8e326d26dcb896058d92ffe8cad"
SEEDS = (2953,2954,2955,2956)
BASE = "08f2ccca6dae975033e1949718a42531a32f842d356bec8bce1f62f9758b8167"


def need(x):
    if not x:
        raise ValueError("inconsistent image replay")


def digest(name):
    return sha256((HERE/name).read_bytes()).hexdigest()


def read(name,h):
    need(digest(name)==h)
    return json.loads((HERE/name).read_bytes())


def check_pair(x,expected):
    need(x["wins"]+x["ties"]+x["losses"]==256 and min(x["wins"],x["ties"],x["losses"])>=0)
    need(abs(expected-x["mean"])<1.e-12 and x["deleted"][0]<=expected<=x["deleted"][1])


def audit():
    q = read("image_replay.json",REPLAY)
    paired = read("image_pairs.json",PAIRS)
    need(q["plan"]==paired["plan"]==PLAN and paired["evaluated"]==28*256 and
         paired["script"]==digest("image_pairs.py"))
    need(all(all(x[k] for k in ("same_stream","same_validation","same_test","same_weights"))
             for x in q["checks"]))
    streams = set()
    arms = {}
    errors = []
    for s,order in zip(SEEDS,("ABCDEFG","BCDEFGA","CAGFDEB","GFEBDAC"),strict=True):
        name = "image_"+str(s)+".json"
        v = read(name,paired["files"][name])
        need(v["seed"]==s and v["order"]==order=="".join(r["key"] for r in v["rows"]))
        need(v["images"]==3200 and 0<v["distinct"]<=2048 and v["plan"]==PLAN and
             v["subset"]==q["subset"] and v["proof"]==REPLAY)
        need(all(digest(k)==v["sources"][k] for k in ("image_trial.py","image_readout.py")))
        stream = v["training_index"]
        streams.add(stream)
        rows = arms[s] = {x["key"]:x for x in v["rows"]}
        for k,r in rows.items():
            need(stream==r["indices"] and r["training_ns"]>0)
            need(abs(fsum(n*x for n,x in zip(r["counts"],r["by_class"],strict=True))/256-
                     r["mse"])<1.e-12 and sum(r["counts"])==256)
            need(len(r["counts"])==10 and r["counts"]==rows["A"]["counts"])
            need(all(0<=r[m]<=1 for m in ("mse","zero","swapped","mae","per_image_p90_mse")))
            best = min(r["cases"],key=lambda x:x["mse"])
            need(best["step"]==r["selected_step"])
            if k in "AB":
                need([t["step"] for t in r["cases"]]==[0,50,100])
            else:
                rates = (0.,) if k=="G" else (1.e-6,1.e-4,1.e-2,1.)
                need([(t["step"],t["rate"]) for t in r["cases"]]==
                     [(n,x) for n in (50,100) for x in rates] and best["rate"]==r["rate"])
                need(r["feature_ns"]+r["solve_validate_ns"]==r["training_ns"])
                if k in "CDE":
                    errors.extend(x["residual"] for x in r["cases"])
        need(rows["C"]["design"]==rows["F"]["design"])
        need(all(c["obj"]<=f["obj"]+1.e-9 for c,f in
                 zip(rows["C"]["cases"],rows["F"]["cases"],strict=True)))
        for k in "ABDEFG":
            check_pair(paired["per_seed"][str(s)][k],rows[k]["mse"]-rows["C"]["mse"])
        if s==2953:
            need(stream==BASE and all(rows[k]["mse"]==r["prior"]
                 for k,r in zip("AB",q["checks"],strict=True)))
    need(len(streams)==4 and len(errors)==96 and max(errors)<1.e-8)
    info = {}
    for k in "ABCDEFG":
        info[k] = {m:fsum(arms[s][k][m] for s in SEEDS[1:])/3
                   for m in ("mse","mae","per_image_p90_mse","training_ns","zero","swapped")}
        if k!="C":
            for label,metric in (("faster","training_ns"),("better","mse")):
                info[k][label] = sum(arms[s]["C"][metric]<arms[s][k][metric] for s in SEEDS[1:])
            info[k]["joint"] = sum(all(arms[s]["C"][m]<arms[s][k][m] for m in ("training_ns","mse"))
                               for s in SEEDS[1:])
    for k in "ABDEFG":
        check_pair(paired["pooled"][k],info[k]["mse"]-info["C"]["mse"])
    return dict(plan=PLAN,pairs=PAIRS,repeat=REPLAY,mean=info,
                max_normal_error=max(errors),passes=info["A"]["joint"]==3,
                per_seed_ratio=[arms[s]["A"]["training_ns"]/arms[s]["C"]["training_ns"]
                                for s in SEEDS[1:]],settlement=False,production=False)


if __name__=="__main__":
    print(json.dumps(audit(),sort_keys=True,separators=(",",":"),allow_nan=False))
