"""A single scalar HMM belief as an additional readout coordinate."""
from belief_train import *
import itertools
def inputs(src):
    rows=[json.loads(s)for s in gzip.decompress(checked(src/'TRAIN_EPISODES.jsonl.gz',TRAIN)).splitlines()]
    x=np.array([[1 if u=='+'else -1 for u in r['observations']]for r in rows],dtype='i1')
    require(all(set(r['observations'])<={'+','-'}for r in rows)and x.shape==(384,64),'inputs')
    return x
def raw_mean(x,p,h):
    # m = E[z | x], with z in {-1,+1}. Prior mean at t=0 is zero.
    m=np.zeros(len(x))
    for j in range(x.shape[1]):
        a=(1.-2*h)*m
        y=(2*p-1.)*x[:,j].astype(float)
        m=(a+y)/(1.+a*y)
    return m
def scalar(x,p,h):
    if h==0:
        # The naive mean may round exactly to 1, which destroys reversibility.
        return np.tanh(x.sum(1,dtype='i8')*(.5*np.log(p/(1-p))))
    return raw_mean(x,p,h)
GRID=list(itertools.product((.6,.75,.9),(0.,.02,.1,.3)))
def run_one(src,out):
    x=inputs(src)
    score,parts,mass=bank(x)
    naive=np.column_stack([raw_mean(x,*q)for q in GRID])
    record=dict(max_error=np.max(abs(naive-parts),axis=0).tolist(),sign_changes=((naive>0)!=(parts>0)).sum(0).tolist())
    compact=np.column_stack([scalar(x,*q)for q in GRID])
    e=float(np.max(abs(compact-parts)))
    require(e<2e-12,'scalar rerun')
    results={}
    for rep in ('hcsn','ewma'):
        a=System(src,rep)
        z=[]
        for i,(p,h)in enumerate(GRID):
            q=probe(a,compact[:,[i]])
            z.append(dict(p=p,h=h,**q))
            print(rep,i,q['proof']['lower'],q['certificate']['accepted'],flush=True)
        results[rep]=z
    save(out,'single_train.json',dict(grid=GRID,negative=record,delta=e,results=results))
