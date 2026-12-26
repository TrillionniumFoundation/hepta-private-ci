"""Verify frozen two-root upper and lower bounds with exact fractions."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
from pathlib import Path
import json
import sys


def read(path):
    return json.loads(path.read_bytes())


def check(ok):
    if not ok:
        raise ValueError("invalid bound")


def verify(f,t):
    mu = list(map(F,f["mu"]))
    acts = list(product(range(2),repeat=2))
    rs = [list(map(F,x)) for x in f["payoffs"]]
    eta_list = sorted({F(-p) for row in rs for p in row})
    check(eta_list==sorted(map(F,f["complete_loss_support"])))
    values = {}
    for row in t["fixed_eta_certificates"]:
        eta = F(row["eta"])
        check(eta in eta_list and eta not in values)
        beta = F(f["beta"])
        net = [[F(p)-F(f["call_cost"])-beta*max(F(0),-p-eta)/F(f["tail_probability"])
                for p in raw] for raw in rs]
        exp = lambda a: sum(mu[i]*net[i][v] for i,v in enumerate(a))-eta*beta
        val = dict(any=max(map(exp,acts)),alias=max(exp(a) for a in acts if a[0]==a[1]))
        check(F(row["MILP_integer_optimum"])==val["alias"])
        z = list(map(F,row["z"]))
        check(sum(z)==1 and min(z)>=0)
        for k in ("tight","loose"):
            M = list(map(F,row[k+"_M"]))
            occ = [list(map(F,r)) for r in row[k+"_primal_x"]]
            v = list(map(F,row[k+"_dual_V"]))
            y = [list(map(F,r)) for r in row[k+"_dual_lambda"]]
            h = F(row[k+"_dual_u"])
            for s in (0,1):
                check(sum(occ[s])==mu[s]<=M[s] and min(y[s])>=0)
                for a in (0,1):
                    check(0<=occ[s][a]<=z[a]*M[s])
                    check(v[s]+y[s][a]>=net[s][a])
            for a in (0,1):
                check(h>=sum(M[s]*y[s][a] for s in (0,1)))
            primal = sum(occ[i][j]*net[i][j] for i,j in acts)-eta*beta
            dual = sum(v[i]*mu[i] for i in (0,1))+h-eta*beta
            check(dual==primal==F(row[k+"_primal"])==F(row[k+"_dual"])>=val["alias"])
            val[k] = dual
        values[eta] = val
    check(sorted(values)==eta_list)
    best = {k:max(r[k] for r in values.values()) for k in ("any","alias","tight","loose")}
    check(best["any"]==F(t["full_state_optimal_J"]) and best["alias"]==F(t["alias_optimal_J"]))
    return dict(points={str(e):r for e,r in values.items()},best=best,
                excess=best["loose"]-best["alias"])


def audit(w32,w33,w30,w31):
    result = read(w32/"run_once/RESULT.json")
    for name,k in (("FIXTURE.json","fixture"),("PROTOCOL.json","protocol"),
                   ("qualify_alias_bound.py","qualification_source")):
        raw = (w32/name).read_bytes()
        check(dict(bytes=len(raw),sha256=sha256(raw).hexdigest())==result[k])
    meta = read(w33/"DEPENDENCY_MANIFEST.json")
    check(sha256((w30/"PROTOCOL.json").read_bytes()).hexdigest()==meta["scientific_protocol_sha256"])
    check(sha256((w31/"run_bounded_rog_pipeline.py").read_bytes()).hexdigest()==meta["host_driver_sha256"])
    check(len(read(w30/"PROTOCOL.json")["sources"])==meta["scientific_source_count_unchanged"])
    return dict(toy=verify(read(w32/"FIXTURE.json"),result["toy"]),
                calls_reported=result["counts"],unchanged_sources=meta["scientific_source_count_unchanged"],
                declared_dependency=[meta["distribution"],meta["version"]],
                import_at_this_revision=meta["ROG_3_14_import_compatibility"])


if __name__=="__main__":
    print(json.dumps(audit(*map(Path,sys.argv[1:])),sort_keys=True,indent=2,default=str))
