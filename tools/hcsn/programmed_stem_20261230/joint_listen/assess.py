"""Labels become available only after checking every prediction digest."""
from pathlib import Path
import json,sys
import numpy as np
from compose import emit
from assign import rank
from record import signature
from waveform import pin,need
import sources


def gather(folder):
    sources.verify()
    data=json.loads((folder/'PREDICT.json').read_bytes())
    saved=np.load(folder/'transient.npz',allow_pickle=False)
    arrays={k:saved[k]for k in saved.files}
    need({k:signature(x)for k,x in arrays.items()}==data['signatures'])
    selected=np.array([i for i in range(480)if i not in data['missing']])
    need(len(selected)==data['n'])
    return arrays,selected//10,selected%10


def fixed(margin,correct):
    n=len(margin)
    size=.75*n
    threshold=np.sort(margin)[-int(np.ceil(size))]
    above=margin>threshold
    equal=margin==threshold
    fraction=(size-above.sum())/equal.sum()
    return dict(n=float(size),correct=float(correct[above].sum()+fraction*correct[equal].sum()))


def summarize(scores,issued,ok,g,y):
    d,peak,m=rank(scores)
    hit=d==y
    need(np.all((issued<0)|(ok&(issued==d))))
    conf=np.zeros((10,10),dtype='i8')
    np.add.at(conf,(y,d),1)
    groups=np.bincount(g,minlength=48)
    correct=np.bincount(g[hit],minlength=48)
    mask=(groups==10)
    hist=np.bincount(correct[mask],minlength=11)
    return dict(forced=int(hit.sum()),correct=int((issued==y).sum()),
                wrong=int(((issued>=0)&(issued!=y)).sum()),refused=int((issued<0).sum()),
                screened=int((~ok).sum()),covered75=fixed(m,hit),confusion=conf.tolist(),
                complete_groups=int(mask.sum()),by_group=hist.tolist())


def compare(d,other,g,y):
    hit=d==y
    right=other==y
    groups=np.unique(g)
    plus=hit&~right
    minus=~hit&right
    diff=np.bincount(g[plus],minlength=48)-np.bincount(g[minus],minlength=48)
    sizes=np.bincount(g,minlength=48)
    # Resample entire source folders including every observed digit.
    draw=np.random.default_rng(71521).choice(groups,(20000,len(groups)),replace=True)
    means=100*diff[draw].sum(1)/sizes[draw].sum(1)
    return dict(same_candidate_forced=int((d==other).sum()),wins=int(plus.sum()),losses=int(minus.sum()),
                delta_pp=float(100*(plus.sum()-minus.sum())/len(g)),
                percentile95_pp=np.quantile(means,[.025,.975]).tolist(),
                group_wtl=[int((s*diff[groups]>0).sum())if s else int((diff[groups]==0).sum())for s in [1,0,-1]])


def compute(folder):
    arrays,g,y=gather(folder)
    out={}
    for task in ['clean','noise']:
        heads={k.removeprefix(task+'_').removesuffix('__z') for k in arrays
               if k.startswith(task+'_')and k.endswith('__z')}
        task_data={}
        for k in sorted(heads):
            key=task+'_'+k
            z,d,a=(arrays[key+'__'+suffix]for suffix in ('z','d','ok'))
            label=z.argmax(1)
            row=summarize(z,d,a.astype(bool),g,y)
            for target in ('native','small','old'):
                anchor=arrays[task+'_'+target+'__z'].argmax(1)
                row['minus_'+target]=compare(label,anchor,g,y)
            task_data[k]=row
        out[task]=task_data
    return dict(n=len(y),sources=len(set(g)),scores=out,
                predictions=pin((folder/'PREDICT.json').read_bytes()))


if __name__=='__main__':
    sys.stdout.write(emit(compute(Path(sys.argv[1]))))
