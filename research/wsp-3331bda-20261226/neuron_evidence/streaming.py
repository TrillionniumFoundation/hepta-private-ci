"""Causal E6 inference over public inputs. No future event list is accepted."""
import os
for var in ('MKL_NUM_THREADS','OMP_NUM_THREADS','OPENBLAS_NUM_THREADS'):
    os.environ[var]='1'
import hashlib,json,sys
from pathlib import Path
import numpy as np

HERE=Path(__file__).resolve().parent
SRC='research/wsp_continuation_20261226_e044/safe_action_margin_v6'
ROOT=next(p for p in HERE.parents if (p/SRC).is_dir())
for line in (HERE/'pinned.sha256').read_text().splitlines():
    pin,name=line.split()
    if hashlib.sha256((ROOT/SRC/name).read_bytes()).hexdigest()!=pin:
        raise ValueError(name)
sys.path.insert(0,str(ROOT/SRC))
import context,checkpoint_edit as codec
RAW=(ROOT/'research/wsp_root_policy_edit_20261222_a467/confirmation_models/e6.json.gz').read_bytes()
if hashlib.sha256(RAW).hexdigest()!='da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d':
    raise ValueError('unexpected E6')
MODEL=codec.decode(RAW)
del MODEL['nominal_raw']
CTX,ACTOR,_,_=context.load_model_context(MODEL)
POS=(np.asarray(MODEL['coordinates'])>0).astype(int)

def stream(public,*,early=True,verify=False):
    """Yield (actions through due boundary, due), accept exactly one completion.

    A terminal yield is ((action,),None) with early=True. Only valid when
    skipped local steps have no external side effects except nonnegative fees,
    the public schedule is fixed, and settlement stays at the same deadline.
    """
    import copy
    p=copy.deepcopy(public)
    state=CTX.initial(p)
    net=ACTOR.network
    features=CTX.public_features(p,state)
    masses=[None]*7
    banks=[None]*7
    masses[0]=CTX.deploy['prior_mass'](ACTOR.n_grid,p['prior_distance'])
    dirty=True
    pending=[]
    for i in range(7):
        if dirty:
            for t in range(i,6):
                masses[t+1]=masses[t]@ACTOR.tables[p['duration'][t],p['drive'][t]]
            for t in range(i,7):
                banks[t]=masses[t]@ACTOR.mask
            dirty=False
        features[:9]=(i/6,state['budget']/3,state['elapsed']/9,state['charges'],
                      float(state['broken']),float(state['pending'] is not None),
                      (state['pending']['due_tick']-i)/2 if state['pending'] else 0.,
                      state['last_symbol'],state['last_reliability'])
        bank=np.concatenate((banks[min(i+1,6)],banks[min(i+2,6)],banks[6]))
        h=np.tanh(net['w1']@np.concatenate((features,masses[i],bank))+net['b1'])
        z=net['w2']@h+net['b2']
        belief=float(ACTOR.sigmoid(z[3]))
        q=[0.,*z[:3].tolist(),1-2*belief,2*belief-1]
        if not np.isfinite(q).all():
            raise ArithmeticError('nonfinite policy')
        if verify:
            old=ACTOR.predict(p,state)
            for x,y in ((q,old['q']),(masses[i],old['mass']),(bank,old['bank']),
                        (features,CTX.public_features(p,state))):
                if np.asarray(x,dtype='<d').tobytes()!=np.asarray(y,dtype='<d').tobytes():
                    raise ArithmeticError('cached execution diverged')
        action=int(np.argmax(np.where(CTX.legal(p,state),q,-np.inf)))
        if action in (0,4,5):
            yield ((action,) if early else tuple(pending+[action])),None
            return
        pending.append(action)
        due=CTX.due_request(p,state,action)
        reply=None
        if due is not None:
            reply=yield tuple(pending),due
            pending=[]
            if type(reply) is not dict or type(reply.get('observation_tick')) is not int or reply['observation_tick']!=due:
                raise ValueError('wrong observation boundary')
            if not ((set(reply)=={'failure','observation_tick'} and reply['failure'] is True)
                    or (set(reply)=={'observation','observation_tick'} and
                        type(reply['observation']) is int and reply['observation'] in (0,1))):
                raise ValueError('invalid observation')
        state=CTX.successor(p,state,action,reply)
        if reply and not reply.get('failure'):
            r=p['reliability'][i]
            emission=(np.array([[r,1-r],[1-r,r]])@ACTOR.confusion)[POS,reply['observation']]
            masses[i+1]*=emission
            total=masses[i+1].sum()
            if not total>0:
                raise ValueError('impossible observation')
            masses[i+1]/=total
            dirty=True
    raise ArithmeticError('policy did not settle')
