"""Check nine train/development-only selections and publish one arm-complete seal."""
import json
import hashlib
from pathlib import Path
import numpy as np
from net import MODES
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
WORK=HERE/'working'
SEEDS=(17,41,73)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())

def main():
    from weights import tensor_signature
    import torch
    a={}
    for seed in SEEDS:
        same=[];schedule=[]
        for mode in MODES:
            name=f'{mode}-{seed}';loc=WORK/name;r=read(loc/'seal.json')
            assert r['arm']==mode and r['seed']==seed and r['steps']==256 and r['batch']==32 and r['threads']==1
            assert r['code']=={k:sha(HERE/k) for k in ('PROTOCOL.md','net.py','train.py')}
            assert r['base_code']=={k:sha(ROOT/k) for k in ('model.py','fit.py','quotes.json')}
            assert r['input_sha']==sha(ROOT/'working/train_dev.npz')
            assert [v['step'] for v in r['curves']]==[64,128,256]
            chosen=max(r['curves'],key=lambda v:v['dev']['mean'][1]);assert chosen['step']==r['selected']
            assert chosen['sha']==sha(loc/'selected.pt')==r['selected_sha']
            assert all(np.isfinite(v['mean_train_loss']) for v in r['curves'])
            assert all(v['count']==r['trainable_parameters'] for v in r['gradient'].values())
            assert all(np.isfinite(v) for g in r['gradient'].values() for v in g['physics'].values() if v is not None)
            if mode=='no_put':
                assert all(v is None for g in r['gradient'].values() for key,v in g['physics'].items() if key.endswith('gain_put'))
            r['selected_tensor_sha256']=tensor_signature(torch.load(loc/'selected.pt',weights_only=True,map_location='cpu'))
            same.append(r['initial_sha']);schedule.append(r['training_schedule_sha']);a[name]=r
        assert len(set(same))==len(set(schedule))==1
        if seed==17:assert schedule[0]=='7b80794abd5f74cbf622b22a7f5f7ea47cccdb5929ded06c7c31c6fb8a26b0d0'
    t=HERE/'training-seal.tmp'
    t.write_text(json.dumps({'selections':a,'scope':'No held data read by train or pre-scoring selection',
                     'source_sha256':{k:sha(HERE/k) for k in ('PROTOCOL.md','net.py','train.py','seal.py','weights.py')}},indent=2,allow_nan=False)+'\n')
    t.replace(HERE/'training-seal.json')
if __name__=='__main__':main()
