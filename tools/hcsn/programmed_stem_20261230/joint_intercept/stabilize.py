"""Canonical physical ablation: write the disconnected carrier column exactly to zero."""
from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from patch import init,sha,BLOCK,choose,describe,need
from calibrated import revised as initial
from matching import original,project

def revised(block,obj,mode,slot):
    z=initial(block,obj,mode,slot)
    if mode=="nobias":
        col=slot[2]*128+slot[0]
        need(float(abs(z["out.weight"][:,col]).max())<1e-8)
        z["out.weight"][:,col]=0
    return z

def run(work):
    import numpy as np
    obj,spec,K,A=init(work)
    P=2*obj[1][BLOCK].astype("f8").reshape(20,128,28)-1
    slot=choose(P)
    anchor=original(work,obj,spec,K)
    previous=json.loads((D/"CALIBRATED.json").read_bytes())
    out={}
    for mode in ("nobias","unit","guard"):
        edit=revised(anchor,obj,mode,slot)
        values=describe(anchor,edit)
        if mode=="nobias":
            copy={k:v.copy() for k,v in anchor.items()}
            need(values==describe(copy,revised(copy,obj,mode,slot)),"write stability")
            del copy
            out[mode]=dict(edits=values,matching=project(A,obj,edit,("nominal","2")))
        else:
            need(values==previous[mode]["edits"],"changed real branch")
            out[mode]=previous[mode]
        del edit
    return out

if __name__=="__main__":print(json.dumps(run(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))
