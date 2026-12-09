"""Independently verify all deployed head changes and estimate paired uncertainty."""
import json
from pathlib import Path
import sys

import numpy as np
import torch
from review_native import cells,distances
from review_deployment import decode,read,sha


def main(t,retained,out):
    d=t/'joint-head-control-v1/native-gain-deployment-v1';source=read(d/'RESULT.json')
    manifest=read(d/'ORIGINALS.json');assert sha(d/'ORIGINALS.json')==source['raw_manifest']
    assert set(manifest)=={str(p.relative_to(d)) for p in (d/'paths').rglob('*') if p.is_file()}
    for name,(b,digest) in manifest.items():assert ((d/name).stat().st_size,sha(d/name))==(b,digest)
    delta=torch.load(d/'TRAINED_HEAD.pt',weights_only=True,map_location='cpu')
    checkpoint=torch.load(retained/'qualification/slot-00/FINAL.pt',weights_only=True,map_location='cpu')['model']
    assert set(delta['parameters'])=={'emissions.text.weight','emissions.text.bias'}
    for name,new in delta['parameters'].items():assert torch.equal(new,2*checkpoint[name])
    target=decode(retained/'original-data/qualification/templates/config-000/media')
    n=128;rng=np.random.default_rng(0x604)
    M=np.concatenate([np.ones((1,n),dtype=int),rng.multinomial(n,np.ones(n)/n,size=2000)])
    traces={};observed={};results={}
    for arm in ['trained','original']:
        traces[arm]=[];observed[arm]=[]
        for j in range(n):
            p=d/'paths'/f'seed-{j:03d}'/arm
            r=read(p/'PATH.json');x=decode(p/'media')
            with np.load(p/'OBSERVATION.npz') as q:assert all(np.array_equal(q[k],v) for k,v in x.items())
            traces[arm].append(r);observed[arm].append(x)
        gram,kt=distances(observed[arm],target);vals=cells(traces[arm],gram,kt,M)
        gold=source['result'][arm]
        assert max(abs(vals[0][0]-gold['U_plugin']),abs(vals[1][0]-gold['R_unbiased']))<3e-13
        results[arm]=vals
    changed=0
    for l,r,a,b in zip(traces['trained'],traces['original'],observed['trained'],observed['original']):
        assert l['owned_streams']==r['owned_streams'] and l['history_word']==r['history_word']
        assert all(np.array_equal(a[k],b[k]) for k in ('image','audio','video'))
        changed+=int(not np.array_equal(a['text'],b['text']))
    assert changed==source['changed_text_deliveries']
    report={'changed_text':changed,'all_raw_files':len(manifest),'all_physical':1024,'source_sha256':sha(d/'RESULT.json'),
            'trained_parameter_scalars':sum(x.numel() for x in delta['parameters'].values()),'paired_new_seeds':n}
    for name,x,y in zip(('U','unbiased_R','V_R'),results['trained'],results['original']):
        v=x-y;report[name]={'trained_minus_original':float(v[0]),'descriptive_paired_percentiles':np.quantile(v[1:],[.025,.975]).tolist()}
    out.write_text(json.dumps(report,indent=2)+'\n');print(report,flush=True)


if __name__=='__main__':main(*(Path(x) for x in sys.argv[1:]))
