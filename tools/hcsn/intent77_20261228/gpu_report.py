"""Join the evaluation host's prediction-only output to pinned labels on CPU."""
import argparse
import base64
import json
from pathlib import Path
import zlib
import numpy as np
from .evaluate import acquire,GAP
from .field import dig,require,features,directly,paired,decide,SIZES


def summarize(info,names,text,y,installed,grid,scored,local):
    size=info['size']
    x=features(text)
    require(info['features']==scored['features']==dig(x) and info['n']==len(y),'features')
    require(all(info['weights'][k]==installed[size][k]['after'] for k in ('drive','time')),'patch')
    require(info['canonical_drive']==grid[size]['drive'] and info['canonical_clock']==grid[size]['time'],'grid')
    ref=paired(*directly(x))
    ideal=ref.argmax(axis=1)
    require(dig(local)==scored['scales'][size]['scores'],'local')
    cpu=local.argmax(axis=1)
    _,gap=decide(local)
    out={k:v for k,v in info.items() if k not in ('direct','fixed')}
    for key in ('direct','fixed'):
        p=np.frombuffer(zlib.decompress(base64.b64decode(info[key],validate=True)),dtype='u1')
        require(p.shape==y.shape and (p<77).all(),'output')
        out[key]=dict(correct=int((p==y).sum()),sha256=dig(p),vs_compact=int((p!=ideal).sum()),
                      vs_cpu_raw=int((p!=cpu).sum()),
                      vs_cpu_away=int(((p!=cpu)&(gap>GAP)).sum()),
                      named_top_deficit=float(np.max(ref.max(axis=1)-ref[np.arange(len(p)),p])))
    return out


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ('data','root','host'):
        p.add_argument(name,type=Path)
    p.add_argument('sizes',nargs='*')
    a=p.parse_args()
    names,text,y=acquire(a.data)
    report={}
    source=[json.loads((a.root/(k+'.json')).read_bytes()) for k in ('installed','grid','scored')]
    for size in a.sizes or SIZES:
        info=json.loads((a.host/('gpu_'+size+'.json')).read_bytes())
        require(info['size']==size,'scope')
        with np.load(a.host/'runtime'/(size+'.npz'),allow_pickle=False) as values:
            local=paired(values['drive'],values['time'])
        report[size]=summarize(info,names,text,y,*source,local)
    print(json.dumps(report,allow_nan=False,indent=2,sort_keys=True))
