"""A differentiated CPU cell. No action runtime, permission API or device capability."""
from pathlib import Path
from functools import lru_cache
import json,sys
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from bilingual.lex import load,encode,LABELS,ROLES
from intent_fast.fast import ExactStream,static_scores,W
from intent.route import select
from intent_control.transformer import transformer

ARMS=('hia48','no_theta','flat','sum','peak','transformer','english_field','no_veto')
params=lru_cache(maxsize=1)(load)


def choose(x,v,p,protect=True):
    peak=x.max(0)
    if protect and peak[6]>=p['outside']:
        return -1
    ids=np.where(peak[:3]>=p['minimum_object'])[0]
    if len(ids)==0 or protect and len(ids)>1:
        return -1
    obj=select(np.where(peak[:3]>=p['minimum_object'],v[:3],-1e10))
    if obj<0:
        return -1
    if protect and peak[6]>=p['veto'] and peak[obj]<=peak[6]:
        return -1
    if obj==2:
        return 6
    z=np.where(peak[3:6]>=p['minimum_action'],v[3:6],0)
    if not z.any():
        z=np.array(p['implicit'],float)
    verb=select(z*p['action_gain'])
    return obj*3+verb if verb>=0 else -1


def without_theta(x):
    # Call the same state transition, omit all theta modes from the projection.
    step=ExactStream()
    trace=np.empty((len(x),406))
    # Match the native trace capacity. Keep episode state across blocks.
    for i in range(0,len(x),16):
        step._run(np.ascontiguousarray(x[i:i+16],dtype=np.float64),trace[i:i+16].ctypes.data)
    b=trace[:,:14].reshape(-1,2,7)
    a=trace[:,14:28].reshape(-1,2,7)
    v=np.stack((4*(b-.375),2*(.75-a)),axis=2)
    w=W[:2]/W[:2].sum()
    f=((v[:,0]-v[:,1])*w[None,:,None]).sum(1)
    f*=(1+.08*np.exp(-np.arange(len(x))/4))[:,None]
    return .72*f.max(0)+.28*f.sum(0),step.calls


def compare(text):
    p=params()
    x=encode(text,p)
    e=encode(text,p,'en')
    h=ExactStream().feed_scores(x)
    t,calls=without_theta(x)
    h_en=ExactStream().feed_scores(e)
    values={'hia48':h.scores(),'no_theta':t,'flat':static_scores(x),'sum':x.sum(0),
            'peak':x.max(0),'transformer':transformer(x),'no_veto':h.scores()}
    out={name:choose(x,y,p,name!='no_veto') for name,y in values.items()}
    out['english_field']=choose(e,h_en.scores(),p)
    same=bool(np.array_equal(e,x))
    if same and out['english_field']!=out['hia48']:
        raise ValueError('off-domain drift')
    return out,dict(words=len(x),eligible=int(x[:,:3].max()>=p['minimum_object']),
                    other=int(x[:,6].max()>=p['outside']),joint_calls=h.calls,
                    control_calls=calls+h_en.calls,untouched=int(same))


def draft(text):
    p=params()
    x=encode(text,p)
    h=ExactStream().feed_scores(x)
    k=choose(x,h.scores(),p)
    return dict(task=LABELS[k] if k>=0 else None,hia_calls=h.calls,authority='DENY_ALL',executed=False)

if __name__=='__main__':
    print(json.dumps(draft(sys.argv[1]),sort_keys=True))
