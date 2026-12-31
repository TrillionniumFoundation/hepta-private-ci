from pathlib import Path
import sys,hashlib,json
D=Path(__file__).resolve().parent
W=D.parent.parent/"work"/"joint_persist"
sys.path[:0]=[str(D),str(W/"source"),str(W.parent/"np")]

def need(ok,msg="invariant"):
    if not ok:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def bind():
    root=W/"source"
    for path,pin in json.loads((D/"UPSTREAM.json").read_text())["fixed"].items():
        need(sha((root/path).read_bytes())==pin,path)
bind()
from tools.hcsn.task_edit_20261230_r2 import model,tasks
import numpy as np
need(np.__version__=="2.3.5","fixed scientific runtime")
def load():
    return model.CLOCK.load_cells()

def rates(cell,value):
    c=cell.config
    x=np.zeros(32);x[0]=value
    h=cell.core["input_projection.weight"]@x+cell.core["input_projection.bias"]
    u=h/np.sqrt(np.mean(h*h)+c.rms_eps)
    v,bias=(cell.core["blocks.0."+k+".weight"]@u+cell.core["blocks.0."+k+".bias"] for k in ("drive","time"))
    return model.affine_coefficients(v,bias,c.dt_min,c.dt_max)

def equilibrium(cells):
    q=rates(cells["fast"],1)
    a=q["ra"]/(1-q["da"])
    b=(q["g"]*a+q["rb"])/(1-q["db"])
    delta=b[0]-b[1],a[0]-a[1]
    return np.tile(delta,2)

def compact(cells,stream):
    # Exact algebraic projection for old-data exploration and cross-checks only.
    # No 32-D distractor can enter the frozen cores' first projections.
    need(stream.ndim==2 and np.isin(stream,[-1,1]).all())
    x=np.pad(stream,((0,0),(0,1)))
    n=x.shape[0];columns=[]
    for cell in cells.values():
        need(not np.any(cell.core["input_projection.weight"][:,1:]))
        rows=[rates(cell,i) for i in (-1,0,1)]
        db,g,rb,da,ra=[np.array([r[k][:2] for r in rows]) for k in ("db","g","rb","da","ra")]
        b=a=np.full((n,2),.5)
        for row in x.T:
            t=row.astype('i4')+1
            b,a=db[t]*b+g[t]*a+rb[t],da[t]*a+ra[t]
        columns.extend([b[:,0]-b[:,1],a[:,0]-a[:,1]])
    decay=model.ObservationBank(cells).decays
    v=np.zeros((n,4))
    for row in x.T:v=decay*v+(1-decay)*row[:,None]*[1,-1,1,-1]
    return np.column_stack(columns),v
