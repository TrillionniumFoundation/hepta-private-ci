"""Run blind-address replay from synthetic commands only, single-thread CPU."""
from pathlib import Path
import sys,ctypes as ct,subprocess,tempfile,time,statistics as st,platform
HOME=Path(__file__).resolve().parent
sys.path.insert(0,str(HOME))
from blind_lane import *
ARMS={0:'counter',1:'overwrite_q38',2:'fp',3:'leaky',4:'broadcast',5:'countdown'}
def build(tmp):
    target=Path(tmp)/'native.so'
    flags=['-Wall','-Wextra','-Werror','-std=c17','-fPIC','-O3','-ffp-contract=off','-fno-fast-math','-shared']
    subprocess.run(['cc',*flags,str(HOME/'blind_lane.c'),'-o',str(target)],check=True)
    fn=ct.CDLL(str(target)).route
    I=ct.c_int;P=ct.c_void_p
    fn.argtypes=[ct.c_size_t,I,P,P,P,P,P,I,I,I,P,P]
    fn.restype=I
    return fn
def stream(m,M,n,seed,nogap=False):
    rng=np.random.default_rng(seed)
    gaps=rng.choice([0]*20+[1]*5+[2,3,7,16,17,48,49],size=n)
    lanes=rng.integers(0,m,size=n)
    values=rng.integers(1,M+1,size=n)
    choice=rng.integers(0,16,size=n)
    values[choice==0]=0
    values[choice==1]=M+1
    denied=rng.integers(0,8,size=n)==0
    if nogap:gaps[:]=0
    return np.column_stack((gaps,lanes,values,denied)).astype('u2')
def oracle(e,m,M):
    # Independent definition via the most recent admitted write's timestamp.
    gap,lane,v,no=e.T
    times=np.cumsum(gap,dtype='i8')
    ids=np.arange(len(e))
    out=np.zeros((len(e),m),dtype='u2')
    for j in range(m):
        choose=(lane==j)&(v<=M)&(no==0)
        lasts=np.maximum.accumulate(np.where(choose,ids,-1))
        out[:,j]=np.where((lasts>=0)&(times-times[lasts]<=LIMS[j%2]),v[lasts],0)
    return out
class Native:
    def __init__(self,fn,m,M,width,fast):
        self.p,self.cuts,self.q,self.k,self.info=compile_bank(width,M,fast)
        self.fn=fn
        self.m=m;self.M=M
        self.h=np.resize(np.array(LIMS,dtype='u1'),m)
        self.raw=np.empty(m,dtype='u8')
    def call(self,e,mode,buf=None):
        assert e.ndim==2 and e.shape[1]==4 and e.dtype=='u2' and e.flags.c_contiguous
        if buf is not None:assert buf.dtype=='u2' and buf.shape==(len(e),self.m) and buf.flags.c_contiguous
        ret=self.fn(len(e),self.m,e.ctypes.data,self.p.ctypes.data,self.cuts.ctypes.data,
                self.q.ctypes.data,self.h.ctypes.data,self.M,self.k,mode,
                None if buf is None else buf.ctypes.data,self.raw.ctypes.data)
        if ret:raise ValueError(ret)
        return self.raw
def edges(M):
    e=[]
    # All positions, both retention cutoffs, denials, overwrites, waits and clears.
    for v in range(1,M+1):
        e.extend([(0,0,v,0),(0,1,v,0),(16,0,0,1),(1,0,M+1,0),
            (0,0,v,0),(31,0,v,1),(1,1,v,1),(0,0,0,0),
            (0,1,v,0),(49,0,v,1),(0,0,v,0),(0,1,v,0),(0,0,0,0),(0,1,0,0)])
    return np.asarray(e,dtype='u2')
def selfcheck(fn,M,fast):
    e=edges(M)
    gt=oracle(e,2,M)
    buf=np.empty_like(gt)
    checks=[]
    for width in WIDTHS:
        op=Native(fn,2,M,width,fast)
        for i in (0,1,2,5):
            end=op.call(e,i,buf).copy()
            assert np.array_equal(gt,buf)
            assert np.array_equal(op.call(e,i),end)
        sample=stream(8,M,1024,902374+M)
        op=Native(fn,8,M,width,fast)
        simple=Bank(8,width,M,fast)
        check=oracle(sample,8,M)
        b=np.empty_like(check)
        op.call(sample,2,b)
        assert np.array_equal(b,check)
        for row,ref in zip(sample,b):
            simple.push(*map(int,row))
            assert np.array_equal(simple.read(),ref)
        assert np.array_equal(op.raw.view('f4').reshape(8,2),simple.cells.T)
        checks.append(dict(width=width,edge_reads=gt.size,prefix_reads=check.size,
            digest=digest(op.raw)))
    return checks
