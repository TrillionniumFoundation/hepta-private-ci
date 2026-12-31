"""Write two immutable ACT ports and a terminal reader from development feedback only."""
from pathlib import Path
import json
import numpy as np
from hcsn.clock_organ_20261230.model import load_cells,margin,weights,ExpertGate
from hcsn.leased_stem_20261230.model import Stem
from clock_draw import save,sha
from clock_sweep import dev,directions,metrics,DEV
from clock_chip import design,prepare
REG=(.0001,.003,.03,.3)
SCALES=(0.,.125,.25,.5,1.,2.,4.)
ROLE='two-clock-act-query-v1'
def split(parent):
    w=parent.readout.copy()
    if w.shape!=(28,11) or np.any(w[22:24]) or parent.exact_receipt:raise ValueError('ACT layout')
    w[22,2:4]=[2,-2]
    w[23,4:6]=[1,-1]
    child=parent.replace_readout(w)
    if child.core_id!=parent.core_id or child.parent!=parent.identity:raise ValueError('lineage')
    return child
def select(z,arm,cut=20480):
    u=prepare(z,arm)
    x=design(u,'field');y=z['truth']
    base=u['old'][cut:]
    candidates=[]
    for r,w in zip(REG,directions(x[:cut],y[:cut],REG)):
        signal=x[cut:]@w.astype(float)
        for s in SCALES:
            score=metrics(y[cut:],base,signal+s*base)
            candidates.append(dict(arm=arm,feedback=cut,dim=len(w),reader=w.tolist(),residual=s,ridge=r,dev=score))
    def rank(c):
        v=c['dev']
        return (v['net'],-v['loss'],-c['ridge'],-c['residual'])
    unconstrained=max(candidates,key=rank)
    shortlist=[c for c in candidates if 32*c['dev']['loss']<c['dev']['n']]
    if not shortlist:raise ValueError('no candidate')
    return max(shortlist,key=rank),unconstrained
def write(p,d):
    z=dev(p)
    result=dict(role=ROLE,development=DEV,models={},readers={})
    for arm in ('H','E'):
        protected,free=select(z,arm)
        result['readers'][arm]=protected
        if arm=='E':result['readers']['E_free']=free
    for k,parent in load_cells().items():
        child=split(parent)
        raw=child.dumps()
        if Stem.loads(raw).dumps()!=raw:raise ValueError('round trip')
        name='act_'+k+'.npz'
        (d/name).open('xb').write(raw)
        result['models'][k]=dict(file=name,sha256=sha(raw),bytes=len(raw),core=child.core_id,
                              parent=parent.identity,child=child.identity)
        print(name,sha(raw),flush=True)
    save(d,'proposal.json',result)
def reopen(d,expected):
    raw=(d/'proposal.json').read_bytes()
    if sha(raw)!=expected:raise ValueError('proposal')
    u=json.loads(raw)
    if u['role']!=ROLE or u['development']!=DEV:raise ValueError('contract')
    out={}
    for k,parent in load_cells().items():
        info=u['models'][k]
        b=(d/('act_'+k+'.npz')).read_bytes()
        if sha(b)!=info['sha256'] or b!=split(parent).dumps():raise ValueError('weights')
        c=Stem.loads(b)
        if [c.identity,c.parent,c.core_id]!=[info[x]for x in ['child','parent','core']]:raise ValueError('lineage')
        out[k]=c
    return out,u['readers']
def terminal(p,reader):
    a=np.asarray(reader['reader'],dtype='<f4')
    if a.shape!=(36,)or not np.isfinite(a).all()or reader['residual']not in SCALES:raise ValueError('reader')
    return design(p,'field')@a.astype(float)+reader['residual']*p['old']
def serial(x,cells,reader,native=None):
    if np.iscomplexobj(x) or x.ndim!=1 or len(x)not in (32,96)or not np.isin(x,[-1,1]).all():raise ValueError('episode')
    if list(cells)!=['fast','slow']:raise ValueError('order')
    g=ExpertGate();prev=np.zeros(2)
    state=[cell.initial()for cell in cells.values()]
    u=np.zeros(32)
    for j in range(len(x)+1):
        if j<len(x):
            fc=g.forecast(prev)
            u[0]=x[j]
        else:u[0]=0.
        act=[]
        for i,c in enumerate(cells.values()):
            out,state[i],_=c.step(u,state[i],native=native)
            prev[i]=margin(out)
            act.append(out[22:24])
        if j<len(x):g.observe(fc,int(x[j]))
    m,t=np.stack(act).T
    if not np.array_equal(m,prev):raise ValueError('readout invariant')
    w=weights(g.log_weights)
    old=float(w[:2]@prev)
    p=dict(m=m[None],T=t[None],w=w[None],L=g.log_weights[None],n=np.array([len(x)]),old=np.array([old]))
    return dict(parent=old,edited=float(terminal(p,reader)[0]),ports=np.stack(act),states=state,
                loss=g.mixture_loss)
