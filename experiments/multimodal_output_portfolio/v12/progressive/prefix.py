"""Compile layered media with a separate constraint for every possible exit."""
import json
from hashlib import sha256

import numpy as np
from scipy.optimize import milp, Bounds, LinearConstraint
from scipy.sparse import csr_matrix

from experiment import ROOT, Portfolio, train, measure, torch, qualities
from plan import PROB, Decoder

MARGIN = .12


def reconstruction(m, digit, stage):
    low = -1 if m==1 else 0
    return low + (1-low)*digit.astype(float)/(4**(stage+1)-1)


def compile_head(m, centers, margin, reference=None):
    words = np.arange(64)
    levels = np.stack([reconstruction(m, words >> n, j) for j,n in enumerate((4,2,0))],1)
    record = []
    digest = []
    for i,target in enumerate(centers):
        width = len(target)
        cost = np.sum((target[:,None,None]-levels[None])**2, axis=2).reshape(width,4,16)
        alternatives = 16*np.arange(4)+cost.argmin(2)
        c = cost.min(2)
        unconstrained = c.argmin(1)
        best = unconstrained
        if m and margin:
            # With each position j and coarse symbol l represented by a binary
            # variable, the difference of two squared errors is affine.
            options = levels[alternatives]  # position, option, exit
            arrays, limits = [], []
            for anchors in ([centers] if reference is None else [centers, reference]):
                d = np.delete(anchors,i,axis=0) - anchors[i]
                diff = options-anchors[i][:,None,None]
                arrays.append(np.einsum('sj,jlt->stjl',d,diff).reshape(-1,width*4))
                limits.append(np.repeat(.5*(1-margin)*(d*d).sum(1),3))
            A,b = np.vstack(arrays),np.concatenate(limits)
            matrix = np.eye(4)[unconstrained].reshape(-1)
            if (A@matrix > b+1e-12).any():
                single = np.repeat(np.eye(width),4,axis=1)
                constraints = [LinearConstraint(csr_matrix(single),1,1),
                               LinearConstraint(csr_matrix(A),-np.inf,b)]
                fit = milp(c.ravel(),integrality=1,bounds=Bounds(0,1),constraints=constraints,
                           options={"mip_rel_gap":0., "time_limit":30.})
                if not fit.success:
                    raise ArithmeticError((m,i,fit.message))
                best = fit.x.reshape(width,4).argmax(1)
                if (A@np.eye(4)[best].reshape(-1)>b+1e-7).any():
                    raise ArithmeticError("infeasible integer solution")
                digest.append([i,int((unconstrained!=best).sum()),float(fit.mip_gap)])
        record.append(alternatives[np.arange(width),best])
    return np.array(record,dtype=np.uint8),digest


class Prefix(Decoder):
    def __init__(self, tables, margin, reference=None):
        self.layers = []
        self.info = []
        for m,t in enumerate(tables):
            key, info = compile_head(m, Decoder.finish(m,t),margin, None if reference is None else reference[m])
            self.layers.append(tuple((key>>n)&3 for n in (4,2,0)))
            self.info.append(dict(repaired=info,sha256=sha256(key.tobytes()).hexdigest()))

    def update(self, m, code, level, prev=None):
        digit = self.layers[m][level][code].astype(int)
        if level:
            low = -1 if m==1 else 0
            digit += 4*np.rint((prev-low)*(4**level-1)/(1-low)).astype(int)
        return reconstruction(m,digit,level)


def verify(tiers, targets):
    decoded = qualities(tiers,targets)[-1]
    return dict(all_exits=int((decoded==np.arange(64)).all((0,1)).sum()),
                by_head=[[int((decoded[m,j*3**(3-m)]==np.arange(64)).sum())
                          for j in range(3)] for m in range(4)])


@torch.no_grad()
def run():
    torch.set_num_threads(1)
    model = Portfolio(ROOT.parent/"joint/checkpoint.json")
    raw = [t.double().numpy() for t in model.tables]
    templates = [x.double().numpy() for x in train.dictionary("cpu")[1]]
    centers = [Decoder.finish(m,t) for m,t in enumerate(raw)]
    report = {}
    for name,margin in [("unconstrained",0),("constrained",MARGIN)]:
        decoder = Prefix(raw,margin)
        tiers = list(decoder.tiers())
        report[name] = r = dict(compile=decoder.info,fitted=verify(tiers,centers),
                                external=verify(tiers,templates))
        print(name,r["fitted"],r["external"],flush=True)
        for i,k in enumerate(("seen","heldout")):
            x,y = train.dataset(2048,47492412+i,bool(i),"cpu")
            p = model.net(x,model.tables).double().softmax(1).numpy()
            truth = y[0].reshape(-1,4,8).argmax(-1)[:,:3].numpy() @ [16,4,1]
            r[k] = measure(p,truth,raw,templates,PROB,decoder)
    return report


if __name__ == "__main__":
    (ROOT/"prefix_results.json").write_text(json.dumps(run(),indent=2,allow_nan=False)+"\n")
