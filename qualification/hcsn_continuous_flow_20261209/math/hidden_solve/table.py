"""Compress both fixed physical HX maps on [0,1] and benchmark complete fits."""
from pathlib import Path
import sys,os,json,time,tempfile,ctypes,itertools,subprocess
import numpy as np
from threadpoolctl import threadpool_info
from . import deploy
from .deploy import Lean,read
from .run import here,base,GAIN,CENTER,data,digest

N=1024

def assemble(f,df):
    delta=np.diff(f)
    m=df/N
    return np.stack([f[:-1],m[:-1],3*delta-2*m[:-1]-m[1:],m[:-1]+m[1:]-2*delta],axis=1)

def approximate(cell):
    grid=np.linspace(0,1,N+1)
    c=-.004-.012*grid
    def nodal(c):
        k,ue,un,rho=cell.values(c,slice(None))
        v=(k-cell.L)/cell.d
        Q=2.5*cell.b*np.exp(c)+7*cell.D*np.exp(2*c)
        kc=-rho*Q/1.5
        a=np.exp(.25*(ue.ravel()+un.ravel()))
        dc=.25*(cell.s*un.ravel()/cell.t*kc+un.ravel()*1.5/rho)
        den=v+(1-v)*a
        q=v/den
        qp=a*(kc/cell.d-v*(1-v)*dc)/den**2
        return (q,qp,cell.mid*np.expm1(c-cell.cut),np.exp(c)/(cell.den*qp),v,kc/(cell.d*qp))
    for _ in range(6):
        q,qp,*_=nodal(c)
        c=c-(q-grid)/qp
    q,qp,h,hp,v,vp=nodal(c)
    assert abs(q-grid).max()<1e-12
    return assemble(h,hp),assemble(v,vp),c

def monotonicity(coef):
    _,b,c,d=coef.T
    vertex=np.clip(-c/(3*d),0.,1.)
    return dict(minimum_q_slope=float(N*min(b.min(),(b+2*c+3*d).min(),(b+2*c*vertex+3*d*vertex**2).min())),
                max_interpiece_jump=float(abs(coef[:-1].sum(1)-coef[1:,0]).max()))

def library(folder):
    path=folder/'lookup.so'
    subprocess.run(['gcc','-std=c11','-O3','-fno-fast-math','-ffp-contract=off',
                   '-fPIC','-shared',str(here/'lookup.c'),'-lm','-o',str(path)],check=True)
    lib=ctypes.CDLL(str(path))
    f=lib.hermite_apply
    ptr=np.ctypeslib.ndpointer(dtype=np.float64,flags=['C_CONTIGUOUS'])
    f.argtypes=[ptr,ptr,ctypes.c_size_t,ctypes.c_size_t,ptr]
    f.restype=None
    def apply(X,T):
        X=np.ascontiguousarray(X)
        assert T.shape==(N,4) and X.dtype==np.float64
        if not np.isfinite(X).all():raise ValueError('nonfinite score')
        y=np.empty_like(X)
        f(X,T,X.size,N,y)
        return y
    return apply

def execute(data_dir,folder,out):
    assert not out.exists()
    pin=here/'TABLE_MANIFEST.json'
    for rel,h in read(pin)['files'].items():assert digest(base/rel)==h
    cpuid=max(os.sched_getaffinity(0))
    os.sched_setaffinity(0,{cpuid})
    assert all(p['num_threads']==1 for p in threadpool_info())
    apply=library(folder)
    x,y,split=data(data_dir)
    arr=np.load(here/'WEIGHTS.npz',allow_pickle=False)
    fit,valid=split==0,split==1
    A=Lean()
    H,V,c=approximate(A)
    g=np.linspace(-20.,20.,131073)[:,None]
    v,cut,_,_=A.exact(g,GAIN)
    h=A.mid*np.expm1(cut-A.cut)
    fid=dict(h=monotonicity(H),v=monotonicity(V),points=len(g),
             max_h_error=float(abs(h-apply(g,H)).max()),max_v_error=float(abs(v-apply(g,V)).max()))
    class Table(Lean):
        def __init__(self):
            super().__init__()
            self.H,self.V,_=approximate(self)
            self.center_a=self.physical_logit(CENTER,GAIN)
        def hidden(self,P,style):
            if style=='sigmoid':return super().hidden(P,style)
            if style!='both':raise ValueError(style)
            return apply(P+self.center_a,self.H),None
        def exact(self,a,u):
            if not np.array_equal(u,GAIN):raise ValueError('gains')
            return apply(a,self.V),None,None,None
    def check(mode,all_rows=False):
        head='sigmoid' if mode=='sigmoid' else 'direct'
        deploy.Lean=Lean if mode=='newton' else Table
        try:
            mask=np.ones(len(x),bool) if all_rows else valid
            p,r=deploy.timed(x,y,fit,mask,head)
        finally:deploy.Lean=Lean
        return int((p!=arr['pred_'+head][mask]).sum()),r
    roster=('newton','table','sigmoid')
    warm={m:check(m,True)[0] for m in roster}
    rounds=[]
    mismatch=0
    for permutation in itertools.permutations(roster):
        rec={}
        for m in permutation:
            n,r=check(m)
            mismatch+=n
            rec[m]=r
        rounds.append(rec)
    summary={}
    for k in ('wall_ms','process_ms'):
        med={m:{name:float(np.median([r[m][k][name] for r in rounds]))
                for name in rounds[0][m][k]} for m in roster}
        ratios={}
        for a,b in [('newton','table'),('table','sigmoid')]:
            for phase in ('train','total','train_without_init'):
                z=np.array([r[a][k][phase]/r[b][k][phase] for r in rounds])
                ratios[a+'_over_'+b+'_'+phase]=[float(np.median(z)),float(z.min()),float(z.max())]
        summary[k]=dict(medians=med,ratios=ratios)
    passed=(fid['max_h_error']<1e-9 and fid['max_v_error']<1e-9
            and min(fid['h']['minimum_q_slope'],fid['v']['minimum_q_slope'])>0
            and mismatch==0 and not any(warm.values()))
    result=dict(manifest=digest(pin),cpu=cpuid,grid=N,table_bytes=H.nbytes+V.nbytes,
                fidelity=fid,full_replay_mismatch=warm,validation_mismatch=mismatch,
                timing=dict(rounds=rounds,summary=summary),passed=passed)
    with out.open('x') as f:json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False)
    print(fid,warm,mismatch,summary['wall_ms'],passed)
if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=here) as folder:
        execute(Path(sys.argv[1]),Path(folder),Path(sys.argv[2]) if len(sys.argv)>2 else here/'TABLE.json')

