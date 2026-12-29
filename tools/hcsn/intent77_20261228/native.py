"""Evaluate the same installed field with the native HIA first-step kernel."""
import argparse
import json
from pathlib import Path
import numpy as np
from ..early_probe_20261228.probe import Probe
from .field import SIZES,dig,require
from .evaluate import acquire,stats


def actual(data,source,report):
    _,_,labels=acquire(data)
    kernel=Probe()
    output={}
    for k in SIZES:
        with np.load(source/(k+'.npz'),allow_pickle=False) as file:
            d,t=file['drive'],file['time']
        require(dig(d)==report['scales'][k]['drive'] and dig(t)==report['scales'][k]['time'],'binding')
        v=kernel.run(d,t)
        s=stats(labels,v['scores'])
        first=v['winner']
        require(np.array_equal(first,np.argmax(v['scores'],axis=1)),'HIA raw choice')
        accepted=~v['critical']
        output[k]=dict(native=v['summary'],top1=s['top1'],top3=s['top3'],
            correct=s['correct'],macro=s['macro'],accepted=int(accepted.sum()),
            confirmed_correct=int(((first==labels)&accepted).sum()),
            source_f32_correct=int((v['f32_winner']==labels).sum()),
            observed_missed=int((v['winner_disagreement']&accepted).sum()))
    return output


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for key in ('data','source','report'):
        p.add_argument(key,type=Path)
    args=p.parse_args()
    print(json.dumps(actual(args.data,args.source,json.loads(args.report.read_bytes())),
                     allow_nan=False,indent=2,sort_keys=True))
