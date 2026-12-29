"""Development-only coarse grid. Equal file weighting over all 320 targets per window."""
from pathlib import Path
import argparse
import json
import numpy as np
from hia import State,load
from crosslex import sources

VALUES=np.array([0,.2,.4,.6,.7,.75,.8,.85,.9,.92,.94,.96,.97,.98,.99,.995,1.])


def search(folder,model):
    grouped=[[] for _ in range(4)]
    for _,blocks in sources(folder):
        local=[[] for _ in grouped]
        for b in blocks:
            state=State(b[:64],model)
            state.observe(b[64])
            for y in b[65:]:
                query=state.query(initial=True)
                pred=query.probability(y)
                group=0 if query.numeric is not None else 1 if query.alpha==.38 else 2 if query.direct.max()>.90 else 3
                local[group].append((pred[1],.65*pred[3]+.35*pred[4]))
                state.observe(y)
        for group,x in enumerate(local):
            a=np.asarray(x).reshape(-1,2)
            probs=a[:,0,None]*VALUES+a[:,1,None]*(1-VALUES)
            grouped[group].append((len(a),-np.log(probs).sum(0)/(len(blocks)*320)))
    loss=np.stack([np.mean([y for n,y in group],axis=0) for group in grouped])
    best=loss.argmin(1)
    return dict(category=['decimal','short','high_confidence','other'],source='existing development only',
                grid=VALUES.tolist(),counts=[sum(n for n,y in g) for g in grouped],
                weighted_contribution=loss.tolist(),structural_weights=VALUES[best].tolist(),
                best_joint=float(np.min(loss,axis=1).sum()))


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('dev',type=Path)
    print(json.dumps(search(ap.parse_args().dev,load()[0]),indent=2))
