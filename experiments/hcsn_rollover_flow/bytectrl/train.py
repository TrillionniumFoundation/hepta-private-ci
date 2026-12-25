"""Short warm-start optimization of the internal four coefficients and gate."""
from .run import base,ROOT,CLOCK,Gate,compile_controls,ct,subprocess,Path,tempfile,np,argparse
from scipy.special import expit
from flow.kernel import LOOK
import csv

SET={'age':(.55,[1.,0.,0.,0.]),'hx':(.3,[.3,0.,0.,0.]),
     'lif':(1.,[1.,0.,0.,0.]),'attention':(4.,[4.,0.,0.,4.])}


def build(tmp):
    dst=Path(tmp)/'grad.so'
    subprocess.run(['g++','-O3','-std=c++17','-ffp-contract=off','-shared','-fPIC',
                    str(ROOT/'grad.cpp'),'-o',str(dst)],check=True)
    lib=ct.CDLL(str(dst))
    p,i=ct.c_void_p,ct.c_int
    lib.grad.argtypes=[p,p,i,i,p,p,p,p,p]
    lib.grad.restype=i
    return lib


def inputs(task,stats):
    mu,scale=stats
    z=np.zeros((len(task.rows),9))
    z[:,0]=task.rows[:,9]
    z[:,1]=task.rows[:,1]
    z[task.can,2]=1.
    z[task.can,3:7]=(task.z-mu[:4])/scale[:4]
    z[task.can,7]=task.gain
    z[:,8]=task.score
    return z


def objective(lib,key,w,x,stats,train):
    mode=list(SET).index(key)
    e=np.ascontiguousarray(x[:,0])
    off=x[:,1].astype('i4')
    buf=np.empty((len(x),2))
    gp=np.zeros(4)
    def call(d=None):
        assert w.flags['C_CONTIGUOUS']
        status=lib.grad(e.ctypes.data,off.ctypes.data,len(e),mode,w[7:].ctypes.data,
                        LOOK.ctypes.data,buf.ctypes.data,None if d is None else d.ctypes.data,gp.ctypes.data)
        assert status==0
    call()
    a=x[:,2]>0
    mu,scale=stats
    f=np.c_[x[a,2:7],(buf[a]-mu[-2:])/scale[-2:]]
    z=f@w[:7]
    d=z+x[a,7]
    n=x[:,8].sum()
    loss=np.sum(np.logaddexp(0,z)-np.logaddexp(0,d))/n/np.log(2.)
    if not train:
        return loss
    g=(expit(z)-expit(d))/n/np.log(2.)
    delta=np.zeros_like(buf)
    delta[a]=g[:,None]*w[5:7]/scale[-2:]
    call(delta)
    return loss,np.r_[f.T@g,gp]


def train(lib,key,w,x,v,stats):
    start=CLOCK()
    rng=np.random.default_rng(291)
    starts=np.flatnonzero(x[:,1]==0)
    ends=np.r_[starts[1:],len(x)]
    batches=[x[i:j]for i,j in zip(starts,ends)]
    m=r=0.
    losses=[]
    for i in range(129):
        if i%32==0:
            losses.append((objective(lib,key,w,v,stats,False),i,w.copy()))
        if i==128: break
        batch=np.concatenate([batches[j]for j in rng.choice(len(batches),6,replace=False)])
        _,g=objective(lib,key,w,batch,stats,True)
        if i==0 and key!='lif':
            eps=1.e-6
            for j in range(11):
                d=np.eye(11)[j]*eps
                num=(objective(lib,key,w+d,batch,stats,False)-objective(lib,key,w-d,batch,stats,False))/(2*eps)
                assert abs(num-g[j])<1.e-6,(key,j,num,g[j])
        m=.90*m+.10*g
        r=.999*r+.001*g*g
        w=w-.003*m/(1-.9**(i+1))/(np.sqrt(r/(1-.999**(i+1)))+1.e-8)
    return losses,CLOCK()-start


def run(root,out,lib,controls,grad):
    raw,length,roles,ids,meta=base.corpus(root)
    cut=np.r_[0,np.cumsum([length[roles==j].sum() for j in range(4)])]
    rows=base.features(lib,raw,length,roles,32768)
    a,b,c=[Gate(rows[i:j],controls)for i,j in zip(cut[1:],cut[2:])]
    records=[];locks={}
    for key,(arg,p) in SET.items():
        warm,stats=a.fit(lib,key,arg)
        w=np.r_[warm,p]
        x=inputs(a,stats);v=inputs(b,stats)
        old=b.test(lib,key,arg,(warm,stats))[b.score].mean()
        baseval=b.bpb[b.score].mean()
        path,seconds=train(grad,key,w,x,v,stats)
        np.testing.assert_allclose(baseval+path[0][0],old,atol=1e-10)
        for loss,i,_ in path:
            records.append(dict(gate=key,step=i,val_bpb=baseval+loss,additional_fit_s=seconds))
        val,i,best=min(path,key=lambda row:row[0])
        locks[key]=(stats,best,i,baseval+val,seconds)
        print(key,i,val+baseval,seconds,flush=True)
    base.save(out,'trained_validation',records)
    final=[]
    for key,(stats,w,i,score,seconds) in locks.items():
        result=c.bpb[c.score].mean()+objective(grad,key,w,inputs(c,stats),stats,False)
        final.append(dict(gate=key,selected_step=i,val_bpb=score,test_bpb=result,
                          additional_fit_s=seconds,coefficients=11))
        print(final[-1])
    base.save(out,'trained',final)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('root',type=Path)
    ap.add_argument('--output',type=Path,default=ROOT)
    args=ap.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory() as tmp:
        run(args.root,args.output,base.compile_lib(tmp),compile_controls(tmp),build(tmp))
