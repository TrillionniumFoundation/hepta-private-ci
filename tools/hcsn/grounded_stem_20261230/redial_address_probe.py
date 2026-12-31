from pathlib import Path
from copy import copy
import sys,json,numpy as np
from itertools import combinations
sys.path.insert(0,str(Path(__file__).resolve().parent))
import redial_port as port
from timed_transfer import model,clock,s,need,h,f,bits,SOURCE
ROWS=port.ROWS[:12]
UNIT=port.UNIT
COLS=slice(77,141)
def tags():
    u=[5,6,7,31]
    pairs=list(combinations(u,2))[1:5]+[(a,b) for a in u for b in range(16,31)]
    q=np.zeros((64,32),dtype='<f4')
    for j,(a,b) in enumerate(pairs):
        q[j,[a,b]]=-1/np.sqrt(2.)
    return q
def geometry(parent):
    cell=copy(parent)
    cell.w={k:v.view() for k,v in parent.w.items()}
    for v in cell.w.values():v.flags.writeable=False
    def private(k):
        key='blocks.0.'+k
        cell.w[key]=cell.w[key].copy()
        return cell.w[key]
    w,b,a,o=map(private,['gate.weight','gate.bias','drive.bias','out.weight'])
    for name in ('drive','gate','time'):
        for attr in ('weight','bias'):
            need(not np.any(cell.w['blocks.0.'+name+'.'+attr][COLS]),'occupied')
    need(not np.any(o[:,COLS]) and not np.any(o[ROWS]),'rows')
    P=cell.w['input_projection.weight'].astype(float)
    c=tags()
    gain=np.float32(f.scale(cell)*UNIT/f.UNIT)
    w[COLS]=76*np.sqrt(1/64+cell.cfg.rms_eps)*(c.astype(float)@np.linalg.solve(P.T@P,P.T))
    b[COLS]=-64.
    a[COLS]=.55
    for v in (w,b,a,o):v.flags.writeable=False
    Y=np.vstack((*port._domain(cell),c)).astype(float)@P.T
    z=Y/np.sqrt((Y*Y).mean(1,keepdims=True)+cell.cfg.rms_eps)
    g=z@w[COLS].astype(float).T+b[COLS]
    end=g[-64:]
    cross=end[~np.eye(64,dtype=bool)]
    early=z[-64:]@w[:76].astype(float).T+b[:76]
    mid=z[-64:]@cell.w['blocks.1.gate.weight'][7:].astype(float).T+cell.w['blocks.1.gate.bias'][7:]
    strength=np.exp(g[:-64]+.1).sum(1)
    leak=6.2*float(gain)*15*cell.cfg.effective_residual_scale*strength.max()
    late=6.2*cell.cfg.effective_residual_scale*np.exp(mid.max()+1)*abs(cell.w['blocks.1.out.weight'][ROWS].astype(float)).sum(1).max()/UNIT
    bounds=dict(old=g[:-64].max(),low=g.min(),selfmin=end.diagonal().min(),cross=cross.max(),early=early.max(),
      later=mid.max(),legacy=abs(Y[:-64,ROWS]).min(),leak=leak,half=2**-37,leak_ratio=leak/(2**-37),
      late=late,scale=cell.cfg.effective_residual_scale,gain=float(gain),fan=strength.max()/np.exp(g[:-64].max()+.1))
    return cell,gain,bounds
def read(cell,indices):
    c=tags()[indices]
    a=h.m.dense_history(cell.w,cell.cfg,c[:,None])[:,0]
    v=(a[:,ROWS].astype(float)-c.astype(float)@cell.w['input_projection.weight'][ROWS].astype(float).T)/UNIT
    d=np.rint(v)
    err=float(abs(v-d).max())
    return d.astype(np.int64).tolist(),err
def emit(cell,gain,indices,data):
    o=f.matrix(cell)
    o.flags.writeable=True
    try:
        o[np.ix_(ROWS,np.asarray(indices)+77)]=np.asarray(data,dtype='<f4').T*gain
    finally:o.flags.writeable=False
def smoke(path):
    origin=model.bind(path)
    parent,_=clock.attach(origin)
    cell,gain,b=geometry(parent)
    groups=port._domain(parent)
    orig=port._sweep(parent,groups)
    probes=[]
    for data in [np.zeros((64,12),int),np.full((64,12),15),np.arange(64*12).reshape(64,12)%16]:
        emit(cell,gain,list(range(64)),data)
        v,err=read(cell,list(range(64)))
        probes.append([err,int(np.sum(np.asarray(v)!=data)),port._sweep(cell,groups)==orig])
    return dict(bounds=b,probes=probes)
if __name__=='__main__':
    print(json.dumps(smoke(Path(sys.argv[1])),sort_keys=True))
