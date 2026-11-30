"""Update only the nonlinear encoder by BP, resolving its optimal head at each step."""
import hashlib
import json
import time
from pathlib import Path
import numpy as np
from sklearn.datasets import load_digits
from threadpoolctl import threadpool_limits

from boundary_digits import EDIT_RIDGE, PARENT_RIDGE, SEEDS, WIDTH, accuracy, parameters, ridge, sequence, split
from joint_boundary_bp import CHECKPOINTS, ENCODER_PENALTY, LRS, backward, encoder, std_features


def split_experiment(images, labels, seed):
    rng = np.random.default_rng(seed)
    g = split(labels, seed)
    w0 = [*parameters(rng,8,WIDTH)[:2],*parameters(rng,2*WIDTH,WIDTH)[:2]]
    fit = sequence(images[g["old_fit"]])
    raw = encoder(fit,w0)[0]
    mean, sd = raw.mean(0), np.maximum(raw.std(0),0.05)
    z0 = std_features(raw,mean,sd)
    parent = ridge(z0,np.eye(10)[labels[g["old_fit"]]],PARENT_RIDGE)
    anchor_ids = rng.choice(len(fit),150,replace=False)
    training = np.concatenate((sequence(images[g["edit"]],True),fit[anchor_ids]))
    target = np.vstack((np.eye(10)[labels[g["edit"]]], z0[anchor_ids]@parent))
    traces = {}

    def head(z):
        return parent + ridge(z, target-z@parent, EDIT_RIDGE/2)

    def scored(w,h,stage):
        base = g["old_"+stage]
        new = g["shift_"+stage]
        vs = np.concatenate((sequence(images[base]),sequence(images[new],True)))
        pred = std_features(encoder(vs,w)[0],mean,sd) @ h
        return [accuracy(pred[:len(base)],labels[base]),accuracy(pred[len(base):],labels[new])]

    def value(w):
        z = std_features(encoder(training,w)[0],mean,sd)
        h = head(z)
        return (np.sum((z@h-target)**2)/len(training)
                + EDIT_RIDGE*np.sum((h-parent)**2)/2
                + ENCODER_PENALTY*sum(np.sum((v-u)**2) for v,u in zip(w,w0))/2)

    start = time.perf_counter()
    z = std_features(encoder(training,w0)[0],mean,sd)
    h = head(z)
    init_s = time.perf_counter()-start
    best = (np.mean(scored(w0,h,"val")),0,None,w0,h,init_s)
    gradcheck = None
    for lr in LRS:
        w = [v.copy() for v in w0]
        m = [np.zeros_like(v) for v in w]
        v2 = [np.zeros_like(v) for v in w]
        elapsed = 0.
        for step in range(1,CHECKPOINTS[-1]+1):
            sw = time.perf_counter()
            raw,tape = encoder(training,w,True)
            z = std_features(raw,mean,sd)
            h = head(z)
            err = (z@h-target)/(len(training)/2)
            grad = backward(err@h[:-1].T/sd,tape)
            grad = [v+ENCODER_PENALTY*(u-u0) for v,u,u0 in zip(grad,w,w0)]
            if step == 1 and gradcheck is None:
                direction = [rng.normal(size=u.shape) for u in w]
                ana = sum(np.sum(du*dw) for du,dw in zip(direction,grad))
                # Shrink step if a piecewise-smooth channel would cross contact.
                err_grid = []
                for eps in (1e-6,1e-7,1e-8):
                    a = value([u+eps*du for u,du in zip(w,direction)])
                    b = value([u-eps*du for u,du in zip(w,direction)])
                    num = (a-b)/(2*eps)
                    err_grid.append(float(abs(num-ana)/max(abs(ana),abs(num),1e-10)))
                gradcheck = err_grid
                sw = time.perf_counter() # QA is outside trajectory timing.
            for i in range(len(w)):
                m[i] = 0.9*m[i]+0.1*grad[i]
                v2[i] = 0.999*v2[i]+0.001*grad[i]**2
                w[i] -= lr*(m[i]/(1-0.9**step))/(np.sqrt(v2[i]/(1-0.999**step))+1e-8)
            elapsed += time.perf_counter()-sw
            if step in CHECKPOINTS:
                sw = time.perf_counter()
                # Scoring after the encoder update needs the new analytically fitted head.
                hh = head(std_features(encoder(training,w)[0],mean,sd))
                fitted_s = time.perf_counter()-sw
                scores = scored(w,hh,"val")
                if np.mean(scores) > best[0]+1e-15:
                    best = (np.mean(scores),step,lr,[v.copy() for v in w],hh.copy(),elapsed+fitted_s)
        traces[str(lr)] = elapsed
    full_s = time.perf_counter()-start
    _,step,lr,w,h,selected_s = best
    res = {"seed":seed,"selected_step":step,"selected_lr":lr,"selected_s":selected_s,
           "search_s":full_s,"validation":scored(w,h,"val"),"test":scored(w,h,"test"),
           "gradient_relative_errors":gradcheck,"all_trajectory_s":traces}
    print(seed,step,res["test"],flush=True)
    return res


def main():
    digits = load_digits()
    with threadpool_limits(limits=1):
        rows = [split_experiment(digits.images,digits.target,seed) for seed in SEEDS]
    out = {"source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
           "mean_test":np.mean([r["test"] for r in rows],axis=0).tolist(),"rows":rows}
    Path("variable_projection_results.json").write_text(json.dumps(out,indent=2)+"\n")


if __name__ == "__main__":
    main()
