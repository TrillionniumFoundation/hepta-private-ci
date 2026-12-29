"""Fixed comparisons on excluded workflows. No labeling of improvement without all checks."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import numpy as np

from .guard import endpoints
from .measure import FIXED,SIZES,check


def tiny(pred):
    # Only three cheap experts. No neural state or posterior required from the full model.
    z = pred[:,2:]
    loss = np.zeros(z.shape[1])
    def sequence(obs):
        selected = []
        for p,y in zip(z,obs,strict=True):
            _,lo,hi = endpoints(p,loss)
            selected.append(min(hi,max(lo,p[0])))
            loss[:] += (p-y)**2
        return np.array(selected)
    return sequence


def score(streams):
    repos = sorted(set(r['repo'] for r in streams))
    profiles = {}
    for name in ('projected',*FIXED,'cheap'):
        profiles[name] = np.array([np.mean([r['loss'][name] for r in streams if r['repo']==repo])
                                    for repo in repos])
    checks = {}
    for k,v in profiles.items():
        d = profiles['projected']-v
        rest = [float(np.delete(d,i).mean()) for i in range(len(d))] if len(d)>1 else []
        wins = int(np.sum(d< -1.e-10))
        checks[k] = dict(macro=float(v.mean()),wins=wins,losses=int(sum(d>1.e-10)),
                         worst_loo=max(rest,default=None),passed=bool(len(d)>=6 and wins>len(d)/2 and
                         d.mean()<0 and max(rest)<0))
    return dict(repos=len(repos),streams=len(streams),targets=sum(s['targets'] for s in streams),
                methods=checks,promote=all(checks[k]['passed'] for k in (*FIXED,'cheap')))


def verify(source,panel,size):
    card = json.loads((source/(size+'.json')).read_bytes())
    check(sha256(panel.read_bytes()).hexdigest()==card['panel'] and
          list(FIXED)==card['experts'],'panel or baselines')
    file = source/(size+'.npz')
    check(sha256(file.read_bytes()).hexdigest()==card['artifact_sha256'],'control file')
    with np.load(file,allow_pickle=False) as z:
        x,y = z['experts'],z['events'][:,0]
    groups = []
    offset = 0
    for s,r in zip(json.loads(panel.read_bytes()),card['streams'],strict=True):
        target = np.array(s['y'][8:])
        n = len(target)
        span = slice(offset,offset+n)
        check(r['repo']==s['repo'] and r['workflow']==s['workflow'] and r['n']==n,'identity')
        compact = tiny(x[span])(target)
        losses = {k:float(np.mean((v-target)**2)) for k,v in zip(
            (*FIXED,'projected','cheap'),np.column_stack((x[span],y[span],compact)).T,strict=True)}
        check(all(abs(losses[k]-r['loss'][k])<1.e-12 for k in (*FIXED,'projected')),'loss')
        groups.append(dict(repo=r['repo'],workflow=r['workflow'],variable=len(set(s['y']))>1,
                          targets=n,loss=losses,
                          failures=int(sum(target==0)),detected=int(sum((target==0)&(y[span]<.5))),
                          false_alerts=int(sum((target==1)&(y[span]<.5)))))
        offset += n
    check(offset==len(x)==len(y),'unscored tail')
    varied = [r for r in groups if r['variable']]
    return dict(size=size,panel=card['panel'],all=score(groups),
                variable=score(varied) if varied else None,
                streams=groups,**{k:sum(r[k] for r in groups) for k in ('failures','detected','false_alerts')})


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('source',type=Path)
    p.add_argument('panel',type=Path)
    p.add_argument('sizes',nargs='+',choices=SIZES)
    a = p.parse_args()
    for s in a.sizes:
        print(json.dumps(verify(a.source,a.panel,s),allow_nan=False),flush=True)
