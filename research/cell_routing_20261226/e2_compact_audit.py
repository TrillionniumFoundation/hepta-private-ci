"""Standard-library checks of the frozen experiment and its three reruns."""
from hashlib import sha256
from math import isclose,isfinite
import json
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent


def need(test):
    if not test:
        raise ValueError("inconsistent compact readout report")


def view(file,digest):
    buf = (ROOT/file).read_bytes()
    need(sha256(buf).hexdigest()==digest)
    return json.loads(buf)


def audit(results,prior):
    need(len(results)==4)
    times = {}
    identity = {}
    per_process = []
    for raw in results:
        need(raw["archive"]==prior["archive"] and raw["test_used"] is False and raw["active"] is False)
        need(raw["l2"]==.001 and raw["tolerance"]==2.e-6)
        need([s["seed"] for s in raw["seeds"]]==[2801,2802,2803])
        for s,t in zip(raw["seeds"],prior["seeds"],strict=True):
            need(s["original_shape"]==[4,5376,13] and s["shape"]==[4,1152,13])
            methods = s["methods"]
            seed = s["seed"]
            need(set(methods)=={"mean","newton","tilt","white"})
            for name,item in methods.items():
                runs = item["runs"]
                need(len(runs)==(1 if name=="mean" else 3))
                need(item["median_ns"]==median(q["ns"] for q in runs))
                audit = item["train_audit"]
                need(0<=max(audit["grad_error"],audit["value_error"])<1.e-10)
                need(audit["autograd_norm"]<=2.e-6)
                for r in runs:
                    need(type(r["ns"]) is int and r["ns"]>0 and r["status"]=="precision")
                    need(isfinite(r["objective"]) and 0<=r["gradient"]<=2.e-6)
                    need(isclose(r["gradient"],audit["autograd_norm"],abs_tol=1e-10))
                    need(isclose(r["bound"],r["gradient"]**2/.002))
                    if name=="white":
                        need(r["closures"]==r["reused"]+r["backward_calls"])
                    if name=="newton":
                        need(r["steps"]<=r["products"]<=12*r["steps"])
                    stamp = (item["digest"],item["evaluation"],{k:v for k,v in r.items() if k!="ns"})
                    need(identity.setdefault((seed,name),stamp)==stamp)
                    times.setdefault((seed,name),[]).append(r["ns"])
                    if name in ("mean","tilt"):
                        ref = t["records"][int(name=="tilt")]["methods"]["direct"]
                        need(abs(ref["runs"][0]["objective"]-r["objective"])<1.e-12)
                        need(abs(ref["evaluation"]["greedy_cost"]-item["evaluation"]["greedy_cost"])<1.e-12)
            u = methods["newton"]["runs"][0]
            v = methods["white"]["runs"][0]
            need(-v["bound"]-1e-12<=u["objective"]-v["objective"]<=u["bound"]+1e-12)
            per_process.append([seed,methods["white"]["median_ns"]/methods["newton"]["median_ns"]])
    return dict(white_over_newton=per_process,
                wins=sum(r>1. for _,r in per_process),
                pooled_median_ns={str(s):{k:median(v) for (j,k),v in times.items() if s==j}
                                  for s in (2801,2802,2803)})


if __name__=="__main__":
    base = view("e2_solve.json","e61404d119af67fe292829025c39285a7e837a5f4ba5233630a576eb8b668a8a")
    first = view("e2_compact.json","c03f7bbea66743ccfa09cc0919ccea9ada5df4bed9b11e7d89c9929292968330")
    reruns = view("e2_replicate.json","4c85db17486c92c1d87759ed3d9dde1126090e3a183428c8b530d709b4ad49fa")
    print(json.dumps(audit([first,*reruns],base),allow_nan=False,sort_keys=True))
