"""Physically insert signed ACT coefficients for the HIA receipt timer without moving STAR."""
from pathlib import Path
import sys,json
from copy import copy
from hashlib import sha256
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import star_load as model
import star_front as f
import theta_age_hia as t
from star_front import h,need,bits,SOURCE
from star_precision import roles,stream,panes
ROWS=np.asarray([63,169,317,678])
COLS=slice(72,76)
UNIT=1/2048
def tags():
    x=np.zeros((4,32),dtype='<f4')
    for i in range(4):
        x[i,8+2*i:10+2*i]=-1/np.sqrt(2.)
    return x

def attach(base):
    child=copy(base)
    child.w=dict(base.w)
    def take(label):
        key='blocks.0.'+label
        w=child.w[key]=base.w[key].copy()
        return w
    w,b,a,out=map(take,['gate.weight','gate.bias','drive.bias','out.weight'])
    need(not any(np.any(z[COLS]) for z in (w,b,a)) and not np.any(out[:,COLS]),'busy')
    x=tags()
    p=base.w['input_projection.weight'].astype(float)
    inv=np.linalg.solve(p.T@p,p.T)
    w[COLS]=64*np.sqrt(1./64+base.cfg.rms_eps)*(x.astype(float)@inv)
    b[COLS]=-52.
    a[COLS]=.55
    c=np.float32(f.scale(base)*UNIT/f.UNIT)
    out[ROWS,COLS]=np.float32(t.W*256)*c
    protected=np.vstack([f.protected(base),f.codes(),h.m.codes(2048)[1017:]]).astype('<f4')
    y=protected@p.astype('<f4').T
    z=y/np.sqrt((y*y).mean(1,keepdims=True)+base.cfg.rms_eps)
    q=z@w[COLS].T+b[COLS]
    need(float(q.max())< -35.9 and float(q.min())>-88,'separation')
    return child,dict(checked=len(protected),peak=float(q.max()),low=float(q.min()),scale=float(c))

def read(cell):
    x=tags()
    y=h.m.dense_history(cell.w,cell.cfg,x[:,None])[:,0]
    p=cell.w['input_projection.weight'][ROWS]
    raw=(y[:,ROWS].astype(float)-x.astype(float)@p.astype(float).T).T/UNIT
    ints=np.rint(raw)
    err=float(abs(ints-raw).max())
    need(err<.25 and abs(ints).max()<=256,'ACT')
    return np.ascontiguousarray(ints.astype(np.int64)/256,dtype='<f4'),err

def deploy(bank):
    # Weight-driven gates only. HIA states remain separate for each stream.
    w,err=read(bank)
    stamp=sha256(w).hexdigest()
    ref=h.frozen('theta_age_hia.json')
    need(stamp==ref['weights'],'binding')
    call,log=t.compile()
    def event(state,receipt,delta,limit):
        fields=call(state+94,receipt+1,delta,limit)
        q=fields[0]-94
        scores=w@np.asarray([q,limit,int(limit==0),1],dtype='<f4')
        need(np.array_equal(scores*256+256,fields[1:]),'state and ACT')
        return q,(-1,1,0,9)[int(np.argmax(scores))]
    return event,log,dict(weights=stamp,error=err)

def evaluate(path,plan):
    np.seterr(over='raise',invalid='raise')
    base=model.bind(path)
    pin=base.digest()
    cell,budget=attach(base)
    legacy,_,latent=h.read(base)
    old,ferr=f.read(base)
    original,_=roles(base)
    cur,a=roles(cell,original)
    need(not any(a[k] for k in ('changed','refused','wrong')),'ACT')
    now,_,z=h.read(cell)
    need(bits(z,latent)==0 and np.array_equal(legacy,now),'cold')
    test,ef=f.read(cell)
    need(np.array_equal(test,old),'STAR')
    words=[f.wire(k) for k in plan['ids']]
    for j,w in enumerate(words):
        w[(j+1)%5]^=31
    events=[sum(words,[])+[31]]
    one,report=f.observe(base,events)
    two,after=f.observe(cell,events)
    need(np.array_equal(one,two) and after==report,'time')
    empty,e0=read(base)
    need(not np.any(empty),'cold spare')
    p=panes(cell,legacy,f.view(old))
    need(all(not v['failed_rows'] for v in p.values()),'null')
    state,log,w=deploy(cell)
    examples=[]
    for dt in (0,5):
        q=0
        for r,z in ((0,5-dt),(1,0),(0,dt)):
            q,ans=state(q,r,z,3)
        examples.append([q,ans])
    need(examples==[[94,1],[89,0]],'age')
    states=[0]+[s*(94-i) for s in (-1,1) for i in range(64)]
    for q in states:
        for l in range(64):
            v,r=state(q,0,0,l)
            expect=0 if q==0 or (l and abs(q)<=94-l) else (1 if q>0 else -1)
            need(v==q and r==expect,'truth')
    # Materialize a second generation and exercise its inverse.
    obj=copy(cell)
    obj.w=dict(cell.w)
    key='blocks.0.out.weight'
    obj.w[key]=cell.w[key].copy()
    childpin=cell.digest()
    saved=obj.w[key][ROWS,COLS].copy()
    obj.w[key][ROWS,COLS]=0.
    need(not read(obj)[0].any(),'detached')
    blocked=False
    try:
        deploy(obj)
    except ValueError as ex:
        need(str(ex)=='binding','reason')
        blocked=True
    need(blocked,'refusal')
    obj.w[key][ROWS,COLS]=saved
    need(obj.digest()==childpin and base.digest()==pin,'undo')
    SOURCE.check()
    return dict(source=pin,output=childpin,gate=budget,act=a,timer=w,hia=log,short=examples,
           queries=len(states)*64,protected=latent.size,stream=report,panes=p,front_error=ef,removed_readout_blocked=blocked)
if __name__=='__main__':
    print(json.dumps(evaluate(Path(sys.argv[1]),json.load(sys.stdin)),sort_keys=True))
