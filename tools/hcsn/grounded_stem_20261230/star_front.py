"""A physically disjoint STAR field inserted before the old 23 effective blocks."""
from pathlib import Path
from copy import copy
from itertools import combinations
import json,sys,hashlib
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from packet_physical import assemble,observe,wire
from meta_physical import SOURCE,h,need,bits
from star_bank import DATA,POL,ZONE,encode,policy
from tools.hcsn.grounded_stem_20261230 import scale_replay as r

OUT=np.array([0,1,63,169,203,254,317,337,338,381,635,678,679,699,762,813,847,953])
UNIT=1/64
def codes():
    x=np.zeros((72,32),dtype='<f4')
    for j,(a,b) in enumerate(list(combinations(range(16,31),2))[:72]):
        x[j,[a,b]]=-1/np.sqrt(2.)
    return x

def protected(parent):
    actions=np.array([h.m.act.event(*v) for v in h.m.c.s.act_inputs()])
    digits=np.zeros((32,32),dtype='<f4')
    digits[:,:5]=(2*((np.arange(32)[:,None]>>np.arange(5))&1)-1)/np.sqrt(5.)
    return np.vstack((parent.x,actions,digits)).astype('<f4')

def configure(parent):
    cell=copy(parent)
    cell.w={}
    for name,orig in parent.w.items():
        key=name
        if key.startswith('blocks.'):
            _,i,q=name.split('.',2)
            if i=='23':
                if q.startswith('out.'):
                    need(not np.any(orig),'terminal layer')
                cell.w['blocks.0.'+q]=np.zeros_like(orig)
                continue
            key='blocks.'+str(int(i)+1)+'.'+q
        cell.w[key]=orig.view()
        cell.w[key].flags.writeable=False
    need(set(cell.w)==set(parent.w),'shape')
    proj=cell.w['input_projection.weight'].astype(float)
    inv=np.linalg.solve(proj.T@proj,proj.T)
    X=codes()
    a=cell.w
    n=np.sqrt(1./64+cell.cfg.rms_eps)
    a['blocks.0.gate.weight'][:72]=64*n*(X.astype(float)@inv)
    a['blocks.0.gate.bias'][:72]=-52.
    a['blocks.0.drive.bias'][:72]=.55
    cell.base=cell.digest()
    # Do not use a legacy write method for this shifted layout.
    cell.writable=a['blocks.1.out.weight'][cell.out,cell.inp].T
    need(not cell.writable.flags.writeable,'parent write protection')
    return cell

def scale(cell):
    x=np.full((1,1,1),.55,dtype='f4')
    y=r.flow(x,np.zeros_like(x))
    return float(np.float32(UNIT/(cell.cfg.effective_residual_scale*6*(float(y[0,0,0])-.375)*r.sigmoid(12.))))

def matrix(cell):
    return cell.w['blocks.0.out.weight']

def view(z):
    need(z.shape==(608,2),'layout')
    raw=np.zeros((72,18),dtype=np.int64)
    raw[:64]=z[:576].reshape(64,18)
    raw[64:,:8]=z[576:].reshape(8,8)
    return raw

def install(cell,before,after):
    old,new=view(before),view(after)
    need(np.all((new>=0)&(new<=6)) and np.issubdtype(after.dtype,np.integer),'range')
    array=matrix(cell)
    gain=scale(cell)
    need(np.array_equal(array[OUT,:72].T,old.astype('<f4')*gain),'snapshot')
    i,j=np.nonzero(old!=new)
    array[OUT[j],i]=new[i,j].astype('<f4')*gain
    return len(i)

def read(cell):
    x=codes()
    a=h.m.dense_history(cell.w,cell.cfg,x[:,None])[:,0]
    z=(a[:,OUT].astype(float)-x.astype(float)@cell.w['input_projection.weight'][OUT].astype(float).T)/UNIT
    digits=np.rint(z).astype(np.int64)
    err=float(abs(z-digits).max())
    need(err<.25 and not np.any(digits[64:,8:]) and digits.min()>=0 and digits.max()<=6,'margin')
    return np.vstack([digits[:64].reshape(576,2),digits[64:,:8].reshape(32,2)]),err

def boundary(cell):
    x=np.vstack((protected(cell),codes()))
    y=x@cell.w['input_projection.weight'].T
    z=y/np.sqrt((y*y).mean(axis=1,keepdims=True)+cell.cfg.rms_eps)
    g=z@cell.w['blocks.0.gate.weight'][:72].T+cell.w['blocks.0.gate.bias'][:72]
    pre=g[:-72]
    amin=float(g.min())
    peak=float(pre.max())
    same=g[-72:].diagonal()
    rest=g[-72:][~np.eye(72,dtype=bool)]
    margin=float(np.min(np.abs(y[:-72,OUT])))
    distance=float(np.min(np.abs(np.spacing(y[:-72,OUT]))))/2
    # 72 terms, each weighted by at most six gain units. Flow remains in [0,1].
    bound=72*6*scale(cell)*6*cell.cfg.effective_residual_scale*np.exp(peak+.02)*1.01
    need(amin>-88 and peak< -35.9 and min(same)>11.9 and rest.max()<-19.9,'gates')
    need(margin>.002 and bound<distance/4,'error')
    return dict(checked=len(pre),min_activation=margin,min_half_ulp=distance,bound=float(bound),
            worst_gate=amin,old_gate=peak,new_gate=float(same.min()),cross=float(rest.max()),scale=scale(cell))

def fixture(weights,final,typed,plan):
    parent,orig,_,trace,ref=assemble(weights,final,typed,plan)
    pin=parent.digest()
    cell=configure(parent)
    budget=boundary(cell)
    blank=np.zeros((608,2),dtype=np.int64)
    x=h.frozen('star_full.json')
    initial=np.vstack([encode(x['initial']),policy([[0]*4 for _ in range(8)])])
    rows=[]
    streams=np.asarray([wire(i)+[31] for i in plan['ids']])
    expected,expectedrec=observe(parent,streams)
    for name,v in [('initial',initial),('all',np.full_like(blank,6)),('stagger',np.arange(1216,dtype=np.int64).reshape(608,2)%7)]:
        n=install(cell,blank,v)
        got,error=read(cell)
        need(np.array_equal(got,v),'readback')
        decoded,e,z=h.read(cell)
        drift=bits(z,ref)
        unchanged=cell.actions()==trace['act']
        actual,record=observe(cell,streams)
        need(np.array_equal(orig,decoded) and drift==0 and unchanged and np.array_equal(actual,expected),'old')
        rows.append(dict(name=name,writes=n,err=error,legacy_err=e,drift=drift,act=unchanged,stream=record['sha'],pin=cell.digest()))
        install(cell,v,blank)
        need(cell.digest()==cell.base,'restore')
    need(parent.digest()==pin,'parent')
    SOURCE.check()
    return dict(parent=pin,new=cell.base,budget=budget,rows=rows)

if __name__=='__main__':
    np.seterr(over='raise',invalid='raise')
    print(json.dumps(fixture(*map(Path,sys.argv[1:]),json.load(sys.stdin)),sort_keys=True))
