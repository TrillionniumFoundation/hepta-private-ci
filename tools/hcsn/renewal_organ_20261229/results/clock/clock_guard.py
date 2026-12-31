"""Direct two-branch ACT weights with a stationary-observation constraint.
A new readout version is constructed from the original parents, never from a rejected child.
"""
import json
from pathlib import Path
import numpy as np
from hcsn.clock_organ_20261230.model import load_cells
from hcsn.leased_stem_20261230.hia_kernel import NativeAffineStep
from clock_propose import split,Stem
from clock_apply import native_cells
from clock_bayes import _masses,_integer
from clock_live import Live
from clock_draw import save,sha
from clock_chip import port,prepare
from clock_propose import serial
KEYS=('parent','edited','no_cost_vote','no_static','no_cost','only_majority',
      'ewma','ewma_safe','unknown_bayes','majority','last')
def make(parent):
    w=split(parent).readout.copy()
    w[23,2:6]=[4,-4,-1,1]
    return parent.replace_readout(w)
def rule():
    return dict(kind='two-clock-analytic-guard-act-v2',current=[2,-2,0,0],lead=[4,-4,-1,1],
          unit=64,same_cost=8,agree_cost=8,static=True,known_law='24_equal_terminal_symmetric',
          integrated_source=sha(Path(__file__).with_name('clock_bayes.py').read_bytes()),
          integer_source=sha(Path(__file__).with_name('clock_live.py').read_bytes()))
def write(d):
    models={}
    for k,parent in load_cells().items():
        c=make(parent);b=c.dumps();n='guard_'+k+'.npz'
        (d/n).open('xb').write(b)
        models[k]=dict(file=n,parent=parent.identity,core=parent.core_id,child=c.identity,sha256=sha(b),bytes=len(b))
        print(n,sha(b),flush=True)
    save(d,'proposal2.json',dict(j=2,models=models,contract=rule()))
def reopen(d,expected):
    raw=(d/'proposal2.json').read_bytes()
    if sha(raw)!=expected:raise ValueError('proposal')
    z=json.loads(raw)
    if z['j']!=2 or z['contract']!=rule():raise ValueError('program')
    cells={}
    for k,p in load_cells().items():
        b=(d/('guard_'+k+'.npz')).read_bytes()
        c=Stem.loads(b);m=z['models'][k]
        if (sha(b)!=m['sha256']or b!=make(p).dumps()or c.identity!=m['child']or
            c.parent!=p.identity or c.core_id!=p.core_id):raise ValueError('artifact')
        cells[k]=c
    return cells,z['contract']
def sign(v):
    return np.where(v>0,1,-1).astype('i1')
def compare_cost(x,a,fee,p,n,c,record=None):
    """Analytic conditional utility. Float comparison outside a safety band, exact inside."""
    same=np.where(a>0,p,n)
    opp=np.where(a>0,n,p)
    score=c['unit']*(opp-same)-fee*same
    change=score>0
    near=np.abs(score)<=1.e-8*(opp+same)
    for i in np.flatnonzero(near):
        u,v=map(sum,_integer(x[i]))
        s,t=(u,v)if a[i]>0 else(v,u)
        change[i]=c['unit']*(t-s)>int(fee[i])*s
    if record is not None:record.append(int(near.sum()))
    return change
def batch(x,cells,c):
    if (x.ndim!=2 or not len(x)or x.shape[1]not in (32,96)or x.dtype.kind not in 'if'
        or not np.isin(x,[-1,1]).all()):raise ValueError('rows')
    v=port(x)
    cur=6*(v['b'][:,:,:2]-.375)/2.*float(np.float32(1/3))
    mem=2*(v['memory'][:,:,:2]-.5)
    mat=np.stack([model.readout[22:24,2:6]for model in cells.values()])
    act=np.einsum('bci,coi->bco',np.concatenate([cur,mem],axis=2),mat)
    if not np.array_equal(act[:,:,0],v['margins']):raise ValueError('ACT invariant')
    u,w=_masses(x)
    p,n=u.sum(1),w.sum(1)
    tally=x.sum(1)
    def votes(old,lead):
        a=sign(old)
        fee=c['same_cost']+c['agree_cost']*np.all(a[:,None]*lead>0,axis=1)
        fix=compare_cost(x,a,fee,p,n,c)
        allow=a*tally<=0
        return a,fix,allow
    a,test,ok=votes(v['hcsn_mix'],act[:,:,1])
    e,etest,eok=votes(v['ewma_mix'],2*v['ewma']-v['et'])
    flat=compare_cost(x,a,np.full(len(a),c['same_cost']),p,n,c)
    any_gain=compare_cost(x,a,np.zeros(len(a)),p,n,c)
    pred=dict(parent=v['hcsn_mix'],edited=np.where(test&ok,-a,a),
        no_cost_vote=np.where(flat&ok,-a,a),no_static=np.where(test,-a,a),
        no_cost=np.where(any_gain&ok,-a,a),only_majority=np.where(a*tally<0,-a,a),
        ewma=v['ewma_mix'],ewma_safe=np.where(etest&eok,-e,e),unknown_bayes=v['unknown_bayes'],
        majority=tally,last=x[:,-1])
    if tuple(pred)!=KEYS or not np.isfinite(np.stack(list(pred.values()))).all():raise ValueError('scores')
    return pred,act,v
