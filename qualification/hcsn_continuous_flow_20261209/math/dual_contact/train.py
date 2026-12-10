"""A continuation value and a compatible minimal running-loss impulse problem."""
from pathlib import Path
import numpy as np,os,ctypes as ct,tempfile,sys,json,subprocess
from scipy.special import expit
from threadpoolctl import threadpool_limits
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from hx_sequence import network as n
bench=n.benchmark
modes={'Flow':0,'CountExact':0,'First':7,'Smooth':8,'Limit':9,'SmoothExact':8}
def source():
    c=(HERE.parent/'hx_sequence/physics.c').read_text()
    def sub(a,b):
        nonlocal c
        assert c.count(a)==1,a
        c=c.replace(a,b)
    sub('double c,double h,double e0','double c,double h,double e0,int mode,double state')
    sub('return (Fields){E,N,se*N*Kc/sn,N*1.5/rho,K,Kc};','''double Ec=se*N*Kc/sn,Nc=N*1.5/rho;
    if(mode>=7){
        double gap=state-c;
        double e=h*x3;
        double p=e,dp=-1.5*e;
        if(mode==8){
            double v=e*e*e*e;
            p=(4.*e-v)/3.;
            dp=2.*(v-e);
        }else if(mode==9){
            p=(1.+1.5*gap)*e;
            dp=-2.25*gap*e;
        }
        N=-1.25*p;
        Nc=1.25*dp;
    }
    return (Fields){E,N,Ec,Nc,K,Kc};''')
    assert c.count('value(c,h,e0)')==2
    c=c.replace('value(c,h,e0)','value(c,h,e0,mode,x)')
    sub('-1.5*w*force.N','+w*(mode>=7?-force.Nc:-1.5*force.N)')
    return c
def setup():
    n.setup()
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        (root/'p.c').write_text(source())
        so=root/'dual.so'
        subprocess.run(['gcc','-O3','-std=c11','-fno-fast-math','-ffp-contract=off','-fPIC','-shared',str(root/'p.c'),'-o',str(so),'-lm'],check=True)
        lib=ct.CDLL(str(so))
        lib.runstep.argtypes=n.lib.runstep.argtypes
        lib.runstep.restype=ct.c_double
        n.lib=lib
def exact(x,P,mode):
    u=expit(n.gains(P))
    g=.0625+.375*u
    du=.375*u*(1.-u)
    w=n.width
    h=np.zeros((len(x),w))
    p=q=np.zeros_like(h)
    trace=[]
    for i in range(8):
        z=x[:,i]@P['w']+h@P['rec']+P['b']
        tape=n.step(z,g,mode)
        y,f=tape[:,:,0],tape[:,:,1]
        a=1.-p
        p=a*f
        trace.append((h,q,a,p,tape))
        qnew=p*y
        h=h+f*(q-h)+qnew
        q=qnew
    flat=np.concatenate([row[0] for row in trace[1:]]+[h],axis=1)
    scores=flat@P['out']+P['intercept']
    def backward(dout):
        G={k:np.zeros_like(t) for k,t in P.items()}
        G['out']=flat.T@dout
        G['intercept']=dout.sum(0)
        dst=(dout@P['out'].T).reshape(len(x),8,w)
        dh=dp=dq=0.
        for i in range(7,-1,-1):
            last,q,a,p,tape=trace[i]
            y,f=tape[:,:,0],tape[:,:,1]
            dh=dh+dst[:,i]
            r=dh+dq
            e=dp+y*r
            dy=p*r
            df=(q-last)*dh+a*e
            dp=-f*e
            dq=f*dh
            dz=dy*tape[:,:,2]+df*tape[:,:,6]
            dw=dy*tape[:,:,3]+df*tape[:,:,7]
            for j,key in enumerate(('ug','wg')):
                G[key]+=(dy*tape[:,:,4+j]+df*tape[:,:,8+j]).sum(0)*du[w*j:w*(j+1)]
            D=np.concatenate((dz,dw),axis=1)
            G['b']+=D.sum(0)
            G['rec']+=last.T@D
            G['w']+=x[:,i].T@D
            dh=dh*(1.-f)+D@P['rec'].T
        return G
    return scores,backward,None
def attach():
    bench.initialize=lambda name,seed:n.init('Flow',seed)
    bench.HERE=HERE
    bench.MODELS=tuple(modes)
    bench.COUNTS={name:3650 for name in modes}
    bench.FORWARD={name:(lambda x,p,m=m,fn=exact if name.endswith('Exact') else n.forward:fn(x,p,m)) for name,m in modes.items()}
if __name__=='__main__':
    with threadpool_limits(1):
        setup();attach()
        out=Path(sys.argv[2])
        bench.run(Path(sys.argv[1]),out,sys.argv[3])
        bench.save(out/'MAXERR.json',n.MAXERR)
