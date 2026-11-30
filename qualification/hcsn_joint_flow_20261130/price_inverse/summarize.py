"""Assess fitted parameters only after measurement-based estimators have returned."""
import json
from collections import Counter
from pathlib import Path

import numpy as np
from kernel import rates,cdf

HERE=Path(__file__).resolve().parent


def summarize():
    truth=json.loads((HERE/"validation.json").read_text())["true"]
    fitted=json.loads((HERE/"fits.json").read_text())
    observed=json.loads((HERE/"measurements.json").read_text())
    natives=observed["records"]
    result={"designs":{},"quote_noise":{},"aggregate_generated_cdf":[]}
    for key in ("0.5","0.12"):
        block=[r for r in natives if r["n"]==64 and r["width"]==.1]
        gammas=np.array([(r["measured_log_quotes"][key][0]-r["measured_log_quotes"][key][1])/(float(key)-.1) for r in block])
        result["quote_noise"][key]={"observed_gamma_rmse":float(np.sqrt(np.mean((gammas-truth["gamma"])**2))),
                  "theoretical_gamma_sd":2**.5*.01/(float(key)-.1),"nonpositive_gamma":int(sum(gammas<=0))}
    for n in (64,512,4096):
        for width in (.1,.3,.6):
            rows=[r for r in fitted if r["n"]==n and r["width"]==width]
            assert len(rows)==96
            tab={}
            for kind in ("quadratic","exact_center","exact_three"):
                vals=[r["fits"][kind] for r in rows]
                successes=[v for v in vals if v["status"]=="valid"]
                tab[kind]={"n_valid":len(successes),"status":dict(Counter(v["status"] for v in vals)),
                    "optimizer_box_boundary":sum(int(v.get("boundary",False)) for v in successes)}
                if not successes:continue
                tab[kind]["raw_nonpositive_r_or_payout"]=sum(min(z["rT"],z["deltaT"])<=0 for z in successes)
                tab[kind]["same_events_perfect_q_nonpositive_r_or_payout"]=sum(min(rates(z["a"],z["v"],truth["gamma"]))<=0 for z in successes)
                tab[kind]["all_four_parameters_physical"]=sum(z["v"]>0 and min(z["rT"],z["deltaT"])>0 for z in successes)
                tab[kind]["median_absolute_errors"]={}
                for metric in ("a","v","rT","deltaT"):
                    diff=[abs(z[metric]-truth[metric]) for z in successes]
                    tab[kind]["median_absolute_errors"][metric]=float(np.median(diff))
                if kind=="quadratic":
                    tab[kind]["median_abs_log_intercept_mismatch"]=float(np.median([abs(z["log_intercept_mismatch"]) for z in successes]))
            result["designs"][f"{n}_{width}"]=tab
            if n==4096:
                block=[r for r in natives if r["n"]==n and r["width"]==width]
                counts=np.array([r["counts"] for r in block]).sum(axis=0)
                starts=np.array(observed["starts"])
                for op,t in ((0,1-width/2),(1,1+width/2)):
                    target=cdf(truth["a"],truth["v"],starts,t)[0]
                    emp=counts[:,:op+1].sum(axis=1)/(96*n)
                    z=(emp-target)/np.sqrt(target*(1-target)/(96*n))
                    result["aggregate_generated_cdf"].append({"t":t,"empirical":emp.tolist(),"exact":target.tolist(),"z":z.tolist()})
    (HERE/"summary.json").write_text(json.dumps(result,indent=2)+"\n")


if __name__=="__main__":
    summarize()
