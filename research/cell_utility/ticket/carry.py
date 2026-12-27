"""Rotate carry, original HIA and SciPy on every selected TicketTalk batch."""
from pathlib import Path
from hashlib import sha256
from statistics import median
import json
import sys
import tempfile
from threadpoolctl import threadpool_limits
import numpy as np
from . import hsc_replay as hs
from .hsc_replay import sl,en,measured,need,HERE,digest


def load_carry(path):
    hsc = hs.api(path)
    for name,h in [('py','1fa2841a858e6c658826e61b3b3696e31db0a9852731a11f0bfa112f4bbc27c7'),
                   ('hepta','7a143a06c0573c92433a5275fea0d4f8e483460369ce4c05504fb85e43f5deec'),
                   ('json','c50a0a8c54429375b70a10687193b20de7530008d2a2bb9c4ee26037f4047d8e')]:
        need(sha256((path/('hsc_carry.'+name)).read_bytes()).hexdigest()==h)
    import hsc_carry
    need(Path(hsc_carry.__file__).resolve().parent==path.resolve() and hsc_carry.hsc is hsc)
    return hsc,hsc_carry


def repeat(root,path,repo,hepta,binary):
    old,new = load_carry(path)
    ref = json.loads((HERE/'hsc.json').read_bytes())
    _,blocks = en.open_data(root,False)
    wide = {i:en.input_text(root,i) for i in range(8,14)}
    _,_,order = sl.screen(blocks,wide)
    cols = [sl.selected(a,128) for a in order]
    bank = hs.inputs(blocks,wide,cols)
    need(bank.keys()==ref['cases'].keys())
    def score(value):
        contributions = [[value[f"{i}_{k}"] for k in (0,1)] for i in range(8,14)]
        weights,err = sl.build(contributions)
        need(dict(digest=digest((*cols,*weights)),error=err)==ref['model'])
    def native(lib,m):
        payload,t1 = measured(lambda:[(k,hs.encode(*pair),old.SIZE) for k,pair in bank.items()])
        (answers,_),t2 = measured(lambda:old.hgm.worker(lib,m,payload))
        def decode():
            return {k:hs.decode(b,len(bank[k][1])) for (k,_,_),(s,b,_) in zip(payload,answers,strict=True)}
        value,t3 = measured(decode)
        for (k,x,n),(s,b,_) in zip(payload,answers,strict=True):
            need(s==0 and len(b)==n and len(x)==ref['cases'][k]['bytes'])
            need(sha256(b).hexdigest()==ref['cases'][k]['sha256'])
        return value,dict(kernel=sum(r[2] for r in answers),bridge=t2[0],
                          encode=t1[0],decode=t3[0],full=t1[0]+t2[0]+t3[0])
    with tempfile.TemporaryDirectory() as folder:
        kits,build,artifacts = {},{},{}
        for name,module in [('hsc',old),('hsc_carry',new)]:
            d = Path(folder)/name
            d.mkdir()
            kits[name],build[name] = measured(lambda:module.build(repo,hepta,binary,d))
            m = kits[name][1]
            need(m==json.loads((path/(name+'.json')).read_bytes())['meta'])
            artifacts[name] = m['build']['artifact_sha256']
        times = []
        methods = ['hsc','hsc_carry','scipy']
        for j in range(3):
            row,values = {},{}
            for name in methods[j:]+methods[:j]:
                if name=='scipy':
                    v,t = measured(lambda:{k:hs.baseline(*p) for k,p in bank.items()})
                    cost = dict(full=t[0],kernel=t[0])
                else:
                    v,cost = native(*kits[name])
                values[name],row[name] = v,cost
            times.append(dict(order=list(row),ns=row))
            for name in methods:
                for key,(g,c) in values[name].items():
                    g0,c0 = values['scipy'][key]
                    need((g-g0).nnz==0 and np.array_equal(c,c0))
                score(values[name])
    metrics = {n:{f:median(t['ns'][n][f] for t in times) for f in ('kernel','full')} for n in methods}
    return dict(artifacts=artifacts,model=ref['model'],build_ns=build,runs=times,median_ns=metrics,
                native_outputs_checked=2*len(times)*len(bank),model_checks=len(times)*len(methods),
                production=False,payment=False)


if __name__=='__main__':
    with threadpool_limits(limits=1):
        print(json.dumps(repeat(*map(Path,sys.argv[1:6])),sort_keys=True,indent=2))
