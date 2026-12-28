"""Same seed, batch order and validation rule as experiment.py. Two HX contracts."""
import sys,json
from types import SimpleNamespace
from solution import contract,pair,PANELS,np,Path
import flow
import experiment
from scipy.interpolate import CubicHermiteSpline

def make(h,q,mode):
    def reference(x):
        return pair(h,q,x,panic=mode=="two_hits")
    grid=np.arange(5121)/1024
    c,p,dc,dp=reference(grid)
    curve=CubicHermiteSpline(grid,np.stack([c,p],1),np.stack([dc,dp],1),extrapolate=False)
    C,P,DC,DP=reference(flow.D)
    def shifted(x,exact=False):
        if mode=="tangent":
            return (flow.C0+DC*(x-flow.D),flow.P0+DP*(x-flow.D),DC,DP)
        if exact:
            c,p,d,e=reference(x)
        else:
            z=np.maximum(0.,x)
            if not np.all(z<=5.):
                raise FloatingPointError("lookup range")
            c,p=np.moveaxis(curve(z),-1,0)
            d,e=np.moveaxis(curve(z,1),-1,0)
        return c-C+flow.C0,p-P+flow.P0,d,e
    def run(kind,*args,kernel=None,**kwargs):
        return flow.run(kind,*args,kernel=lambda x:shifted(x,kernel is not None),**kwargs)
    return SimpleNamespace(KINDS=flow.KINDS,init=flow.init,run=run,exact=reference)

def main(panel,task):
    h,q=contract(**PANELS[panel])
    data=experiment.load_data(task,Path(__file__).resolve().parents[2]/"audio")
    rows=[]
    for seed in experiment.SEEDS:
        for mode,kind in (("put","hx"),("two_hits","hx"),("tangent","hx"),
                          ("put","no_call"),("put","no_panic"),("put","excitable")):
            experiment.flow=make(h,q,mode)
            r,_=experiment.single(task,data,kind,seed)
            for key in ("epochs","dev","total_s","train_s","shift"):
                r.pop(key)
            r['mode']=mode
            rows.append(r)
    return rows

if __name__=="__main__":
    print(json.dumps(main(*sys.argv[1:]),allow_nan=False,separators=(",",":")))