def one(fn,m,M,fast,nogap,n=32768):
    seed=1245187+M*8+m+int(nogap)*10873
    e=stream(m,M,n,seed,nogap)
    op=Native(fn,m,M,2560,fast)
    gold=oracle(e,m,M)
    yes=(e[:,2]<=M)&(e[:,3]==0)
    row=dict(seed=seed,lanes=m,M=M,fast=fast,nogap=nogap,events=n,total_reads=n*m,
             nonempty=int(np.count_nonzero(gold)),stream=digest(e),reference=digest(gold),
             steps=int(e[:,0].sum()),commits=int(yes.sum()),clears=int((yes&(e[:,2]==0)).sum()))
    buf=np.empty_like(gold)
    errors={};stats={}
    for mode in ARMS:
        final=op.call(e,mode,buf).copy()
        assert np.array_equal(op.call(e,mode),final)
        diff=buf!=gold
        bad=int(diff.sum())
        errors[ARMS[mode]]=dict(reads=bad,rows=int(diff.any(axis=1).sum()),final=digest(final))
        if mode in (3,4):assert bad>0
        else:assert bad==0
    # Medians over five trials, rotate order to reduce time drift.
    timing={}
    trials=[(mode,enabled)for mode in (0,1,2,5)for enabled in (False,True)]
    for i in range(5):
        for mode,enabled in trials[i:]+trials[:i]:
            wall=time.perf_counter_ns();cpu=time.process_time_ns()
            op.call(e,mode,buf if enabled else None)
            cpu=time.process_time_ns()-cpu;wall=time.perf_counter_ns()-wall
            timing.setdefault((mode,enabled),[]).append((cpu/n,wall/n))
    for mode,enabled in trials:
        ticks=timing[mode,enabled]
        key=ARMS[mode]+('_all' if enabled else '_stream')
        stats[key]=[round(st.median(z),2)for z in zip(*ticks)]
    row.update(errors=errors,ns=stats)
    return row
def one_failure(fn,M,fast):
    op=Native(fn,2,M,2560,fast)
    e=np.array([(0,1,3,0),(48,0,2,0),(0,0,5,0)],dtype='u2')
    b=np.empty((3,2),dtype='u2')
    rows={}
    for arm in (2,3,4):
        op.call(e,arm,b)
        rows[ARMS[arm]]=b.tolist()
    assert rows['fp']==[[0,3],[2,3],[5,3]]
    assert rows['leaky']!=rows['fp']!=rows['broadcast']
    return rows
def countdown():
    out=[]
    for M in (16,256):
        for H in LIMS:
            u=np.arange((H+1)*M+1)
            v=np.where(u,1+(u-1)%M,0)
            age=np.where(u,H-(u-1)//M,0)
            totals=0
            for g in range(50):
                w=np.maximum(0,u-g*M)
                assert np.array_equal(np.where(w,1+(w-1)%M,0),np.where(age+g<=H,v,0))
                totals+=len(w)
            out.append(dict(M=M,H=H,states=len(u),waits=totals))
    return out
def main():
    with tempfile.TemporaryDirectory(dir=HOME)as tmp:
        fn=build(tmp)
        banks=[]
        for M,fast in [(16,False),(256,False),(256,True)]:
            banks.append(dict(M=M,fast=fast,edges=selfcheck(fn,M,fast),failure=one_failure(fn,M,fast),
                rows=[one(fn,m,M,fast,g)for m,g in [(2,False),(8,False),(64,False),(64,True)]]))
    return dict(native=banks,countdown=countdown(),python=platform.python_version(),
           numpy=np.__version__,cc=subprocess.check_output(['cc','--version'],text=True).splitlines()[0])
if __name__=='__main__':print(json.dumps(main(),indent=1,sort_keys=True))

