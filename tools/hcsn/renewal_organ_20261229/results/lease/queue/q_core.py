"""Frozen memory-field child. Pulses and blank reads only, no linguistic data."""
import hashlib,sys,os,io,tempfile,json
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
PINS={
    "hepta_hcsn_leased_stem_v1.npz": "a6033e935f82dbb06b7c54c66f9ec9e7103404314e0f5670a09ebcc216f5614e",
    "native31.so": "b904368062925df70beee2f3d72a45f7308986298a0a6b179fc8948987ed25b1",
    "hia_kernel.py": "1401a4eec111d49e335221090e362cff11a616df32ffe3b7f948d4d9d36650ad",
    "build.json": "5aad625f74bf98bf69ffe48339ed93c1fc4155b66557db9212298d019878e761",
    "affine_step.hepta": "f5bd27856831b3f09643ed2897585c1ba13e3f96a7589b8220411c8e249d945f",
    "grid_stem.py": "4ba34f59b8dcdbf5e5536ca2f840201d121080bbc2226d4b5856b21a915de185"
}
W=np.array([[0,0,0,0,0,0,0,0,0,0,0,-0.2227497547864914,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0.7681596875190735,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,-0.0036796785425394773,0.003799660596996546,0.0008396420162171125,-0.0007715882966294885,0,0,0.0000162601463671308],[-0.0475405752658844,0,0,0,0,0,0,0,0.07549987733364105,0,0,0.06948937475681305,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0.8000442385673523,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0.003086851676926017,-0.003157317638397217,-0.0005174825200811028,0.0006643013330176473,0,0,0.000010888164979405701]],dtype=float)
FEATURES='d60858f5036631a489e55ec32538be20f77026abb545464b3bfa197aa4292475'
SPEC='b84f6732f78a7add3530bcb2e9d048a3a62c8335e81a8b4c74709a3df0605756'
def sha(item):return hashlib.sha256(item).hexdigest()
def need(q,msg):
    if not q:raise ValueError(msg)
def pulse(v):
    x=np.zeros(32)
    if v is not None:x[1]=2*v-1
    return x
def signs(code,bits):
    prev=(code>>1)&1
    return np.array([2*(code&1)-1,2*prev-1])
def load(base,tmp):
    src=base/'grid31replay1'
    for n,d in PINS.items():
        r=(base if n.endswith(('.npz','.so'))else src)/n
        b=r.read_bytes()
        need(sha(b)==d,n)
        if not n.endswith('.npz'):(tmp/('affine_step.so'if n.endswith('.so')else n)).write_bytes(b)
    sys.path.insert(0,str(tmp))
    from hia_kernel import NativeAffineStep
    from grid_stem import load_core
    core=load_core(base/'hepta_hcsn_leased_stem_v1.npz')
    need(np.array_equal(W,W.astype('<f4'))and not W[:,68:70].any(),'F32')
    return Core(core,NativeAffineStep(tmp))
class Core:
    def __init__(self,c,k):
        self.c=c;self.k=k
        self.rates=c['rates'];self.weights=c['memory_weights']
        self.before=np.full((2,64),.5),np.full((2,64),.5),np.full((4,15),.5)
    def tick(self,prev,val,dt):
        from grid_stem import affine_coefficients
        c,k=self.c,self.k
        b,a,m=(v.copy()for v in prev)
        def dense(t,x):
            return c[t+'.weight']@x+c[t+'.bias']
        h=dense('input_projection',pulse(val))
        for i in (0,1):
            r='blocks.%d.'%i
            u=h/np.sqrt(1.e-6+np.mean(h*h))
            q=affine_coefficients(dense(r+'drive',u),dense(r+'time',u),.05,1.)
            b[i],a[i]=k.step(b[i],a[i],q)
            mix=6*(b[i]-.375)/(1+np.exp(-np.clip(dense(r+'gate',u),-700,700)))
            h=h+2**-.5*dense(r+'out',mix)
        z=-dt*self.rates
        bc=lambda v:np.broadcast_to(v,m.shape)
        tap=bc(b[1,:4,None])
        m,_=k.step(m,tap,dict(db=bc(np.exp(z)),g=bc(-np.expm1(z)),rb=bc(0.),da=bc(0.),ra=bc(0.)))
        feat=np.r_[h,2.*(m@self.weights-.5),0.,1.,1.]
        return (b,a,m),feat
    def history(self):
        from grid_stem import run
        self.rows=[];self.F=[];self.Y=[]
        jobs=[(self.before,[])]
        for d in range(1,9):
            nxt=[];snap=[]
            for j,(state,old)in enumerate(jobs):
                for bit in range(2):
                    a,f=self.tick(state,bit,1.)
                    b,x=self.tick(a,None,1.)
                    pair=old+[a[0][1,:4],b[0][1,:4]]
                    nxt.append((b,pair));self.F.append(x);self.Y.append(signs(2*j+bit,d))
                    snap.append(pair)
            self.rows.append(np.asarray(snap));jobs=nxt
        self.F=np.asarray(self.F);self.Y=np.asarray(self.Y)
        return (sha(self.F.astype('<f8').tobytes()),sha(self.Y.astype('<i2').tobytes()))
    def replay(self,code,n,elapsed):
        obs=[];xs=[]
        q=self.before
        for i,dt in enumerate(elapsed):
            bit=(code>>(n-i//2-1))&1 if not i%2 else None
            q,x=self.tick(q,bit,float(dt))
            xs.append(x)
            if i%2:obs.append(W@x)
        return np.array(obs),np.array(xs)
