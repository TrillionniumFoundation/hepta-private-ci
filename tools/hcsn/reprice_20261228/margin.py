"""Counterfactual arithmetic at the first discrepancy only. No new choices are selected."""
from argparse import ArgumentParser
import json
from pathlib import Path
import numpy as np

from .run import ROOT,SEEDS,encode
from .environment import need,cohort,DEN
from .physical import FullWidth,dispatch,sha
from .policy import Changes,deltas
from .envelope import replay
from ..renewal_evidence_20261228.program import encode as features


def result(models):
    c = cohort(*SEEDS["heldout"])
    trace = (ROOT/"heldout_moves.json").read_bytes()
    data = json.loads((ROOT/"heldout.json").read_bytes())
    need(sha(trace)==data["actions"],"panel")
    cases = json.loads(trace)
    a,b = [np.array([list(r) for r in cases[k]],dtype="i1") for k in ("physical","external")]
    differences = np.argwhere(a!=b)
    need(len(differences)==1,"single disagreement required")
    i,t = map(int,differences[0])
    need(a[i,t]==0 and b[i,t]>0 and np.array_equal(a[:,:t],b[:,:t]),"common prefix")
    j = int(b[i,t])-1
    with FullWidth(models/"0.1B") as model:
        model.initialize()
        state = None
        belief = Changes(len(a))
        for s in range(t+1):
            frame = c.frame(s,a[:,:s])
            obs,fee,legal,lag,discount = frame
            q = belief.predict(obs,lag)
            x = features(obs[:,None],abs(obs[:,None]),fee[:,None],legal[:,None])
            h,roles,state = model.forward(x,state)
        recipe = deltas(q,fee,discount)
        scores = {k:v[:,0] for k,v in roles.items()}
        ext = dispatch(scores,recipe)
        head = np.stack([np.column_stack(model.pair("heads."+k)) for k in ("CTRL","ACT","PRED")])
        layer = np.broadcast_to(head[:2], (len(a),2,4,1025)).copy()
        layer[...,:-1] += recipe[:,None,:,0,None]*head[None,None,2,:,:-1]
        layer[...,-1] += recipe[:,None,:,1]
        need(sha(layer.tobytes())==data["arms"]["physical"]["material"]["tick_digests"][t],
             "recorded HIA layer")
        pred = np.einsum("brkd,bd->brk",layer[...,:-1],h[:,0])+layer[...,-1]
        for scores2,expected in [(pred[:,1],a[:,t]),(ext,b[:,t])]:
            chosen = np.argmax(np.column_stack([np.zeros(len(a)),np.where(legal,scores2,-np.inf)]),axis=1)
            need(np.array_equal(expected,chosen),"reproduced decisions")
        x64 = np.r_[h[i,0].astype(float),1.]
        act64 = head[1,j].astype(float)@x64
        pred64 = head[2,j].astype(float)@x64
        ext64 = act64+recipe[i,j,0].item()*(pred64-.5)+recipe[i,j,1].item()
        physical64 = layer[i,1,j].astype(float)@x64
        benefit = discount[i,j]*int(c.success[i,t,j])-fee[i,j]
        need(int(-benefit*DEN)==data["paired"]["external"]["sum_units"],"sole event")
        enclosure = replay(x64,layer[i,1,j],head[:,j],recipe[i,j])
        return dict(world=i,tick=t,channel=j+1,lag=int(lag[i,j]),discount=float(discount[i,j]),
                    enclosure=enclosure,
                    charged=float(fee[i,j]),external_payoff=float(benefit),external_hit=int(c.success[i,t,j]),
                    physical_f32=float(pred[i,1,j]),external_f32=float(ext[i,j]),
                    physical_f64=float(physical64),external_f64=float(ext64),
                    change_point=float(q[i,j]),original_pred=float(scores["PRED"][i,j]),
                    directions=recipe[i,j].tolist(),shared_state=sha(h[i,0].tobytes()))


if __name__=="__main__":
    p = ArgumentParser()
    p.add_argument("models",type=Path)
    print(encode(result(p.parse_args().models)).decode(),end="")
