"""Frozen two-cohort transfer, targeted pricing ablation and fixed-feature controls."""
import argparse
import json
from pathlib import Path
import time

import torch
from fit import fit, RIDGE


def raw_controls(x,y,held,target):
    flat=x.flatten(1); xt=held.flatten(1); n=len(x)
    design=torch.cat([flat.new_ones(n,1),flat],1)
    gram=design.T@design/n
    gram.diagonal()[1:]+=RIDGE
    weights=torch.linalg.solve(gram,design.T@y/n)
    scores=xt@weights[1:]+weights[0]
    distances=torch.cdist(xt,flat)
    return dict(ridge_accuracy=(scores.argmax(1)==target).double().mean().item(),
                ridge_nll=torch.nn.functional.cross_entropy(scores,target).item(),
                euclidean_1nn_accuracy=(y[distances.argmin(1)].argmax(1)==target).double().mean().item())


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('fixture',type=Path); ap.add_argument('output',type=Path)
    args=ap.parse_args(); data=json.loads(args.fixture.read_text()); torch.set_num_threads(1); torch.set_default_dtype(torch.float64)
    result=dict(provenance=data['provenance'],rows=[],raw={},samples={}); start=time.perf_counter()
    for name,corpus in data['corpora'].items():
        k=len(corpus['classes']); x=torch.tensor(corpus['train']['x']); xt=torch.tensor(corpus['test']['x']); y=torch.tensor(corpus['train']['y']); yt=torch.tensor(corpus['test']['y'])
        target=torch.nn.functional.one_hot(y,k).double(); held_target=torch.nn.functional.one_hot(yt,k).double()
        result['raw'][name]=raw_controls(x,target,xt,yt); result['samples'][name]=[len(x),len(xt),k]
        for width in (1,8):
            for arm in (data['features'] if name in data['provenance'] else ('noFeedback','walsh')):
                f=torch.tensor(data['features'][arm],dtype=x.dtype)
                row=fit(x,y,target,xt,held_target,width,f);row.update(corpus=name,width=width,arm=arm);result['rows'].append(row)
                result['seconds']=time.perf_counter()-start;args.output.write_text(json.dumps(result,indent=2)+'\n')
                print(name,width,arm,round(row['refined']['accuracy'],4),flush=True)
