"""Independent synthetic source review; no actual case/model data."""
import os, sys
sys.dont_write_bytecode = True
for _audit_var in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[_audit_var]="1"
import argparse, hashlib, json
from pathlib import Path
import numpy as np
from scipy.special import softmax
ap=argparse.ArgumentParser(description=__doc__)
ap.add_argument("--source-dir",required=True,type=Path)
root=ap.parse_args().source_dir.resolve()
def hashes():
    return {n:hashlib.sha256((root/n).read_bytes()).hexdigest()
            for n in ("path_probability_floor.py","newton_cg_refinement.py")}
before=hashes()
sys.path.insert(0,str(root))
import path_probability_floor as floor
import newton_cg_refinement as nc
h=np.array([[1.,.2,-.3,.1],[.2,1.1,.4,-.2],[-.1,.3,1.2,.2]])
p=np.array([[0.,0.,0.,1.]])
l=np.array([[1.3,0.,0.,0.],[.1,1.1,0.,0.],[-.2,.2,1.2,0.],[.1,0.,.1,1.4]])
q=l@l.T
z=np.array([[.3,-.5,.2,.6,-.1],[.1,.2,-.7,-.2,.8],[.4,.1,-.3,.2,-.5]])
y,s=np.array([0,3,0]),np.array([0,3])
problem=floor.prepare_problem(h,z,y,s,p,q)
v=np.arange(problem.reduced_hidden.shape[1]*2,dtype=float).reshape(-1,2)*.13-.2
d=np.random.default_rng(2026122042).normal(size=v.shape)
lam=17.
def oracle_gradient(point):
    current=z.copy()
    current[:,s]+=h@(problem.lift@point)
    probabilities=softmax(current,axis=1)[:,s]
    shift=probabilities.copy()
    shift[np.arange(len(y)),[0,1,0]]-=1.
    return point+lam*problem.lift.T@(h.T@shift),probabilities
og,ps=oracle_gradient(v)
gg=v+lam*floor.grouped_loss_gradient(problem,v)[1]
pt=nc.writable_probabilities(problem,v)
cov=np.stack([np.diag(row)-np.outer(row,row) for row in ps])
a=problem.reduced_hidden
dense=np.eye(v.size)+lam*np.einsum("ta,tb,tcd->acbd",a,a,cov).reshape(v.size,v.size)
hv=nc.hessian_vector(a,pt,lam,d)
expected=(dense@d.ravel()).reshape(v.shape)
eps=1e-5
fd=(oracle_gradient(v+eps*d)[0]-oracle_gradient(v-eps*d)[0])/(2*eps)
checks={
 "grouped_vs_original_gradient_max_abs":float(np.max(np.abs(gg-og))),
 "p_vs_original_full_vocabulary_max_abs":float(np.max(np.abs(pt-ps))),
 "hvp_vs_dense_max_abs":float(np.max(np.abs(hv-expected))),
 "hvp_vs_gradient_finite_difference_relative":float(np.linalg.norm(hv-fd)/max(1.,np.linalg.norm(hv))),
 "jacobi_vs_dense_diagonal_max_abs":float(np.max(np.abs(nc.jacobi_diagonal(a,pt,lam).ravel()-np.diag(dense)))),
 "dense_hessian_minimum_eigenvalue":float(np.linalg.eigvalsh(dense)[0]),
}
assert checks["grouped_vs_original_gradient_max_abs"]<1e-12
assert checks["p_vs_original_full_vocabulary_max_abs"]<1e-13
assert checks["hvp_vs_dense_max_abs"]<1e-11
assert checks["hvp_vs_gradient_finite_difference_relative"]<1e-7
assert checks["jacobi_vs_dense_diagonal_max_abs"]<1e-11
assert checks["dense_hessian_minimum_eigenvalue"]>=1-1e-12
M=102*np.array([[1.,10.],[10.,101.]])
g=np.array([[1.],[-1.]])
diag=np.diag(M)[:,None]
one,_,r1=nc.pcg_direction(g,diag,lambda x:M@x,relative_residual=.25,max_iterations=1)
two,_,r2=nc.pcg_direction(g,diag,lambda x:M@x,relative_residual=.25,max_iterations=2)
assert one is None and not r1["accepted"]
assert two is not None and r2["accepted"]
checks["pcg_unqualified_one_step_rejected"]=r1
checks["pcg_two_step_accepted"]=r2
tiny=floor.prepare_problem(np.ones((1,1)),np.array([[-80.,0.,0.]]),np.array([0]),np.array([0]))
tp=nc.writable_probabilities(tiny,np.zeros((1,1)))
lost=floor.grouped_loss_gradient(tiny,np.zeros((1,1)))[2][0,0]+1.
assert tp[0,0]>0 and lost==0.
checks["tiny_target_probability"]=float(tp[0,0])
checks["gradient_plus_onehot_loses_probability"]=True
vzero,rzero=nc.refine_inner(problem,v,lam,floor.grouped_loss_gradient,max_steps=0)
assert np.array_equal(vzero,v) and not rzero["converged"]
assert rzero["counts"]["grouped_loss_gradient_evaluations"]==1
checks["zero_step_budget_status"]=rzero["status"]
extreme=floor.prepare_problem(np.ones((1,1)),np.zeros((1,4)),np.array([0]),np.array([0,1,2]))
vx=np.array([[0.,1e18,1e18]])
ux,rx=nc.refine_inner(extreme,vx,1.,floor.grouped_loss_gradient,max_steps=1)
assert np.array_equal(ux,vx) and not rx["converged"]
assert rx["status"]=="numerical_refinement_rejection"
checks["finite_extreme_probability_numeric_rejection"]=rx
calls=0
def broken_hvp(x):
    global calls
    calls+=1
    if calls==2:
        raise FloatingPointError("independent synthetic failure after one completed CG step")
    return M@x
bad,_,rb=nc.pcg_direction(g,diag,broken_hvp,relative_residual=.25,max_iterations=2)
assert bad is None and not rb["accepted"]
assert rb["iterations"]==2 and rb["completed_iterations"]==1
checks["failed_pcg_preserves_progress"]=rb
checks["failed_pcg_hvp_calls_observed"]=calls
assert hashes()==before
print(json.dumps({
 "schema":"pft.independent-newton-cg-source-review.v1",
 "passed":True,
 "scope":"Synthetic original-full-vocabulary curvature and bounded-control checks only",
 "source_sha256":before,"sources_unchanged":True,
 "actual_matrix_or_model_inputs_read":0,"model_forwards":0,
 "torch_imported":"torch" in sys.modules,"checks":checks
},indent=2,allow_nan=False))

