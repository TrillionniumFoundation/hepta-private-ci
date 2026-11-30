"""Fit every registered head on original training pairs and seal before external evaluation."""
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np
import torch
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent;sys.path.insert(0,str(ROOT))
from model import Pair
from save_models import load_model
from binding import digest
from heads import DirectPair,fit_pair,front,token_frequencies

SEEDS=(17,41,73)
def acquire_model(arm,seed,origin):
    if origin=='bp':return load_model(ROOT/'checkpoints.pt',arm,seed)
    torch.manual_seed(seed);return Pair(arm,2048,json.loads((ROOT/'quotes.json').read_text())).eval()

def main():
    torch.set_num_threads(1);work=ROOT/'working';dest=work/'direct_heads';dest.mkdir(exist_ok=True)
    data=np.load(work/'train_dev.npz')
    if len(data['images'])!=2304 or data['owners'].max()!=2303:raise ValueError('unexpected training file')
    owners=data['owners'];mask=owners<2048;owners=owners[mask];images=torch.from_numpy(data['images'][:2048]);text=torch.tensor(data['captions'][mask].astype('int64'))
    ref=json.loads((work/'train_dev_binding.json').read_text());assert digest(work/'train_dev.npz')==ref['train_dev_sha256']
    details={}
    def save(key,w,prep,fit,total):
        out=dest/(key+'.npz');np.savez_compressed(out,**w)
        details[key]=dict(header_sha256=digest(out),preparation_seconds=prep,linear_fit_seconds=fit,
                          creation_through_fit_seconds=total,correlations=w['s'].tolist())
    t=time.perf_counter();a=images.reshape(2048,-1).numpy();b=token_frequencies(text.numpy(),2048);mid=time.perf_counter();w=fit_pair(a,b,owners);fit=time.perf_counter()
    raw=DirectPair(w);torch.save(raw.state_dict(),dest/'raw.pt')
    save('raw',w,mid-t,fit-mid,fit-t);details['raw']['deployed_parameters']=sum(x.numel() for x in raw.parameters());details['raw']['deployed_sha256']=digest(dest/'raw.pt');del a,b,raw
    for seed in SEEDS:
        for arm in ('price','transformer'):
            for origin in ('random','bp'):
                t=time.perf_counter();m=acquire_model(arm,seed,origin)
                a=front(m.img,images);b=front(m.txt,text);mid=time.perf_counter()
                w=fit_pair(a,b,owners);fit=time.perf_counter();save(f'{arm}-{origin}-{seed}',w,mid-t,fit-mid,fit-t)
    output=dict(train_source_sha256=ref['train_dev_sha256'],weights_bank_sha256=digest(ROOT/'checkpoints.pt'),code={k:digest(HERE/k) for k in ('heads.py','fit_only.py')},rows=details)
    tmp=HERE/'head_seal.tmp';tmp.write_text(json.dumps(output,indent=2,allow_nan=False)+'\n');tmp.replace(HERE/'head_seal.json')

if __name__=='__main__':main()
