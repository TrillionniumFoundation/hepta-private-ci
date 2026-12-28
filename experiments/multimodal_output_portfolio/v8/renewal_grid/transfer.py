"""Cross the learned core with both inference clocks on four fixed noise streams."""
from pathlib import Path
import json
import sys

import compare as c
import finetune as ft

s=c.s
STREAMS=(ft.EXTRA,2115000,2216000,2317000)
CLOCKS=('end','timed')
FITS=('initial',*CLOCKS)


def run(entry,root,prefix,ancestor,weights,tuned,out):
    source=s.setup(entry,ancestor)
    metadata=c.archive(weights)
    log=json.loads((tuned/'finetune.json').read_bytes())
    # A fresh fit has different elapsed times. Bind it to the original
    # parameter signatures, keeping the exact archive digest as the fast path.
    if s.digest(tuned/'finetune.json')!='930f087106d42bcadd9258281d829cff6a2041d08d4b68fcc4e8e6d94bf7fdcb':
        original=json.loads(Path(__file__).with_name('finetune.json').read_bytes())
        for seed in s.SEEDS:
            for clock in c.CLOCKS:
                row=log['training'][str(seed)][clock]
                recorded=original['training'][str(seed)][clock]
                assert all(row[k]==recorded[k] for k in ('initial','trained','frozen'))
    out.mkdir(exist_ok=False)
    metric=c.media.Metric(s.data(root,prefix,'fit'))
    models={}
    for seed in s.SEEDS:
        for fit in FITS:
            for clock in CLOCKS:
                model=c.load(source,weights,metadata,seed,clock)
                if fit!='initial':
                    ft.recover(model,tuned/f'{fit}-{seed}.pt',log['training'][str(seed)][fit])
                models[seed,fit,clock]=model
    result=dict(fits=FITS,clocks=CLOCKS,streams=STREAMS,reps=c.REPS,seeds=s.SEEDS,
                fields=['risk','es','combined'],panels={})
    for key in s.KEYS:
        panel=s.data(root,prefix,key)
        rows={}
        for seed in s.SEEDS:
            group={}
            for fit in FITS:
                group[fit]={}
                for clock in CLOCKS:
                    net=models[seed,fit,clock]
                    points=[]
                    for offset in STREAMS:
                        row,_=c.evaluate(net,panel,metric,seed+offset)
                        if offset==ft.EXTRA and fit in ('initial',clock):
                            item=log['panels'][key][str(seed)][clock]
                            ref=item['before' if fit=='initial' else 'after']
                            assert all(row[v]==ref[v] for v in ('risk','es','combined','events'))
                        points.append([row['risk'][0],row['es'],row['combined']])
                    group[fit][clock]=points
            rows[seed]=group
            print(key,seed,flush=True)
        result['panels'][key]=rows
    path=out/'transfer.json'
    path.write_text(json.dumps(result,allow_nan=False))
    print(s.digest(path))


if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
