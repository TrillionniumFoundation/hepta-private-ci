"""Numerical crossing diagnostics and fixed historical audio stress tests."""
from pathlib import Path
import os
os.sched_setaffinity(0,{0})
from threadpoolctl import threadpool_info
import numpy as np,json,sys
from scipy.special import ndtr
from .cell import Cell,norm,star
from hidden_solve.run import digest,normal
from hidden_solve.audio.run import data,sha
from hidden_solve.deep.run import append,mx
from hidden_solve.cross.run import encode,standardized,targets
from hidden_solve.radial.run import grouped
from hidden_solve.deploy import Lean
here=Path(__file__).resolve().parent
base=here.parent.parent

def protocol(cell):
    out=dict(bias=float(cell.bias),base=float(cell.base),roster={})
    depth=np.array([-.05,-.01,-.001,0.,.001,.01,.05,.15])
    for beta in (1.5,6.):
        row=dict(expansion=cell.expansion(beta),deterministic=[],population=[],deep_stop=[],numerical={})
        out['roster'][str(beta)]=row
        dec=cell.solve(star+depth,beta)
        for j,v in enumerate(depth):
            row['deterministic'].append(dict(offset=float(v),**{k:float(q[j]) for k,q in dec.items()}))
        assert np.all(dec['xgrad'][:4]==0) and np.all(dec['beta_grad'][:4]==0)
        assert np.all(dec['xgrad'][4:]<0) and np.all(dec['beta_grad'][4:]<0)
        M=row['expansion']['money_curvature']
        Mb=row['expansion']['money_shape_coefficient']
        for kind in ('individual','common'):
            fn=cell.individual if kind=='individual' else cell.solve
            for width in [.02,.005,.001,.0002,.00004]:
                shift=np.array([-2.,0.,2.])*width
                grid=fn(star+shift,beta,width)
                assert np.all(grid['xgrad']<0) and np.all(grid['beta_grad']<0)
                for i,k in enumerate((-2.,0.,2.)):
                    v={key:float(values[i]) for key,values in grid.items()}
                    m1=norm(k)+k*ndtr(k)
                    m2=(k*k+1)*ndtr(k)+k*norm(k)
                    row['population'].append(dict(model=kind,width=width,standardized_offset=k,**v,
                          slope_ratio=float(-v['xgrad']/(width*M*m1)),
                          shape_ratio=float(-2*v['beta_grad']/(width**2*Mb*m2)),
                          value_ratio=float(-2*v['delta']/(width**2*M*m2))))
            for k in (1,2,4,8,12,20,30,40):
                width=.02/k
                v=fn(np.array([star-.02]),beta,width)
                info=dict(model=kind,width=width,deviations=k,
                     active_mass=float(ndtr(-k)),no_active_probability_n1024=float(np.exp(1024*np.log1p(-ndtr(-k)))),
                     **{key:float(q[0]) for key,q in v.items()})
                if k<40:
                    info.update(slope_ratio=float(-v['xgrad'][0]*k*k/(width*M*norm(k))),
                       shape_ratio=float(-v['beta_grad'][0]*k**3/(width**2*Mb*norm(k))))
                row['deep_stop'].append(info)
            grid=np.array([star-.01,star-.001,star,star+.001,star+.03])
            width=.01
            u=fn(grid,beta,width)
            e=1.e-6
            dx=(fn(grid+e,beta,width)['delta']-fn(grid-e,beta,width)['delta'])/(2*e)
            e=1.e-3
            db=(fn(grid,beta+e,width)['delta']-fn(grid,beta-e,width)['delta'])/(2*e)
            row['numerical'][kind]=dict(dx_error=mx(dx-u['xgrad']),db_error=mx(db-u['beta_grad']))
    return out

def acoustic(cell,path,cfg):
    x,y,g=data(path,cfg)
    Z=x.reshape(960,96)
    X,Q=standardized(Z[:480],Z[480:])
    P=encode(X,y[:480])[1]
    unit=lambda a:a/np.linalg.norm(a,axis=1,keepdims=True)
    h=unit(np.vstack((X,Q))@P)
    C=unit(grouped(h[:480],y[:480]))
    cosine=h@C.T
    T=targets(Lean(),y[:480])
    out={}
    def train(z):
        z=z.reshape(960,10)
        mu=z[:480].mean(0)
        sd=z[:480].std(0)
        use=sd>1.e-13
        f=append((z[:,use]-mu[use])/sd[use]) if use.any() else np.ones((960,1))
        W,grad=normal(f[:480],T)
        scores=f[480:]@W
        if not use.any():
            assert np.max(np.ptp(scores,axis=1))<1.e-10
            winner=np.zeros(480,dtype=int)
        else:winner=scores.argmax(1)
        return dict(active_columns=int(use.sum()),stationarity=grad,correct=int((winner==y[480:]).sum()),
            group_correct=[int(((g[480:]==j)&(winner==y[480:])).sum()) for j in range(4,8)],
            winner_hash=sha(winner.astype('u1').tobytes()))
    for title,offset in [('mixed',-.04*cosine),('stopped',-.02*(1.+cosine))]:
        X=star+offset.ravel()
        out[title]=dict(deterministic_stop=int((X<=star).sum()),observations=len(X),arms={})
        for k,width in [('deterministic',0.),('individual',.005),('common',.005),
                        ('individual',.02),('common',.02)]:
            fn=cell.individual if k=='individual' else cell.solve
            fields=[]
            for j in range(0,len(X),128):
                fields.append(fn(X[j:j+128],6.,width))
            full={k:np.concatenate([v[k] for v in fields]) for k in fields[0]}
            metric=dict(message=train(full['delta']),frequency=train(full['stop']))
            for key in ('xgrad','beta_grad','stop_beta','stop_x'):
                if key not in full:continue
                v=full[key][X<=star]
                metric[key]=dict(negative=int((v<0).sum()),max_abs=mx(v),median_abs=float(np.median(abs(v))),
                    above_1e_8=int((abs(v)>1.e-8).sum()))
            out[title]['arms'][k+'_'+str(width)]=metric
            print(title,k,width,metric['message']['correct'],metric['frequency']['correct'],flush=True)
    return out

def run(path):
    pin=here/'SOURCE_MANIFEST.json'
    cfg=json.loads(pin.read_bytes())
    for name,h in cfg['files'].items():assert digest(base/name)==h,name
    assert os.sched_getaffinity(0)=={0} and all(t['num_threads']==1 for t in threadpool_info())
    c=Cell()
    return dict(source=digest(pin),checks=protocol(c),audio=acoustic(c,path,cfg))

if __name__=='__main__':
    out=Path(sys.argv[2]) if len(sys.argv)>2 else here/'RESULT.json'
    result=run(Path(sys.argv[1]))
    with out.open('x') as f:json.dump(result,f,indent=2,allow_nan=False)

