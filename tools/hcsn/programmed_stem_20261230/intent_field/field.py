"""A guarded two-column extension to a frozen seven-way intent readout."""
from pathlib import Path
import json,sys
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from intent.route import TASKS,load,drive,state_scores,select
from intent_control.transformer import transformer

ARMS=('hia48','flat','sum','transformer')
CHILDREN=('base','reserve','screen','both')
RESERVE=TASKS.index('BookRestaurant')
SCREEN=TASKS.index('SearchScreeningEvent')
WORK=TASKS.index('SearchCreativeWork')


def write():
    old=np.eye(7,9,dtype=int)
    heads={}
    for v in CHILDREN:
        a=old.copy()
        a[WORK,7]=-int(v in ('reserve','both'))
        a[WORK,8]=-int(v in ('screen','both'))
        heads[v]=a.tolist()
    return dict(addresses=TASKS,threshold=12,heads=heads)


def weights():
    w=json.loads((HERE/'WEIGHTS.json').read_bytes())
    if w!=json.loads(json.dumps(write())):
        raise ValueError('unrecognized residual weights')
    return w['threshold'],np.array([w['heads'][k] for k in CHILDREN],float)


def features(x,s,threshold):
    # Joint pattern outside the supported cell remains unchanged.
    domestic=bool(x[:,RESERVE].max()>=threshold)
    listings=bool(x[:,SCREEN].max()>=threshold)
    return np.array([*s,s[WORK]*(domestic and not listings),s[WORK]*(listings and not domestic)])


def heads(x,parameters):
    threshold,w=parameters
    h,calls=state_scores(x,load_cached(),'hia48')
    readings=[h,state_scores(x,load_cached(),'flat')[0],x.sum(0),transformer(x)]
    phi=np.array([features(x,s,threshold) for s in readings])
    out=phi@w.transpose(0,2,1)
    if not np.array_equal(out[0],readings):
        raise ValueError('protected parent changed')
    indirect=[j for j in range(7) if j!=WORK]
    if not (out[:,:,indirect]==out[:1,:,indirect]).all():
        raise ValueError('unexpected drift')
    if not np.any(phi[:,7:]) and not (out==out[0]).all():
        raise ValueError('off-domain drift')
    return np.array([[select(s) for s in v] for v in out]),calls,phi


from functools import lru_cache
load_cached=lru_cache(maxsize=1)(load)


def route(text,version='both'):
    x=drive(text,load_cached())
    idx=CHILDREN.index(version)
    threshold,mat=weights()
    h,calls=state_scores(x,load_cached(),'hia48')
    v=mat[idx]@features(x,h,threshold)
    j=select(v)
    return dict(version=version,intent=TASKS[j] if j>=0 else None,
        scores=v.tolist(),hia_theta_calls=calls,executed=False,authority='DENY_ALL')


if __name__=='__main__':
    if sys.argv[1]=='weights':
        print(json.dumps(write(),separators=(',',':'),sort_keys=True))
    else:
        print(json.dumps(route(*sys.argv[1:]),sort_keys=True))
