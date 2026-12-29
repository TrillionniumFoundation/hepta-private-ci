"""Reconstruct every reported comparison from its four matched runs."""
import json

from image_verify import SEEDS,PAIRS,REPLAY,read,digest,need,check_pair
from temporal_verify import mean
from rank_verify import RUN

PLAN = "4c92d7dcd403d7b5e2fc675eea3d355ec3000c80"
DATA = "ee3c33a6ad9ac22af1a555bdb590fc95f1c90b5a61b21954902977d3736283c5"


def audit():
    x = read("shared.json",DATA)
    prev = read("rank.json",RUN)
    base = read("image_pairs.json",PAIRS)
    need(x["previous"]==RUN and x["pairs"]==PAIRS and x["plan"]==PLAN and
         x["replay"]==REPLAY and not x["production"] and not x["settlement"])
    for k,h in x["sources"].items():
        need(digest(k)==h)
    gains = []
    errors = []
    rates = []
    for s,r,q in zip(SEEDS,x["rows"],prev["rows"],strict=True):
        name = "image_"+str(s)+".json"
        prior = read(name,base["files"][name])
        need(s==r["seed"]==q["seed"] and r["stream"]==prior["training_index"]==q["index"])
        need(r["earlier_ns"]==q["index_ns"]+q["extract_ns"]+q["arms"]["all"]["fit_ns"])
        need(min(r[t] for t in ("basis_ns","observe_ns","prepare_ns"))>0)
        for k,w in zip(("one","two"),(128,256),strict=True):
            a = r["arms"][k]
            need(a["width"]==w and a["parameters"]==w*30+28+784*65)
            need(a["whole_ns"]==r["prepare_ns"]+r["basis_ns"]+a["fit_ns"]+a["setup_ns"] and
              min(a[j] for j in ("direct_ns","online_ns","fit_ns","setup_ns"))>0)
            need([z[:2] for z in a["cases"]]==[[n,p] for n in (50,100) for p in (1.e-6,1.e-4,1.e-2,1.)]
              and a["selected"]==min(range(8),key=lambda j:a["cases"][j][3]))
            need(all(0<=z[2]<1.e-9 and 0<z[3]<1 for z in a["cases"]) and
              len(a["errors"])==2 and min(a["errors"])>=0 and max(a["errors"])<1.e-9)
            errors.extend(a["errors"])
            for v in ([a] if k=="one" else [a,a["zero"],a["swap"]]):
                need(abs(mean(v["bands"])-v["mse"])<1.e-12 and
                      abs(mean(v["halves"])-v["mse"])<1.e-12 and 0<v["mse"]<1)
        m = r["arms"]["two"]
        y = m["mse"]
        delta = dict(rank=q["arms"]["all"]["mse"]-y,current=r["arms"]["one"]["mse"]-y,
              pca=next(a["mse"] for a in prior["rows"] if a["key"]=="G")-y)
        for k,v in delta.items():
            check_pair(r["paired"][k],v)
        if s!=2953:
            gains.append(delta)
            rates.append(r["earlier_ns"]/m["whole_ns"])
    for k in gains[0]:
        check_pair(x["paired"][k],mean([v[k] for v in gains]))
    rows = x["rows"][1:]
    def average(k):
        runs = [v["arms"][k] for v in rows]
        info = {v:mean([a[v] for a in runs]) for v in ("mse","fit_ns","whole_ns","online_ns",
                                                         "direct_ns","setup_ns")}
        if k=="two":
            for m in ("zero","swap"):
                info[m] = mean([r[m]["mse"] for r in runs])
        return dict(**info,bands=[mean(z) for z in zip(*(a["bands"] for a in runs),strict=True)],
                    selected=[a["cases"][a["selected"]][:2] for a in runs])
    return dict(plan=PLAN,file=DATA,one=average("one"),two=average("two"),gain=gains,ratio=rates,
        speed=min(rates)>1,quality=all(d["rank"]>0 for d in gains),
        shared={k:mean([v[k] for v in rows]) for k in ("basis_ns","prepare_ns","observe_ns")},
        worst_rounding=max(errors),production=False,settlement=False)


if __name__=="__main__":
    print(json.dumps(audit(),sort_keys=True,separators=(",",":"),allow_nan=False))
