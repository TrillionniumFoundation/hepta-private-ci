"""Only public E6 replay dependencies. Do not write outside this directory."""
import os,sys
from pathlib import Path
for k in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'):os.environ[k]='1'
sys.dont_write_bytecode=True
AREA=Path(__file__).resolve().parent
SIB=AREA.parent/'e6_circuit_input'
sys.path.insert(0,str(SIB))
from envelope import *
import harness as sim
from typing import NamedTuple
from hashlib import sha256


def write(name,obj):
    path=AREA/name
    payload=canonical(obj)+b'\n'
    assert path.parent==AREA and len(payload)<90000
    if path.exists():
        assert path.read_bytes()==payload,name
    else:
        with path.open('xb')as output:output.write(payload)
    print(name,len(payload),sha256(payload).hexdigest()[:12],flush=True)


def read(path):return json.loads(path.read_bytes())


def restore(cfg,theta):
    t=np.zeros((48,86))
    t[:,KEEP]=theta
    blank=mapping(t[:,:85],t[:,85],np.zeros((4,48)),np.zeros(4))
    return reload_cfg(dict(cfg,network=blank))


class Trace(NamedTuple):
    world:np.ndarray
    x:np.ndarray
    legal:np.ndarray
    act:np.ndarray


def trace(panel,model):
    return Trace(*actions(panel,actor(model)))


def numerical(trace,model):
    H=design(model['network'],[trace.x[:,:85]])[0]
    B,W,R,P=(H@effective(model['network']).T).T
    T=np.tanh(B/2.)
    q=np.stack([W*0,W,R-W,P-W,-T,T],axis=1)
    assert np.array_equal(trace.act,np.argmax(np.where(trace.legal,q,-np.inf),axis=1))
    return H,q


def separation(t,lo,hi):
    idx=np.arange(len(lo))
    other=np.where(t.legal,hi,-np.inf)
    other[idx,t.act]=-np.inf
    alt=np.argmax(other,axis=1)
    gap=lo[idx,t.act]-other[idx,alt]
    assert np.isfinite(gap).all()
    return gap,alt


def summary(t,stats):
    gap,alt=stats
    return dict(unknown=int(np.sum(gap<=1.e-10)),states=len(gap),
                worlds=len(set(t.world))-len(set(t.world[gap<=1.e-10])),
                low=float(gap.min()))


def legacy(t,H,Q,guard,check):
    (sources,sizes,coef),caps=check
    dh=guard.range(t.x)
    widths=abs(H).sum(axis=1)[:,None]*coef[None,:]*(1.+1.e-9)
    a,b,c,d=widths.T
    broad=np.stack([a*0,b,b+c,b+d,a*.5,a*.5],axis=1)
    a,b,c,d=((dh@caps[:,:48].T)*(1+1.e-9)+2.e-11).T
    extra=np.stack([a*0,b,b+c,b+d,a*.5,a*.5],axis=1)+1.e-10
    broad+=extra
    lo,hi=Q-broad,Q+broad
    gaps,_=separation(t,lo,hi)
    for i in np.flatnonzero(gaps<=1.e-10):
        l,h=range_at(sources,H[i])
        lo[i],hi[i]=l-extra[i],h+extra[i]
    return separation(t,lo,hi)


def old_front(cfg,index,q,x):
    y,kept,bad=log_front(cfg,q,x,index,24)
    theta,j=decode_front(x[kept][:,KEEP],y,24)['ridge']
    guard=Lifted(x[kept])
    assert guard.intervals(y,theta,j,24)
    validate_front(cfg,x[kept],y,24)
    assert np.array_equal(bad,j)
    return restore(cfg,theta),(guard,x[kept],y,theta,j,24)


def output(cfg,index,plans):
    x=inputs(cfg,plans)
    obs=noisy(x,measure(cfg,plans,x),SEEDS[1]+index,24)
    audited_truth(cfg['network'],design(cfg['network'],obs.x),obs)
    return obs


def main():
    frozen=read(SIB/'envelope.json')
    held=worlds.sample(SECOND,96,'new-real-front')
    cfg=make_parent(0)[0]
    q=all_designs(cfg)['early128']
    x=columns(cfg,q)[1]
    for index,name in enumerate(NAMES):
        ref=make_parent(index)[0]
        front,information=old_front(ref,index,q,x)
        obs=output(ref,index,probes(SEEDS[0],52))
        recovered=head(front,obs)
        t=trace(held,recovered)
        H,Q=numerical(t,recovered)
        g=information[0]
        stats=legacy(t,H,Q,g,tightened(obs,recovered['network'],g))
        report=summary(t,stats)
        frozen_part=frozen[name]['24']
        assert report['unknown']==frozen_part['gaps']
        assert report['worlds']==frozen_part['worlds']
        assert abs(report['low']-frozen_part['min_gap'])<1.e-10
        counter=Counter()
        rows=[]
        for w,a,b,m in zip(t.world,t.act,stats[1],stats[0],strict=True):
            rows.append([int(w),counter[w],int(a),int(b),float(m)])
            counter[w]+=1
        assert len(rows)==frozen_part['states']
        write('fixed_'+name+'.json',dict(result=report,rows=rows))


if __name__=='__main__':main()
