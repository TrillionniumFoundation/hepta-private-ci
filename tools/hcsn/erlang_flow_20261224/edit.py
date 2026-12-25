"""Label-only rank-one edits to the last shared hidden layer. No gradient tape."""
import argparse
import csv
import sys

import numpy as np
from scipy.optimize import linprog
import torch

from cell import BIAS, GAIN, advance, flow
from data import audio_bank, split
from study import Classifier, recurrent, write


def solve_boundary(b, ready, x0, logits, head, target, gap=.02):
    """Optimize the last-step margin with fixed output weights on a monotone box."""
    def output(x):
        return advance(b,ready,BIAS-GAIN*b-x)[0]

    base = output(x0)
    live = (x0 >= .1) & (x0 <= .9)
    if not live.any():
        return None
    floor = output(torch.full_like(x0,.9))-base
    ceil = output(torch.full_like(x0,.1))-base
    floor[~live] = 0
    ceil[~live] = 0
    others = np.delete(np.arange(10),target)
    diff = (6*(head[others]-head[target])).numpy()
    rhs = (logits[target]-logits[others]-gap).numpy()
    # Minimize max absolute movement. Freeze inactive coordinates at the old margin.
    n = len(x0)
    constraints = np.block([[diff,np.zeros((9,1))],
                            [np.eye(n),-np.ones((n,1))],
                            [-np.eye(n),-np.ones((n,1))]])
    opt = linprog(np.r_[np.zeros(n),1.],A_ub=constraints,b_ub=np.r_[rhs,np.zeros(2*n)],
                  bounds=list(zip(floor.tolist(),ceil.tolist()))+[(0.,None)],method="highs")
    if opt.status == 2:
        return None
    if not opt.success:
        raise ArithmeticError(opt.message)
    want = base+torch.from_numpy(opt.x[:n])
    lo,hi = torch.full_like(x0,.1),torch.full_like(x0,.9)
    for _ in range(46):
        center = (lo+hi)/2
        higher = output(center)>want
        lo,hi = torch.where(higher,center,lo),torch.where(higher,hi,center)
    x1 = torch.where(live,(lo+hi)/2,x0)
    if (output(x1)-want).abs().max() > 2.e-7:
        raise ArithmeticError("boundary equation did not close")
    return x0-x1


def rank_write(keys, last, change, metric=None):
    # Delete row-space components. Rank exhaustion is a real infeasibility result.
    _,s,vh = torch.linalg.svd(keys, full_matrices=True)
    null = vh[int((s>s[0]*1.e-12).sum()):].T
    reduced = null.T @ last
    if reduced.norm() < 1.e-9*last.norm():
        return None
    if metric is not None:
        reduced = torch.linalg.solve(null.T @ metric @ null, reduced)
    p = null @ reduced
    delta = torch.outer(change,p/(last@p))
    if (keys@delta.T).abs().max()>1.e-7:
        raise ArithmeticError("protected drives changed")
    return delta


@torch.no_grad()
def experiment(task, fold, audio, weighted=False):
    parts = split(task,fold,audio)
    model = Classifier(parts[0][0].shape[-1],"dual")
    write(model,*parts[0])
    model.double()
    layer = model.layers[-1]
    original = torch.column_stack((layer.weight,layer.bias)).clone()
    valid, labels = parts[1]
    anchors = parts[0][0][:3].double()
    xv = valid.double()
    test = parts[-1][0].double()
    logits = model(xv)
    previous = model(test)
    protected = model(anchors)
    def inputs(data):
        h = recurrent(model.layers[0](data.transpose(0,1)),"dual")
        return torch.cat((h,torch.ones_like(h[...,:1])),dim=-1)
    anchor_keys = inputs(anchors)
    metric = None
    if weighted:
        keys = inputs(parts[0][0].double()).flatten(0,1)
        metric = keys.T@keys/len(keys)
        metric.diagonal().add_(.001)
    # First ten validation errors in recorded order, before any attempts.
    indices = (logits.argmax(1)!=labels).nonzero().flatten()[:10]
    for i in indices.tolist():
        x = inputs(xv[i:i+1])[:,0]
        u = x@original.T
        b,r = flow(u[:-1])[1]
        target = int(labels[i])
        change = solve_boundary(b,r,BIAS-GAIN*b-u[-1],logits[i],model.head.weight[:,-len(b):],target)
        for count in range(4):
            row = dict(task=task,fold=fold,row=i,anchors=count,status="unreachable",
                       norm=None,margin=None,protected_error=None,test_flips=None,n=len(test),
                       guard_accept=False)
            if change is not None:
                keys = torch.cat((x[:-1],anchor_keys[:,:count].flatten(0,1)))
                delta = rank_write(keys,x[-1],change,metric)
                row["status"] = "exhausted"
                if delta is not None:
                    try:
                        layer.weight.copy_(original[:,:-1]+delta[:,:-1])
                        layer.bias.copy_(original[:,-1]+delta[:,-1])
                        pred = model(xv)
                        scores = pred[i].clone()
                        y = scores[target].item()
                        scores[target] = -torch.inf
                        margin = y-scores.max().item()
                        protected_error = float((model(anchors[:count])-protected[:count]).abs().max()) if count else 0.
                        assert margin >= .01999 and protected_error < 1e-6
                        # Decide using other validation inputs only, before observing test effects.
                        guard = pred.argmax(1) != logits.argmax(1)
                        guard[i] = False
                        accept = float(guard.double().sum()) <= .02*(len(guard)-1)
                        drift = int((model(test).argmax(1)!=previous.argmax(1)).sum())
                        row.update(status="edited",norm=float(delta.norm()),margin=margin,
                                   protected_error=protected_error,test_flips=drift,guard_accept=accept)
                    finally:
                        layer.weight.copy_(original[:,:-1])
                        layer.bias.copy_(original[:,-1])
                    if not torch.equal(logits,model(xv)):
                        raise ArithmeticError("rollback failed")
            yield row


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("fsdd")
    parser.add_argument("--weighted",action="store_true")
    args = parser.parse_args()
    torch.set_num_threads(1)
    bank = audio_bank(args.fsdd)
    writer = None
    for task in ("digits","pen","audio"):
        for fold in range(6):
            for row in experiment(task,fold,bank,args.weighted):
                if writer is None:
                    writer = csv.DictWriter(sys.stdout,list(row),lineterminator="\n")
                    writer.writeheader()
                writer.writerow(row)
