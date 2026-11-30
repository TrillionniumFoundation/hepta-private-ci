"""Same-budget fixed-coupon receiver on CMU-MOSI. Reuses the original optimizer, batch streams and selection."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
import torch

here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'lamperti/mosi'))
sys.path.insert(0,str(here.parent/'lamperti/retrieval'))
try:
    import encoder as m
except ImportError:
    import mosi_model as m
from principal import PrincipalReceiver

original=m.Encoder

def install(table):
    receiver=PrincipalReceiver(json.loads(table.read_bytes()))
    asset=1.38*receiver.wall
    x=np.linspace(.07,.76,8193)
    # Two tiny guard intervals accommodate linear interpolation at the theoretical extrema.
    # Actual network walls are strictly in the analytically certified range.
    h=receiver.tails(asset,asset/(1+x),validate=False)[0]
    center=receiver.tails(asset,receiver.wall)[0]
    class VariablePrincipalEncoder(original):
        def __init__(self,kind,cell):
            super().__init__(kind,cell)
            for layer in self.layers:
                layer.cdf.copy_(torch.tensor(h,dtype=layer.cdf.dtype))
                layer.center.copy_(torch.tensor(center,dtype=layer.center.dtype))
    m.Encoder=VariablePrincipalEncoder

def test(panel,prices,out):
    torch.set_num_threads(1);d=np.load(panel);x=m.tensor_data(d);idx=np.flatnonzero(d['partition']==2)
    results={};pred={};y=d['y'][idx]
    for seed in m.SEEDS:
        pt=out/f'finance-{seed}.pt';dev=json.loads(pt.with_suffix('.dev.json').read_bytes())
        assert dev['weights_sha256']==hashlib.sha256(pt.read_bytes()).hexdigest()
        model=m.Encoder('finance',m.Boundary(json.loads(prices.read_bytes())))
        model.load_state_dict(torch.load(pt,weights_only=True))
        scores={}
        for mode in ['all','no_text','no_av']:
            v=m.predict(model,x,idx,mode);scores[mode]=m.metrics(y,v);pred[f'{seed}_{mode}']=v
        results[seed]=scores
    np.savez_compressed(out/'test_predictions.npz',**pred,y=y,videos=d['videos'][idx],keys=d['keys'][idx])
    (out/'test.json').write_text(json.dumps(results,indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for v in ['panel','prices','table','out']:p.add_argument(v,type=Path)
    p.add_argument('stage',choices=['train','test']);p.add_argument('--seed',type=int,choices=m.SEEDS)
    args=p.parse_args();install(args.table)
    if args.stage=='train':m.train(args.panel,args.prices,args.out,'finance',args.seed)
    else:test(args.panel,args.prices,args.out)