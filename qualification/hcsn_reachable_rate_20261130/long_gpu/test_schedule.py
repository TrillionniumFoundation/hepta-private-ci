"""CPU-only structural checks using the independent archived model definitions."""
import argparse
import importlib.util
import json
from pathlib import Path
import numpy as np
import curve
import torch

def run(reference):
    spec=importlib.util.spec_from_file_location('reference',reference)
    archive=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(archive)
    out={}
    for seed in curve.SEEDS:
        seen=set()
        for epoch in range(5):
            photos=set()
            for i in range(250):
                a,b,c=curve.schedule(seed,epoch*250+i)
                assert np.array_equal(b,c) and np.array_equal(a,b//5)
                assert not photos.intersection(a.tolist());photos.update(a.tolist())
                assert not seen.intersection(b.tolist());seen.update(b.tolist())
            assert len(photos)==6000
        assert len(seen)==30000
        models={}
        for arm in curve.ARMS:
            torch.manual_seed(seed)
            m=archive.ScaleNet(arm)
            models[arm]={'trainable':sum(p.numel() for p in m.parameters()),'init':curve.base.model_hash(m,'trainable')}
            assert models[arm]['trainable']==1000244
        assert models['full']['init']==models['noprice']['init']
        out[seed]={'five_epoch_distinct_triplets':len(seen),'models':models}
    return out

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('reference',type=Path);p.add_argument('out',type=Path);a=p.parse_args()
    a.out.write_text(json.dumps(run(a.reference),indent=2)+'\n')
