"""Read only signed symbols and physically recomputed frozen core features."""
from pathlib import Path
import sys,hashlib,json,os,time
D=Path(__file__).resolve().parent
E=D.parent
W=E.parent/"work"
A=E/"joint_belief_parts"
J=E/"joint_fact_memory"
B=W/"joint_belief_hia"
H=W/"lp25"/"held"
sys.path[:0]=[str(D),str(A),str(E/"joint_persist"),str(W/"np"),str(J)]
def need(ok,why="binding"):
    if not ok:raise ValueError(why)
def digest(b):return hashlib.sha256(b).hexdigest()
PINS={
    A/"FIELDS.json":"849b488607c24cde55ea0b90a0deb252a5283b3fcd491e6e743bae831d0df67b",
    A/"HOLDOUT.json":"1c2161ba629ad17832694129ef8394c304d238f500240466978f8d0dd4415a01",
    A/"parts.py":"54f2869be5db61a6ff90da793b3f6995fa1d00ae58720692da23e98cc56f4333",
    E/"joint_belief/inputs.py":"a3b916d32c24d65e43000745e86af91441fb931c460c003b615667d5bb8f3035",
    E/"joint_persist/contract.py":"d804afb6d4da78a065c68da47ed0ec45d00be7d4867b0878f00dc1f6befdb6c1",
    E/"joint_persist/UPSTREAM.json":"1d5731207defc5ca250cf1448954cec7a8318b82f6e1e6c7bd59c457459450e6",
    J/"asm.py":"bd7ef0769b10360b08bcbe51ccd8c77050e18ea2671d9f5a2f2346780a51396f",
    E/"action_native/probe.py":"368e7154d0f027e7a6f65e5b1a042e5633f3322041801e33ac588ef3777a3c1a",
    E/"action_native/DEPENDENCIES.json":"d6ecf468c04549bd84317aa3c4704c6e490c1145746e41d26b6f6460e59ad7ad"}
for path,pin in PINS.items():need(digest(path.read_bytes())==pin,path.name)
import numpy as np
import parts
from contract import compact,load,model
S=(0,4,24,25,48,49,51,55)
SIGNS=(1,-1,1,1,-1,-1,-1,-1)
BIND="hcsn_DMR"
Q=1<<48
TYPES=(28,10)
def collect():
    frozen=json.loads((A/"FIELDS.json").read_bytes())
    raw=frozen["cases"][BIND]["stored"]
    w=parts.get(raw,"<f4").reshape(2,60)
    need(digest(w.tobytes())=="30b50c6c27ce0d08457ae0fb30b8c909fc6f4170b03a5c8d4ce7fee150629ed5")
    need(np.array_equal(w[0],-w[1]))
    coef=w[1].astype(float)-w[0].astype(float)
    need(tuple(np.flatnonzero(coef))==S)
    coeff=coef[list(S)]
    need(tuple(np.sign(coeff))==SIGNS)
    mag=np.rint(abs(coeff)*(1<<29)).astype("<u8")
    need(np.array_equal(mag.astype(float)/(1<<29),abs(coeff)))
    bank=parts.get(frozen["bank"],"<f8").reshape(12,2)
    need(np.array_equal(bank,parts.field()))
    ph=np.rint(bank*100).astype("<u8")
    need(np.array_equal(ph.astype(float)/100,bank))
    data=mag.tobytes()+ph.tobytes()
    need(len(data)==256)
    return w,mag,ph,data
def features(cells,x):
    u,_=compact(cells,x)
    r=model.features(u)
    need(np.max(abs(r))<=1 and np.isfinite(r).all())
    return r
def reference(h,x,w):
    a,d=parts.observations(x)
    design=parts.design(h,(a,d),"DMR")
    return parts.prediction(design,w),a,d
def panels():
    rows=json.loads((A/"HOLDOUT.json").read_bytes())["rows"]
    need(len(rows)==6)
    for i,meta in enumerate(rows):
        with np.load(H/(str(i)+".npz"),allow_pickle=False) as c:x=c["x"]
        need(x.dtype==np.int8 and x.shape==(16384,meta["horizon"]) and x.shape[1] in (64,96,128))
        need(digest(x.tobytes())==meta["symbols"] and np.all(abs(x)==1))
        yield i,meta,x
def package(x,h):
    n=len(h)
    y=np.zeros((n,6+x.shape[1]),"<u8")
    z=h[:,[0,4]]
    y[:,:2]=z<0
    for i,bits in enumerate(TYPES):
        y[:,2+i*2:4+i*2]=np.rint(abs(z)*(1<<bits)).astype("<u8")
    y[:,6:]=x>0
    return y
def encode(x):
    return (json.dumps(x,sort_keys=True,allow_nan=False,indent=1)+"\n").encode()
if __name__=="__main__":
    w,c,p,b=collect()
    print(digest(b),c.tolist(),p.tolist())
    print(list(load()))
