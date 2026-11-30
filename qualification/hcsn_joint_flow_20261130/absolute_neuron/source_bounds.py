"""Post-primary source-only box diagnostic, without held signal access or prediction."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import argparse
import json

import numpy as np
from scipy.optimize import minimize

import firstpass as fp


def wider(job):
    archive,held,fits=job
    data=fp.get_data(archive,[s for s in fp.STIM if s!=held])
    packed=fp.pack([t for traces in data.values() for t in traces])
    models={}
    for label in fp.MODELS[:-1]:
        prior=fits[label]["fit"]
        bounds=[(-5.,5.)]*2+list(prior["bounds"])[2:]
        before=fp.sequence_loss(np.asarray(prior["theta"]),label,packed)
        opt=minimize(fp.sequence_loss,np.array(prior["theta"]),args=(label,packed),
                     method="L-BFGS-B",bounds=bounds,
                     options={"ftol":1e-12,"gtol":3e-6,"maxiter":180,"maxls":45,"eps":1e-6})
        models[label]={"prior_source_penalized_nll_per_source_event":float(before),
                       "wide_source_penalized_nll_per_source_event":float(opt.fun),
                       "wide_theta":opt.x.tolist(),"source_only_optimization_success":bool(opt.success),
                       "iterations":int(opt.nit)}
    return held,models


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("archive");p.add_argument("results");p.add_argument("output")
    args=p.parse_args()
    res=json.loads(Path(args.results).read_text())
    jobs=[(args.archive,s,res["folds"][s]["models"]) for s in fp.STIM]
    with ProcessPoolExecutor(max_workers=4) as pool:
        out=dict(pool.map(wider,jobs))
    Path(args.output).write_text(json.dumps({"post_primary":True,"new_held_forecasts":0,
        "change":"Expand log distance and log drift bounds from [-3,3] to [-5,5]; warm start from primary source optimum",
        "folds":out},indent=2,allow_nan=False)+"\n")
