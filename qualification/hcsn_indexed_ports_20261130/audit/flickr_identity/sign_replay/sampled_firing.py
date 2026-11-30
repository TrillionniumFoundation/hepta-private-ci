"""Sampling error and event counts for conditionally independent reset-spike observations."""
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np


TRIALS=(1,8,64,512,4096,32768)
REPETITIONS=32
SEED=81306111


def compute(root,frames,captions,output):
    stage=root/'sign-replay-81306'
    work=stage/'physical-radial'
    sys.path.insert(0,str(root))
    sys.path.insert(0,str(work))
    import paired
    from radial_wall import RadialBoundaryPort

    seal=hashlib.sha256((work/'selection.json').read_bytes()).hexdigest()
    sel=json.loads((work/'selection.json').read_bytes())
    held=json.loads((work/'test.json').read_bytes())
    assert held['seal']==seal
    width=sel['choices']['finance']['selected_width']
    scale=sel['choices']['finance']['selected_scale']
    assert width==4 and scale==.5
    table=json.loads((root/'price_table.json').read_bytes())
    p=RadialBoundaryPort(paired.Boundary(table),table)
    im=np.load(frames)['image'].reshape(8000,-1).astype('f8')
    tu=paired.lexical(root/'names.txt',captions)
    x,y,_=paired.cca(im,tu)
    signs=json.loads((stage/'system/coordinates.json').read_bytes())['left_singular']['sign']
    z=np.concatenate([paired.center(x,6000)[7000:],paired.center(y,30000)[35000:]])*signs
    wall=p.transmit(p.activation(z,'finance',scale,width),width)
    probability=p.hit(p.receiver_asset/wall-1)
    decoded=(probability-.5)*(4*np.sqrt(width))
    base,per=paired.ranks(decoded[:1000],decoded[1000:])
    assert abs(base['5']['mean']-held['results']['finance_float64']['metrics']['5']['mean'])<1e-12
    by={'reference':per}
    rows={}
    for k in TRIALS:
        start=time.monotonic()
        error=[]; totals=[]; r5=[]; raw=[]
        mean_var=float(np.mean(probability*(1-probability)))
        for rep in range(REPETITIONS):
            rng=np.random.default_rng([SEED,k,rep])
            counts=rng.binomial(k,probability)
            est=counts/k
            data=(est-.5)*(4*np.sqrt(width))
            metrics,a=paired.ranks(data[:1000],data[1000:])
            r5.append(metrics['5']['mean'])
            error.append(float(np.mean((probability-est)**2)))
            totals.append(int(counts.sum()))
            raw.append(a)
        by[str(k)]=np.mean(raw,axis=0)
        per_repeat=np.array(r5)
        diff=by[str(k)][:,1]-per[:,1]
        boot=np.random.default_rng(81306).integers(0,1000,(5000,1000))
        rows[str(k)]=dict(repetitions=REPETITIONS,r5_by_repeat=r5,mean_r5=float(per_repeat.mean()),
                          repeat_sd=float(per_repeat.std(ddof=1)),mc_mean_standard_error=float(per_repeat.std(ddof=1)/np.sqrt(REPETITIONS)),
                          mean_delta_from_analytic=float(diff.mean()),
                          paired_image_95_delta_vs_analytic=np.quantile(diff[boot].mean(axis=1),[.025,.975]).tolist(),
                          mse_by_repeat=error,mean_mse=float(np.mean(error)),analytical_mse=mean_var/k,
                          expected_spikes_per_embedding=float(probability.sum(axis=1).mean()*k),
                          spikes_per_repeat=totals,mean_observed_spikes_per_embedding=float(np.mean(totals)/len(z)),
                          dense_binary_slots_per_embedding=32*k,packed_count_bits_per_embedding=32*int(np.ceil(np.log2(k+1))),
                          evaluation_seconds=time.monotonic()-start)
        print(k,rows[str(k)]['mean_r5'],rows[str(k)]['mean_mse'],flush=True)
    np.savez_compressed(output.with_suffix('.npz'),**by)
    report=dict(seed_family=SEED,selection_sha256=seal,observations=list(probability.shape),
                conditional_mean=float(probability.mean()),probability_range=[float(probability.min()),float(probability.max())],
                analytic_r5=base['5']['mean'],imagewise_means_sha256=hashlib.sha256(output.with_suffix('.npz').read_bytes()).hexdigest(),
                rows=rows)
    with output.open('x') as fh:json.dump(report,fh,sort_keys=True,indent=2);fh.write('\n')


if __name__=='__main__':compute(*(Path(x) for x in sys.argv[1:]))
