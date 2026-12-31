"""Use actual ACT weights after each terminal zero query. Labels never enter this module."""
import numpy as np
from clock_propose import serial,terminal,reopen,Stem
from clock_chip import port,prepare
from clock_draw import draw,rows,save,sha
from hcsn.leased_stem_20261230.hia_kernel import NativeAffineStep
SEAL1='0865cca4740a481e233592394605a23d516b0e5d9d34042300b6fc0cd6dc4786'
KEYS=('parent','edited','ewma','E','E_free','unknown_bayes','majority','last','no_memory','no_current')
def batch(x,cells,readers):
    if np.iscomplexobj(x) or x.ndim!=2 or x.shape[1]not in (32,96)or not len(x)or not np.isin(x,[-1,1]).all():
        raise ValueError('episode')
    v=port(x)
    p=prepare(v,'H')
    e=prepare(v,'E')
    # Compile sparse ACT slots on terminal query only. No hidden coordinates outside 2,3,4,5.
    cur=6*(v['b'][:,:,:2]-.375)/2.*float(np.float32(1/3))
    mem=2*(v['memory'][:,:,:2]-.5)
    f=np.concatenate([cur,mem],axis=2)
    mat=np.stack([c.readout[22:24,2:6]for c in cells.values()])
    act=np.einsum('bci,coi->bco',f,mat)
    if not np.array_equal(act[:,:,0],p['m']):raise ValueError('core')
    p.update(m=act[:,:,0],T=act[:,:,1])
    scores=dict(parent=p['old'],edited=terminal(p,readers['H']),
        ewma=e['old'],E=terminal(e,readers['E']),E_free=terminal(e,readers['E_free']),
        unknown_bayes=v['unknown_bayes'],majority=v['majority'],last=v['last'])
    # Diagnostic removals retain the old decision term. Recompute contextual features.
    for name,key in [('no_memory','T'),('no_current','m')]:
        scores[name]=terminal(dict(p,**{key:np.zeros_like(p[key])}),readers['H'])
    if tuple(scores)!=KEYS or not np.isfinite(np.stack(list(scores.values()))).all():raise ValueError('scores')
    return scores,act,v
def native_cells(cells):
    return {k:Stem(c.config,c.core,c.readout,c.rates,c.memory_weights,
             encoder=c.encoder,backend='hia-f64',parent=c.identity,
             contract=c.contract,exact_receipt=False)for k,c in cells.items()}
def compare(xs,cells,readers,native_directory):
    native=NativeAffineStep(native_directory)
    children=native_cells(cells)
    count=0;calls=0;deltas={};signs={};tiny={}
    def delta(k,a,b):
        err=float(np.max(np.abs(a-b)))
        deltas[k]=max(deltas.get(k,0.),err)
        if not np.isfinite(err) or err>1e-10:raise ValueError(k)
    for x in xs:
        scores,act,v=batch(x,cells,readers)
        for i,row in enumerate(x):
            u=serial(row,cells,readers['H'])
            h=serial(row,children,readers['H'],native)
            for key in ('parent','edited'):
                a=scores[key][i]
                delta(key,a,u[key]);delta(key+'_native',u[key],h[key])
                signs[key]=signs.get(key,0)+int(not ((a>0)==(h[key]>0)==(u[key]>0)))
                tiny[key]=min(tiny.get(key,float('inf')),abs(float(a)))
            delta('act',act[i],u['ports']);delta('act_native',u['ports'],h['ports'])
            delta('prequential_native',u['loss'],h['loss'])
            for c,(a,b) in enumerate(zip(u['states'],h['states'])):
                for name,k in [('boundary','b'),('ready','a'),('memory','memory')]:
                    delta(name,getattr(a,name).reshape(-1),v[k][i,c])
                    delta(name+'_native',getattr(a,name),getattr(b,name))
            calls+=2*(len(row)+1);count+=1
    if any(signs.values()):raise ValueError('decision mismatch')
    return dict(episodes=count,calls_per_backend=calls,native_scalar_calls=native.calls,
        max_abs=deltas,sign_mismatch=signs,min_margin=tiny,hia={k:c.identity for k,c in children.items()})
def check(d,proposal,build):
    cells,readers=reopen(proposal,SEAL1)
    rng=np.random.default_rng(97034664275058)
    data=draw(rng,48)
    xs=[rows(data,t)[1]for t in (32,96)]
    save(d,'apply.json',compare(xs,cells,readers,build))
