"""Version 2. Restore logit units and remove neighboring query leakage."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from patch import BLOCK,GLOBAL,BIAS,GAIN,init,rewrite,choose,sha,need,describe
from matching import original,project

def revised(block,obj,mode,slot):
    import numpy as np
    if mode=="base":return block
    need(mode in ("unit","nobias","guard"))
    x=rewrite(block,obj,"no_intercept" if mode=="nobias" else "local",slot)
    _,_,Q,_,params=obj
    _,alpha,beta,_,_,original_bias=params
    q,_,j=slot
    row=j*128+q
    # alpha includes the query RMS factor: the summed tag readout in its own units is 84.
    norm=np.sqrt(13/2560+1.e-6)
    need(abs(alpha/norm-14)<1e-10 and abs(beta/norm-np.log(128))<1.e-10)
    if mode!="unit":
        y=np.zeros((128,32))
        tags=[12,13,14,15,16,31]
        y[:,tags]=alpha*(2*((BLOCK>>np.arange(6))&1)-1)
        y[:,20:27]=3*beta*(2*((np.arange(128)[:,None]>>np.arange(7))&1)-1)
        g=(y@Q[:,:32].T).astype("<f4")
        special=x["gate.weight"][row].copy()
        x["gate.weight"][:]=np.tile(g,(20,1))
        x["gate.weight"][row]=special
        x["gate.bias"][:]=original_bias-14*np.log(128)
    x["gate.bias"][row]=np.log(128)-84
    return x

def sweep(work):
    import numpy as np
    obj,spec,K,A=init(work)
    P=2*obj[1][BLOCK].astype("f8").reshape(20,128,28)-1
    slot=choose(P)
    block=original(work,obj,spec,K)
    out={}
    for mode,times in [
            ("unit",("nominal","2")),
            ("nobias",("nominal","2")),
            ("guard",("nominal","0","2","mixed","8"))]:
        w=revised(block,obj,mode,slot)
        out[mode]=dict(edits=describe(block,w),matching=project(A,obj,w,times))
        del w
    return out

if __name__=="__main__":
    from pathlib import Path
    import sys,json
    print(json.dumps(sweep(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2,allow_nan=False))
