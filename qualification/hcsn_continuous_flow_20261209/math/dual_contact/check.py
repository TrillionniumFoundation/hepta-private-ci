"""Replay the joint training records with bisection and active/disabled mass moments."""
import sys,os,subprocess,json,ctypes as ct,tempfile,hashlib
from pathlib import Path
import numpy as np
from scipy.special import ndtr,expit
from threadpoolctl import threadpool_limits
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from hx_sequence.replay import Reference,Parameters,boundary,equity,raw_data,read,sha
def setup():
    global K,cell,lib,peak,num
    cell=Reference()
    p=Parameters(**dict(read(HERE.parent/'hx_cost_boundary/cases.json')['base_parameters'],r=3/32,delta=5/64,sigma=.25,recovery=.1,maturity=1,liquidity=.01))
    b=boundary(p)
    C=(p.recovery*b-(1-p.tax)*p.coupon-p.p)/p.r
    A=((-1)*b-2*C)/3.5
    D=(-2.5*b-1.5*C)/3.5
    B=np.exp(-p.r*.1)*equity(.2,p,b)-C
    eta=np.exp(-p.r*.1-1.5*.2)
    def cost(c):
        u,v,w=b*np.exp(c),A*np.exp(-1.5*c),D*np.exp(2*c)
        return B-(u+v+w)-(1-eta*np.exp(1.5*c))*(u/1.5-v+2*w/1.5)
    L=cost(-.004)
    K=np.array([b,A,D,B,eta,L,cost(-.016)-L,cell.se,cell.sn])
    with tempfile.TemporaryDirectory() as d:
        libpath=Path(d)/'v.so'
        subprocess.run(['gcc','-fPIC','-shared','-std=c11','-O3','-ffp-contract=off',str(HERE/'bisect.c'),'-lm','-o',str(libpath)],check=True)
        lib=ct.CDLL(str(libpath))
    arr=np.ctypeslib.ndpointer(dtype='float64',flags='C_CONTIGUOUS')
    lib.roots.argtypes=[ct.c_int,ct.c_int,arr,arr,arr]
    lib.roots.restype=ct.c_double
    peak=0.;num=0
def pair(arm,z,x,u,w):
    global peak,num
    m={'Flow':0,'CountExact':0,'First':1,'Smooth':2,'SmoothExact':2,'Limit':3}[arm]
    vec=np.ascontiguousarray(np.stack(np.broadcast_arrays(x,z,u,w,cell.eq(x)),axis=-1))
    c=np.empty_like(z,order='C')
    e=lib.roots(m,c.size,K,vec,c)
    assert 0<=e<1e-10,e
    num+=c.size
    peak=max(peak,e)
    d=x-c;s=.25*np.sqrt(.1)
    f=ndtr((.1/64-d)/s)+np.exp(.5*d)*ndtr((-.1/64-d)/s)
    return (-c-.010)/.006,f
def replay(X,arm,P):
    u,w=(.0625+.375*expit(P[k]) for k in ['ug','wg'])
    h=np.zeros((len(X),26));eligible=1.
    idle=locked=0.
    time=[]
    for xx in X.transpose(1,0,2):
        z,q=np.split(h@P['rec']+xx@P['w']+P['b'],2,axis=1)
        y,f=pair(arm,z,.03+.1*expit(q),u,w)
        mass=f*eligible
        if arm.endswith('Exact'):
            idle,locked=(1-f)*idle+locked,mass*y
            h=idle+locked
        else:h=mass*y+(1-mass)*h
        eligible=1.-mass
        time.append(h)
    return np.hstack(time)@P['out']+P['intercept']
def main(data,folder,out):
    setup()
    x,y,split=raw_data(data)
    X=x.reshape(-1,8,2)/50.-1.
    Z=np.concatenate((X,X[split==2,::-1]))
    doc=read(folder/'RESULT.json')
    for k,v in doc['evidence'].items():assert sha(folder/k)==v
    control=read(HERE.parent/'hx_sequence/recovered/RESULT.json')['models']
    W=np.load(folder/'WEIGHTS.npz')
    scores=np.load(folder/'SCORES.npz')
    logs={};drift={}
    for key,row in doc['models'].items():
        if row['model']=='Flow':
            cur=row['stops']['updates']['public']
            old=control[key]['stops']['updates']['public']
            drift[key]={k:cur[k]-old[k] for k in old}
            assert all(abs(v)<1e-12 if k=='cross_entropy' else v==0 for k,v in drift[key].items())
        for budget in ['updates','wall']:
            tag=key+'_'+budget
            P={k[len(tag)+1:]:W[k] for k in W if k.startswith(tag+'_')}
            check=np.vstack([replay(chunk,row['model'],P) for chunk in np.array_split(Z,16)])
            ref=np.vstack([scores[tag],scores[tag+'_reversed_public']])
            err=float(abs(check-ref).max())
            flips=int(np.sum(check.argmax(1)!=ref.argmax(1)))
            assert err<5e-8 and flips==0,(tag,err,flips)
            logs[tag]=dict(logit=err,flips=flips)
            print(tag,err,num,flush=True)
    doc=dict(train_sha=sha(folder/'RESULT.json'),rows=int(len(Z)),roots=int(num),residual=peak,logits=logs,
             max_logit=max(z['logit'] for z in logs.values()),zero_flips=True,prior_flow_delta=drift)
    with out.open('x') as f:json.dump(doc,f,indent=2)
if __name__=='__main__':
    with threadpool_limits(1):main(*map(Path,sys.argv[1:]))
