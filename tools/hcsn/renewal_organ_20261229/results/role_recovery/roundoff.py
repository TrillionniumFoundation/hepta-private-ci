"""Check the hypotheses for the one-Q28 post-bias bound."""
from pathlib import Path
import argparse,json,hashlib
import numpy as np

def need(ok,msg):
    if not ok: raise ValueError(msg)

def bounds(folder,profiles):
    with np.load(folder/'0.1B.npz',allow_pickle=False) as z:
        keys=['input_projection.bias']+[f'blocks.{i}.out.bias' for i in range(23)]
        need(all(np.count_nonzero(z[k])==0 for k in keys),'nonzero body biases')
    with np.load(folder/'stable_clock.npz',allow_pickle=False) as z:
        bias=z['bias'].astype(float)
        wt=z['time_rows']
        hashes={k:hashlib.sha256(z[k].tobytes()).hexdigest() for k in z.files}
    peak=0.
    delta=0.
    for record in profiles.values():
        for k,h in record['array_hashes'].items():
            if k not in ('source','time_rows','bias'):
                need(hashes[k]==h,'other array difference')
        b=np.tile(np.asarray(record['bias64'],dtype='<u4'),16).view('<f4')
        need(hashlib.sha256(b.tobytes()).hexdigest()==record['array_hashes']['bias'],'bias')
        alt=wt.copy()
        for i,v in record['time_deltas']:
            alt.view('<u4').flat[i]=v
        need(hashlib.sha256(alt.tobytes()).hexdigest()==record['array_hashes']['time_rows'],'time')
        need(np.array_equal(np.rint(wt.astype(float)*2**24),np.rint(alt.astype(float)*2**24)),'Q24')
        peak=max(peak,float(np.max(np.abs(b))))
        delta=max(delta,float(np.max(np.abs(b-bias))))
    need(peak<512 and delta<1.514e-9,'observed domain')
    pre_grid=.21*1.514e-9+2*2**-36
    need(24**-.5<.21 and 2**14+23*106<2**15 and pre_grid<2**-28,'roundoff')
    return dict(variants=len(profiles),zero_bias_arrays=len(keys),max_abs_bias=peak,
                max_abs_bias_delta=delta,pre_grid_absolute_bound=pre_grid,
                max_difference_in_q28_steps=1,same_q24_time=True)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('profiles',type=Path)
    args=p.parse_args()
    print(json.dumps(bounds(args.folder,json.loads(args.profiles.read_text())),indent=1,sort_keys=True))
