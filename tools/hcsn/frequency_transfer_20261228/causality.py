"""Change every actual suffix label and replay the full edited stem and readout."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import numpy as np
from ..online_cell_20261228.replay import inputs,Local,SIZES
from ..online_cell_20261228.controller import propose
from ..durable_cell_20261228.store import check


def change(panel):
    result,cut = [],[]
    for i,s in enumerate(panel):
        y = np.array(s['y'])
        t = (len(y)+1)//2
        z = y.copy()
        z[t:] = 1-z[t:]
        result.append(dict(s,y=z.tolist()))
        cut.append(t)
    return result,cut


def audit(models,drives,panel,replay,size):
    data = panel.read_bytes()
    items = json.loads(data)
    altered,cut = change(items)
    x = inputs(altered)
    meta = json.loads((replay/(size+'.json')).read_bytes())
    check(meta['panel']==sha256(data).hexdigest(),'wrong panel')
    with Local(models/size,drives/size,meta['pin']) as m:
        check(m.identity==meta['parent'],'parent')
        h,heads,_ = m.forward(x)
        check(m.used==set(m.tensors) and m.modified=={'blocks.0.drive.weight'},'partial')
        mem,learn = (m.weight('heads.'+k+'.weight') for k in ('MEM','LEARN'))
        changed = tested = suffix = 0
        worst = {k:0. for k in ('h','base','weight','bias','mass')}
        with np.load(replay/(size+'.npz'),allow_pickle=False) as z:
            base = {k:z[k] for k in worst}
        for k in base:
            check(sha256(base[k].tobytes()).hexdigest()==meta['outputs'][k],'reference')
        offset = 0
        for i,s in enumerate(altered):
            n = len(s['y'])-1
            t = cut[i]
            y = np.array(s['y'][:-1])
            _,w,b,a = propose(y,h[i,:n],mem[i%4],learn[i%4])
            for k,v in (('h',h[i]),('base',heads['PRED'][i]),('weight',w),('bias',b),('mass',a)):
                ref = base[k][i] if k in ('h','base') else base[k][offset:offset+n]
                error = float(np.max(abs(v[:t]-ref[:t])))
                check(error<2.e-5,'suffix changed earlier outputs')
                worst[k] = max(error,worst[k])
            changed += int(np.any(h[i,t:n+1]!=base['h'][i,t:n+1],axis=1).sum())
            suffix += n+1-t
            tested += t
            offset += n
        check(changed>0 and offset==len(base['weight']),'ineffective intervention')
        return dict(size=size,source=m.identity,panel=meta['panel'],stream_count=len(cut),
                    prior_positions=tested,changed_future_inputs=suffix,
                    changed_future_hidden=changed,max_prior_error=worst)


if __name__=='__main__':
    p = argparse.ArgumentParser()
    for key in ('models','drives','panel','replay'):
        p.add_argument(key,type=Path)
    p.add_argument('sizes',choices=SIZES,nargs='+')
    a = p.parse_args()
    for size in a.sizes:
        print(json.dumps(audit(a.models,a.drives,a.panel,a.replay,size),allow_nan=False),flush=True)
