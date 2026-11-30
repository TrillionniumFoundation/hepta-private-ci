"""Project the prescribed first-tick inverse drive onto attainable input spans."""
from pathlib import Path
import json
import numpy as np
import torch
import train as t


def project(z,target):
    design=np.column_stack((z,np.ones(len(z)))).astype(float)
    pred=design@np.linalg.lstsq(design,target,rcond=None)[0]
    return dict(n=len(target),rank=int(np.linalg.matrix_rank(design)),
                best_squared_residual_fraction=float(np.sum((pred-target)**2)/np.sum((target-target.mean(0))**2)))


def main():
    x,y,_,_,_=t.study.read_inputs(t.args.data)
    results={}
    for seed in t.SEEDS:
        base=t.args.out/str(seed)
        with np.load(base/"split.npz") as v:ids=v["ids"]
        xx=x[ids,:t.STEPS]
        model=t.Physical()
        model.load_state_dict(torch.load(base/"direct.pt",weights_only=True))
        codes=t.label_codes(y[ids].numpy(),seed)
        with torch.no_grad():
            first=model.core.cells[0]
            state=first.step(xx[:,0],first.initial_state(len(xx)))
            results[seed]=dict(first=project(xx[:,0].numpy(),np.arctanh(codes[0])),
                               second_given_edited_first=project(state.log_boundary.numpy(),np.arctanh(codes[1])))
    (t.args.out/"TARGET_GEOMETRY.json").write_text(json.dumps(results,indent=2)+"\n")

if __name__=="__main__":main()
