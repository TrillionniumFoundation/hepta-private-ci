"""Check numerical compatibility on the pinned public reader."""
import sys,json,runpy
from pathlib import Path
import numpy as np

def measure(factors,model,windows,merge,inverse,check):
    m=runpy.run_path(str(check))
    fixed,need,digest=m['fixed'],m['need'],m['digest']
    api=fixed(inverse,'parameter_field','9781cfd4c316bdbbf7148be2c65e3351c85c43008bcc58fe9f053ae7c2f18487')
    f=fixed(merge,'f144','c0e67ea8604c64c87096b5cb6f0e2aebcacb4e02faec6f38d00b139842bd425f')
    body=model.read_bytes()
    need(digest(body)==m['SEED'],'reader')
    header=body[:144]
    src=np.frombuffer(body[144:],'<f4').astype(float).reshape(145,19).T
    with np.load(factors,allow_pickle=False) as a:
        n=int(a['n'])
        need(n==3420 and np.array_equal(a['beta'].astype('<f4').T,src),'known model')
        rows=[]
        for key in ('S','S_unit','S_aug'):
            h=a[key]
            v=api.solve_observable_readout(h,m['logprobs'](h@src.T))
            gauge=src.mean(0,keepdims=True)
            rows.append((dict(kind=key,count=len(h),rank=v.diagnostics['numerical_rank'],
                     condition=float(np.linalg.cond(h)),residual=v.diagnostics['centered_log_probability_max_abs_residual']),
                     v.field,v.field+gauge))
        for k in (0,8,16,32,64,96,128,144):
            use=list(range(k))+[144]
            z=a['S_standard'][use]
            target=a['T'][use]
            regular=np.diag(np.r_[np.repeat(n/100.,144),0.])
            raw=np.linalg.solve(a['L'],np.linalg.solve(z.T@z+regular,z.T@target)).T
            rows.append((dict(kind='spectral',count=len(use),rank=k+1),raw,None))
        full=a['S_unit']
        penalty=np.diag(np.r_[a['scale']**2,0.])
        for count in (len(full),n):
            gamma=np.linalg.solve(full.T@full+count/100.*penalty,full.T@a['T_unit'])
            rows.append((dict(kind='unit',count=len(full),penalty_count=int(count)),gamma.T,None))
        need(len(full)==145,'rank')
    with np.load(windows,allow_pickle=False) as z:
        x,y,g,k=[z[key].astype('<f4' if key=='x' else '<i8') for key in ('x','y','g','k')]
    need([digest(t.tobytes()) for t in (x,y,g,k)]==m['PROJECTION'],'source')
    mask=np.isin(g,[5,6])
    h=np.c_[f.design(f.normalize(x[mask],header),'F'),np.ones(mask.sum())]
    for report,a,b in rows:
        report['test']=m['trial'](h,src,y[mask],a.astype('<f4').astype(float),header)
        if b is not None:
            report['gauge_test']=m['trial'](h,src,y[mask],b.astype('<f4').astype(float),header)
    return dict(held=len(h),source=m['SEED'],numpy=np.__version__,panels=[r for r,a,b in rows])

if __name__=='__main__':
    print(json.dumps(measure(*map(Path,sys.argv[1:])),allow_nan=False,sort_keys=True))
