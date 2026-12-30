"""No host-side selector. Ground truth is isolated in diagnostics, after prediction."""
from pathlib import Path
import json,sys,os,tempfile,itertools
HOME=Path(__file__).resolve().parent
sys.path.insert(0,str(HOME))
import geo_cert as g
import geo_hia
import numpy as np
def checked_words(u):
    if not isinstance(u,np.ndarray)or u.ndim!=2 or u.shape[1]!=4 or len(u)==0:raise ValueError('matrix')
    if u.dtype.kind not in 'iu' or int(u.min())<0 or int(u.max())>=1024:raise ValueError('10-bit words')
    return u.astype('<i8',copy=False)
class Predictor:
    def __init__(self,scale,native):
        self.width,self.depth=g.c.SPECS[scale]
        self.native=native
        self.k,self.fp=g.unpack_bank(scale)
        self.scale=np.float32(self.depth**-.5)
    def read(self,h,method):
        if method=='calibrated':
            q=g.recode(h)@self.k.T
        elif method=='fp32':
            q=(h@self.fp.T)*self.scale
        elif method=='unrepaired':
            q=(g.tenbit(h)@g.tenbit(self.fp).T)*self.scale
        else:raise ValueError('method')
        q=np.rint(q).astype('<i8')
        ports=self.native(np.ascontiguousarray(q[:,9:]))
        return q,ports
    def __call__(self,u,method='calibrated'):
        h=g.w.state(checked_words(u),self.width,self.depth)
        return self.read(h,method)
def truth(U):
    # Independent integer Euclidean reference, with no access by Predictor.
    x=U.astype('i8')
    x=np.where(x>=512,x-1024,x)
    dx=x[:,2:]-x[:,:2]
    y=np.empty((len(x),7),dtype='<i8')
    prototypes=np.array(list(itertools.product([-1,0,1],repeat=2)))
    for i,step in enumerate((1,128)):
        d=((dx[:,None]-step*prototypes)**2).sum(-1)
        best=d.min(1)
        tie=(d==best[:,None]).sum(1)!=1
        y[:,i]=np.where(tie,9,d.argmin(1))
        y[:,i+3]=(best-(dx**2).sum(1))//step
    d=abs(x[:,1:]-x[:,:1])
    best=d.min(1)
    tie=(d==best[:,None]).sum(1)!=1
    j=d.argmin(1)
    y[:,2]=np.where(tie,3,j)
    y[:,5]=best
    y[:,6]=np.where(tie,-1024,x[np.arange(len(x)),1+j])
    return y
def logical():
    # Distinct moved anchor identities, tie incl. equal values.
    # Four binary cases XNOR: q=a means anchor one wins, q!=a means anchor two wins.
    rows=np.array([[q,a,1-a,4]for q,a in itertools.product([0,1],repeat=2)])
    j=truth(rows)[:,2]
    bits=(rows[:,:,None]>>np.arange(10))&1
    assert set(j)=={0,1} and np.array_equal(bits[j==0].sum(0),bits[j==1].sum(0))
    return dict(four=rows.tolist(),selected=j.tolist(),feature_sums_equal=True)
def evaluate_ports(native):
    # Two-level cost witnesses for every subset, including later overrides of ties.
    rows=np.zeros((1<<9,27),dtype='<i8')
    choices=(np.arange(len(rows))[:,None]>>np.arange(9))&1
    rows[:,:9]=choices
    rows[:,9:18]=1-choices
    rows[:,18:24]=choices[:,:6]*2-1
    rows[:,24:27]=[7,-3,-16]
    estimated=native(rows)
    for i,b in enumerate(rows):
        for j,cost in enumerate((b[:9],b[9:18],b[18:24].reshape(3,2).max(1))):
            best=min(cost);ans=np.flatnonzero(cost==best)
            label=int(ans[0])if len(ans)==1 else len(cost)
            assert (estimated[i,j],estimated[i,3+j])==(label,best)
            if j==2:assert estimated[i,6]==(-1024 if label==3 else b[24+label])
    return len(rows)
def generated():
    levels=[-512,-511,-384,-256,-192,-128,-64,-1,0,1,64,128,192,256,384,510,511]
    return dict(grid=(np.array(list(itertools.product(levels,repeat=4)),dtype='<i8')%1024),
          uniform=np.random.default_rng(182863).integers(0,1024,(32768,4),dtype='i8'))
def analyze(model,U):
    parts=[]
    for i in range(0,len(U),2048):
        u=U[i:i+2048]
        h=g.w.state(u,model.width,model.depth)
        base,y=model.read(h,'fp32')
        z,out=model.read(h,'calibrated')
        assert np.array_equal(base,z) and np.array_equal(out,y)
        loss,ybad=model.read(h,'unrepaired')
        _,erased=model.read(g.w.state(u,model.width,model.depth,True),'calibrated')
        exact=truth(u)
        assert np.array_equal(y,exact)
        assert np.array_equal(base[:,:9],g.w.truth(u))
        A,D=g.plans()
        assert np.array_equal(base[:,9:],g.w.signed(u)@A.T+D)
        parts.append((y,ybad,erased,loss!=base))
    y,b,e,loss=[np.vstack(p)for p in zip(*parts)]
    return dict(rows=len(U),ports=g.sha(y.tobytes()),decisions=3*len(U),
                ties=(y[:,:3]==[9,9,3]).sum(0).tolist(),calibrated_errors=0,fp32_errors=0,
                removed_state_changes=(e[:,:3]!=y[:,:3]).sum(0).tolist(),
                reduced_changes=(b[:,:3]!=y[:,:3]).sum(0).tolist(),
                reduced_scalar_faults=int(loss.sum()))
def run(src,deps):
    sources=g.open_base(src)
    with tempfile.TemporaryDirectory(dir=HOME)as tmp:
        state,fn=geo_hia.build(deps,tmp)
        out=dict(sources=sources,build=state,masks=evaluate_ports(fn),collision=logical(),scales={})
        groups=generated()
        for name in g.c.SPECS:
            p=Predictor(name,fn)
            out['scales'][name]={tag:analyze(p,u)for tag,u in groups.items()}
        return out
if __name__=='__main__':
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True,indent=1))

