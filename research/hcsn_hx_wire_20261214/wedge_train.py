"""Replace the risk force only. Use the same optimization, split and exposure."""
import json
from pathlib import Path
from functools import partial
import numpy as np
import experiment as exp
import flow
import wedge


def main():
    run = flow.run
    result = []
    try:
        for rho in (-.5,0.,.5):
            flow.run = partial(run,kernel=wedge.compiler(rho))
            for dataset in ("audio","digits"):
                data = exp.load_data(dataset)
                for seed in exp.SEEDS:
                    v,p = exp.single(dataset,data,"hx",seed)
                    # exp.single also calls the stock independent model. Its error
                    # here would measure a change of model, not table precision.
                    v.pop("max_logit_lookup_error")
                    v.pop("reference_disagreements")
                    v.pop("epochs")
                    v["rho"] = rho
                    result.append(v)
                    print(dataset,rho,seed,v["test"]["acc"],flush=True)
    finally:
        flow.run = run
    Path("wedge_train.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
