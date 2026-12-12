"""Independent walk on symmetric intervals for the largest initial sampling deviation."""
from .run import *
from scipy.special import erfc

def table():
    t=np.r_[0.,np.geomspace(.002,25.,131072)]
    y=np.zeros_like(t)
    k=t>0
    short=k&(t<.45)
    long=k&~short
    y[short]=sum(2*(-1)**j*erfc((2*j+1)/np.sqrt(4*t[short])) for j in range(12))
    y[long]=1-sum(4*(-1)**j/((2*j+1)*np.pi)*np.exp(-((2*j+1)*np.pi/2)**2*t[long]) for j in range(12))
    assert y[-1]==1 and y.min()>=0 and y.max()<=1 and np.diff(y).min()>-1.e-14
    return t,np.maximum.accumulate(y)

def exit_steps(rng,n,v,x,t,f):
    # All paths surviving the jth symmetric exit have the same absolute position.
    T=np.zeros(n)
    active=np.arange(n)
    for step in range(200):
        span=v-x
        r=rng.random(len(active))
        i=np.searchsorted(f,r,side='right')
        assert i.min()>=1 and i.max()<len(t) and np.all(t[i-1]>.0)
        w=(r-f[i-1])/(f[i]-f[i-1])
        T[active]+=(t[i-1]+w*(t[i]-t[i-1]))*span**2
        active=active[rng.integers(2,size=len(active))==1]
        if len(active)==0 or x==0.:return T
        x=abs(x-span)
    raise ArithmeticError('walk did not terminate')

def sample(seed,t,f):
    rng=np.random.Generator(np.random.PCG64(seed))
    v=1-wall(.5)
    total=np.zeros(N)
    score=np.zeros(N)
    alive=np.arange(N)
    for i in range(256):
        dt=exit_steps(rng,len(alive),v,.9 if i==0 else .5,t,f)
        total[alive]+=dt
        val=total[alive]
        score[alive]+=val*np.exp(-val)
        total[alive]+=WAIT
        alive=alive[total[alive]<50.]
        if len(alive)==0:return score
    raise ArithmeticError('tail still active')

def conditional():
    # H=T1, Z=exp(-H)*(1+eta Z'), M=H Z + eta exp(-H)(tau Z'+M')
    mp.mp.dps=75
    rho=mp.mpf('1.5')/(mp.exp(mp.mpf('.5'))+mp.mpf('.5')/mp.e)
    tau=-mp.log(rho)
    v=mp.acosh(mp.e*mp.cosh(mp.mpf('.5')))
    def one(u):
        h=lambda s:mp.cosh(mp.sqrt(s)*u)/mp.cosh(mp.sqrt(s)*v)
        return h(1),-mp.diff(h,1),h(2),-mp.diff(h,2),mp.diff(h,2,2)
    a,b,c,d,f=one(mp.mpf('.5'))
    z=a/(1-a*rho)
    m=(b*(1+rho*z)+a*rho*tau*z)/(1-a*rho)
    zz=c*(1+2*rho*z)/(1-c*rho**2)
    A=1+2*rho*z+rho**2*zz
    zm=(d*A+c*rho*(tau*(z+rho*zz)+m))/(1-c*rho**2)
    B=tau*(z+rho*zz)+m+rho*zm
    mm=(f*A+2*d*rho*B+c*rho**2*(tau**2*zz+2*tau*zm))/(1-c*rho**2)
    a,b,c,d,f=one(mp.mpf('.9'))
    mu=b*(1+rho*z)+a*rho*(m+tau*z)
    second=f*A+2*d*rho*B+c*rho**2*(tau**2*zz+2*tau*zm+mm)
    return float(mu),float(second-mu**2)

def check():
    validate()
    source=here/'RESULT.json'
    cases=json.loads(source.read_bytes())['cases']['0.5_1']
    mu,var=conditional()
    assert abs(mu-cases['reference']['M']['mean'])<1.e-14
    assert abs(var-cases['reference']['M']['variance'])<1.e-14
    out=dict(script=sha(Path(__file__)),protocol=sha(here/'SYMMETRY.md'),source=sha(source),mean=mu,variance=var,
             original=cases['observed']['M'],batches={})
    t,f=table()
    all_scores=[]
    def stats(values):
        return dict(count=len(values),mean=float(values.mean()),variance=float(values.var(ddof=1)),
                    mean_z=float((values.mean()-mu)/np.sqrt(var/len(values))))
    for seed in range(9241501,9241505):
        v=sample(seed,t,f)
        all_scores.append(v)
        out['batches'][str(seed)]=stats(v)
        print(seed,out['batches'][str(seed)],flush=True)
    out['pooled']=stats(np.concatenate(all_scores))
    m=(4*out['pooled']['mean']+out['original']['mean'])/5.
    out['including_original']=dict(count=N*5,mean=float(m),mean_z=float((m-mu)/np.sqrt(var/(5*N))))
    return out

if __name__=='__main__':
    r=check()
    with Path(sys.argv[1]).open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
