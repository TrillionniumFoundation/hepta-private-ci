"""Write seven ACT decoders into one physical HCSN trunk. CPU, no labels or fitting."""
from hashlib import sha256
import math
from pathlib import Path
import sys
import numpy as np

from . import scale_replay as r
from .scale_cold import load_manifest
from .scale_visit_dense import dense_history

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from policy import CELLS
from pixel_policy import WEIGHTS

ROLES=tuple(CELLS)+("android",)
J=len(ROLES)
LOW,HIGH=-12288,4096
GAIN=.65/16384.
BIAS=.30


def tables():
    assert J==7
    matrix=np.zeros((J,32))
    norms=np.ones_like(matrix)
    for i,name in enumerate(ROLES):
        if name=="android":
            matrix[i,:len(WEIGHTS)]=WEIGHTS
            norms[i,[1,2,10,13]]=[100,100,3,92]
        else:
            matrix[i,:len(CELLS[name].w)]=CELLS[name].w
            norms[i,15]=63
    return matrix,norms


MATRIX,NORMS=tables()


def event(role,features):
    i=ROLES.index(role)
    dims=len(WEIGHTS) if role=="android" else len(CELLS[role].w)
    if len(features)!=dims or any(type(v)!=int for v in features):
        raise ValueError("typed inputs")
    x=np.zeros(32,dtype=np.float64)
    x[:dims]=features
    if np.any(x<0) or np.any(x>NORMS[i]):
        raise ValueError("input out of profile")
    x/=NORMS[i]*5
    x[-1]=math.sqrt(1.-x@x)
    return x.astype("<f4")


def digest(w,program):
    h=sha256()
    for spec in program.specs:
        h.update(w[spec.name])
    return h.hexdigest()


def write(parent,c):
    # Reserve seven slots. The other d-7 rows are DCT synthesis columns,
    # scaled to keep RMS exactly 1/8 before the F32 write.
    d=c.width
    n=d-J
    if n<32:
        raise ValueError("insufficient width")
    col=np.arange(32,dtype=float)
    proj=np.zeros((d,32))
    proj[:n]=np.cos(np.pi/n*(np.arange(n)[:,None]+.5)*col[None,:])*math.sqrt(2./n)
    proj[:,0]/=math.sqrt(2)
    proj*=math.sqrt(d)/8
    r.require(np.allclose(proj.T@proj,np.eye(32)*(d/64),atol=2.e-11),"Gram")
    w=dict(parent)
    w["input_projection.weight"]=proj.astype("<f4")
    r.require(not parent["input_projection.bias"].any(),"input bias")
    for site in ("drive","gate","time"):
        key="blocks.0."+site
        for kind in ("weight","bias"):
            name=key+"."+kind
            w[name]=parent[name].copy()
            w[name][:J]=0
    # Right inverse of the scaled isometry on the unit sphere.
    matrix=5*NORMS*MATRIX
    driver=matrix@proj.T*(64./d)*math.sqrt(1./64+c.rms_eps)*GAIN
    w["blocks.0.drive.weight"][:J]=driver
    w["blocks.0.drive.bias"][:J]=BIAS
    for l in range(c.layers):
        name="blocks.%d.out.weight"%l
        w[name]=parent[name].copy()
        w[name][-J:]=0
        r.require(not parent[name.replace("weight","bias")][-J:].any(),"out bias")
    w["blocks.0.out.weight"][-J:,:J]=np.eye(J)/c.effective_residual_scale
    # Every ACT child replaces just its ACT0 row. Batch all seven row products.
    heads=np.eye(d,dtype="<f4")[-J:].copy()
    w["heads.ACT.weight"]=parent["heads.ACT.weight"].copy()
    w["heads.ACT.weight"][0]=heads[0]
    r.require(w["heads.ACT.bias"][0]==0,"readout bias")
    return w,heads


def codebook():
    vals=np.arange(LOW,HIGH+1,dtype=np.float64)
    v=(BIAS+GAIN*vals).reshape(-1,1,1)
    y=3*(r.flow(v,np.zeros_like(v)).ravel()-.375)
    r.require(np.min(np.diff(y))>0,"nonmonotone")
    return y


BOOK=codebook()
SEP=float(np.diff(BOOK).min())


def decode(y):
    y=np.asarray(y,dtype=float)
    if not np.isfinite(y).all():
        raise ValueError("bad latent")
    index=np.searchsorted((BOOK[1:]+BOOK[:-1])/2,y)
    error=np.abs(BOOK[index]-y)
    if (error>=.45*SEP).any():
        raise ValueError("outside numerical readout tolerance")
    return index+LOW,error


def forward(w,heads,config,keys,chunk=128):
    scores={}
    counts={role:0 for role in ROLES}
    max_error=0.
    changed=0
    worst=0.
    checks=sha256()
    for k in range(0,len(keys),chunk):
        batch=keys[k:k+chunk]
        x=np.stack([event(role,f) for role,f in batch])
        ix=np.array([ROLES.index(a) for a,_ in batch])
        # Each candidate is one independent event. No across-candidate statistics.
        h=dense_history(w,config,x[:,None])[:,0]
        all_outputs=h@heads.T
        out=all_outputs[np.arange(len(ix)),ix]
        checks.update(out.astype("<f4"))
        infer,error=decode(out)
        for (role,f),s,er in zip(batch,infer,error,strict=True):
            scores[(role,f)]=int(s)
            # Independent measurement, never used as decoded output or a fallback.
            truth=int(MATRIX[ROLES.index(role),:len(f)]@np.array(f))
            changed+=int(truth!=s)
            worst=max(worst,abs(int(s)-truth))
            max_error=max(max_error,float(er))
            counts[role]+=1
    info=dict(counts=counts,physical_events=len(keys),output_sha256=checks.hexdigest(),
              mismatch=changed,largest_wrong_score=worst,maximum_numerical_error=max_error,
              min_book_gap=SEP,maximum_fraction_of_gap=max_error/SEP,
              input_without_role_score=True,full_matrix_layers=config.layers)
    return scores,info


def build(root,report,scale):
    p=r.program_for(scale)
    parent,_=load_manifest(root/scale,report["scales"][scale],p)
    w,heads=write(parent,p.config)
    edited={k:int(np.count_nonzero(v!=parent[k])) for k,v in w.items() if v is not parent[k]}
    info=dict(scale=scale,template_sha256=digest(w,p),changed=sum(edited.values()),by_tensor=edited,
              roles=list(ROLES),act0_f32_sha256={role:r.digest(row) for row,role in zip(heads,ROLES)})
    return w,heads,p.config,info
