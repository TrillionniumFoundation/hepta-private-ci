"""Post-hoc accounting on the locked forecasts. No selection or new model."""
from pathlib import Path
from collections import defaultdict
import argparse
import json
from online import (HERE,Source,read,bank,contexts,EXPERTS,save,sha,check)
import numpy as np


def run(data,output):
    report=json.loads((output/'report.json').read_bytes())
    src=Source(read('train'))
    rows=read('test',data)
    selected=json.loads((HERE/'selected.json').read_bytes())
    pi=np.array(selected['winner']['prior'])
    all_loss=defaultdict(list)
    with np.load(output/'forecasts.npz',allow_pickle=False) as f:
        for name,seq in rows.items():
            start,end=report['ranges'][name]
            tail=[]
            seen=set()
            ids,y,base=bank(seq,src)
            primary=f['primary'][start:end]
            static=pi@base
            direct=f['direct'][start:end]
            for t,(j,label,p) in enumerate(zip(ids,y,base,strict=True)):
                matches=[len(key[1]) for key in contexts(tail,j) if key in src.history]
                support='seen_suffix' if matches else 'no_suffix'
                age='warm' if j in seen else 'cold'
                stats=dict(physical=primary[t,label],static=static[t,label],direct=direct[t,label],
                  suffix=p[EXPERTS.index('suffix'),label],borrow=p[EXPERTS.index('borrow'),label])
                if age=='cold':
                    check(abs(stats['static']-stats['direct'])<1e-13,'cross-address update')
                for tag in [support,age,age+'_'+support]:
                    all_loss[tag].append(stats)
                tail=(tail+[(j,label)])[-4:]
                seen.add(j)
    out={}
    for group,stats in all_loss.items():
        means={name:float(-np.log([item[name] for item in stats]).mean()) for name in stats[0]}
        out[group]=dict(n=len(stats),nll=means)
    overall={k:v['equal_file_nll'] for k,v in report['scores'].items()}
    delta=overall['suffix']-overall['0.1B']
    out['macro']=dict(total=delta,static=overall['suffix']-overall['static'],
                      dynamic=overall['static']-overall['0.1B'])
    out['forecasts']=sha(output/'forecasts.npz')
    save(output/'decomposition.json',out)
    print(out)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--data',type=Path,default=HERE/'data')
    ap.add_argument('--out',type=Path,default=HERE/'results')
    args=ap.parse_args()
    run(args.data,args.out)
