from pathlib import Path
import sys,json,hashlib
D=Path(__file__).resolve().parent
E=D.parent
sys.path[:0]=[str(D),str(E),str(E/"joint_transport")]
from coordinates import physical,sha,require
TOP=14.
NBINS=5
ACT=15
LOW=-10.
CUTOFF=.001
# Duration unit 2^-13; a zero event is a distinct no-op token.
TICKS=(1,16,256,2048,16384)
def load(work):
    sys.path.insert(0,str(work/"np"))
    import numpy as np
    for file in (D/"DEP.sha256",E/"joint_transport/REVIEW.sha256"):
        for line in file.read_text().splitlines():
            pin,name=line.split()
            require(sha((file.parent/name).read_bytes())==pin,"source")
    layout,P,_,proof=physical(work)
    raw=(P["linked"].reshape(-1,2).sum(axis=1)//2+1).astype("u1")
    rng=np.random.default_rng(12968)
    duration=rng.integers(0,6,size=len(raw),dtype="u1")
    code=np.where(duration==5,ACT,raw*5+duration).astype("u1")
    panels={"physical_"+str(n):code[:n].copy() for n in (256,2048,32768)}
    # Stress controls: extremely small positive updates, long invisible prefix,
    # and a hidden plateau ending at a high-curvature range of the scale response.
    panels["micro"]=np.zeros(65536,"u1")
    for label,x in [("early_plus",14),("early_minus",4)]:
        panels[label]=np.r_[np.full(8192,x,"u1"),np.full(2048,5,"u1")]
    panels["switch"]=np.r_[np.full(8192,4,"u1"),np.full(736,14,"u1")]
    return panels,dict(readout=proof["linked"]["page"],matrix=proof["linked"]["matrix"],
            mismatch=proof["linked"]["mismatches"],levels=[int(v) for v in np.bincount(raw)],
            panel={k:dict(n=len(v),active=int((v!=ACT).sum()),sha=sha(v)) for k,v in panels.items()})

def real_parameters():
    import numpy as np
    from stem import advance
    x=np.array([-.8,0.,.8])
    y=.825-x
    hit=(.625+.5*y)*np.exp(-2*y)
    lam=.5+hit
    e=.5/lam
    b,a=advance(x,.375,.5,1.e3)
    require(abs(a-e).max()<1e-14)
    return lam,e,b,hit*(3/16)

def atom(dtype):
    import numpy as np
    l,e,b,k=real_parameters()
    return np.column_stack((np.repeat(l,5),np.repeat(e,5),np.repeat(b,5),
              np.repeat(k,5),np.tile(np.array(TICKS)/8192.,3))).astype(dtype)

def powers(n,dtype):
    import numpy as np
    return np.exp2(np.linspace(LOW,LOW+TOP,n)).astype(dtype)

def explain():
    import numpy as np,math
    l,e,b,h=real_parameters()
    r=(3-math.sqrt(5))/2
    t=3-r
    c=(r-r*r)*math.exp(-r)-(t-t*t)*math.exp(-t)
    spread=max(e.max(),.5)-min(e.min(),.5)
    return dict(rate=l.tolist(),level=e.tolist(),steady=b.tolist(),coupling=h.tolist(),
           rate_gap=spread,curvature_factor=c,absolute_second_derivative_upper=c*spread,
           uniform_linear_interpolation={str(k):float((TOP*math.log(2)/(k-1))**2*c*spread/8)
               for k in (9,33,65)},cutoff=20,discard_upper=float(math.exp(-20)*spread))
