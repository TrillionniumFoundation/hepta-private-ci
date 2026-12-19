"""Finite edits in a fixed three-layer active QVI log-channel network.

Only D of layer zero is edited. Every downstream parameter and any old head
stay fixed. Guards are global matrix constraints, not local derivatives.
Floating residuals are reported; algebraic risk preservation is not a claim
that all spike/renewal statistics or raw nonlinear heads are preserved.
"""
import numpy as np
import log_chart

PINV_RCOND=1e-12
ORTHOGONALITY_TOLERANCE=1e-12

class DomainError(ValueError):
    pass

def matrix(value,name,allow_empty_columns=False):
    a=np.asarray(value,dtype=np.float64)
    if (a.ndim!=2 or a.shape[0]==0 or (a.shape[1]==0 and not allow_empty_columns)
        or not np.isfinite(a).all()):
        raise DomainError(name+" must be a finite matrix of the required shape")
    return a

def vector(value,size,name):
    a=np.asarray(value,dtype=np.float64)
    if a.shape!=(size,) or not np.isfinite(a).all():
        raise DomainError(name+" has incompatible shape or nonfinite values")
    return a

def layers_checked(layers):
    if len(layers)!=3:
        raise DomainError("This package implements exactly three fixed layers")
    answer=[];previous=None
    for index,layer in enumerate(layers):
        B=matrix(layer["B"],"B");D=matrix(layer["D"],"D")
        if B.shape!=D.shape or (previous is not None and B.shape[1]!=2*previous):
            raise DomainError("Layer matrices have incompatible dimensions")
        m=B.shape[0]
        answer.append({"B":B,"D":D,"b":vector(layer["b"],m,"b"),
                       "d":vector(layer["d"],m,"d")})
        previous=m
    return answer

def head_checked(head,cells):
    Hc=matrix(head["H_call"],"H_call")
    Hp=matrix(head["H_risk"],"H_risk")
    if Hc.shape!=Hp.shape or Hc.shape[1]!=cells:
        raise DomainError("Head channel blocks have incompatible dimensions")
    return {"H_call":Hc,"H_risk":Hp,"bias":vector(head["bias"],Hc.shape[0],"head_bias")}

def forward(layers,X,head=None):
    """Recompute the actual nonlinear network, including all downstream q.

    No cached baseline q is reused to force numerical risk preservation.
    The input of each later layer is [log_call; risk_logit] of the previous one.
    """
    layers=layers_checked(layers);current=matrix(X,"X")
    if current.shape[0]!=layers[0]["B"].shape[1]:
        raise DomainError("Input dimension differs from layer zero")
    states=[]
    for index,layer in enumerate(layers):
        with np.errstate(over="ignore",invalid="ignore"):
            q=layer["B"]@current+layer["b"][:,None]
            v=layer["D"]@current+layer["d"][:,None]
            primitive=log_chart._primitives(q)
            call=primitive["log_f"]-v
            risk=primitive["risk_logit"]
            channels=np.vstack((call,risk))
        if not all(np.isfinite(value).all() for value in (q,v,call,risk,channels)):
            raise DomainError("Network state is outside the finite log-domain")
        states.append({"layer":index,"input":current,"log_z":q,
                       "log_decay":v,"log_call":call,"risk_logit":risk,
                       "channels":channels})
        current=channels
    output={"layers":states,"terminal_channels":current}
    if head is not None:
        h=head_checked(head,layers[-1]["B"].shape[0])
        with np.errstate(over="ignore",invalid="ignore"):
            logits=h["H_call"]@states[-1]["log_call"]+h["H_risk"]@states[-1]["risk_logit"]+h["bias"][:,None]
        if not np.isfinite(logits).all(): raise DomainError("Old head output is nonfinite")
        output["old_head_logits"]=logits
    return output

def guard_and_propagation(layers,head=None,protect_old_head=True):
    """Build A_guard R=0 and G_j for Delta log_call_j=G_j R x."""
    layers=layers_checked(layers)
    first_cells=layers[0]["B"].shape[0]
    propagation=[np.eye(first_cells)]
    blocks=[];labels=[]
    previous_cells=first_cells
    for index in (1,2):
        B_call=layers[index]["B"][:,:previous_cells]
        D_call=layers[index]["D"][:,:previous_cells]
        blocks.append(B_call@propagation[-1])
        labels.append("risk_layer_"+str(index))
        propagation.append(-D_call@propagation[-1])
        previous_cells=layers[index]["B"].shape[0]
    if protect_old_head:
        if head is None: raise DomainError("A fixed old head is required for its guard")
        h=head_checked(head,previous_cells)
        blocks.append(h["H_call"]@propagation[-1])
        labels.append("old_log_linear_head")
    A=np.vstack(blocks)
    if not np.isfinite(A).all() or not all(np.isfinite(G).all() for G in propagation):
        raise DomainError("Guard or propagation matrices are nonfinite")
    return {"guard":A,"guard_blocks":blocks,"guard_labels":labels,
            "propagation":propagation,"protect_old_head":bool(protect_old_head)}


def _svd_geometry(A,rcond):
    U,s,Vh=np.linalg.svd(A,full_matrices=True)
    cutoff=float(rcond*s[0]) if s.size else 0.
    rank=int(np.sum(s>cutoff));null=Vh[rank:].T
    return {"projector":null@null.T,"null_basis":null,"singular_values":s,
            "retained_rank":rank,"cutoff":cutoff,
            "discarded_nonzero_singular_values":s[(s>0)&(s<=cutoff)]}

def solve_two_sided_ridge(X,target,guard,Q=None,ridge=0.25,rcond=PINV_RCOND):
    """Solve constrained squared error with an SVD-retained guard nullspace.

    The constant ||(I-P_left)T||^2 stays in the objective. Positive ridge
    uses the full projected input S; only ridge=0 uses input truncated SVD.
    Input Sdag and its row residual are retained-subspace diagnostics when
    ridge>0, not a declaration of geometric impossibility in the original S.
    """
    X=matrix(X,"X");T=matrix(target,"target");A=matrix(guard,"guard")
    d,n=X.shape;m=T.shape[0]
    if T.shape[1]!=n or A.shape[1]!=m:
        raise DomainError("Target, input and guard dimensions differ")
    Q=np.empty((d,0)) if Q is None else matrix(Q,"Q",allow_empty_columns=True)
    if Q.shape[0]!=d or Q.shape[1]>d: raise DomainError("Q dimensions differ")
    if Q.shape[1] and np.linalg.norm(Q.T@Q-np.eye(Q.shape[1]),ord=2)>ORTHOGONALITY_TOLERANCE:
        raise DomainError("Q must have orthonormal columns")
    ridge=float(ridge);rcond=float(rcond)
    if not np.isfinite(ridge) or ridge<0 or not np.isfinite(rcond) or not 0<rcond<1:
        raise DomainError("Invalid ridge or SVD threshold")
    left=_svd_geometry(A,rcond);PL=left["projector"]
    PR=np.eye(d)-Q@Q.T;S=PR@X;TL=PL@T
    U,s,Vh=np.linalg.svd(S,full_matrices=False)
    cutoff=float(rcond*s[0]) if s.size else 0.
    retained=s>cutoff;inverse_s=np.zeros_like(s);inverse_s[retained]=1/s[retained]
    Sdag=(Vh.T*inverse_s)@U.T
    with np.errstate(over="ignore",invalid="ignore"):
        if ridge==0:
            R=TL@Sdag;method="two_sided_truncated_svd"
        elif n<=d:
            R=np.linalg.solve(S.T@S+ridge*np.eye(n),TL.T).T@S.T
            method="two_sided_ridge_dual"
        else:
            R=np.linalg.solve(S@S.T+ridge*np.eye(d),S@TL.T).T
            method="two_sided_ridge_primal"
        residual=R@X-T;left_unreachable=T-TL;row_unreachable=TL-TL@Sdag@S
        gradient=PL@(residual@X.T+ridge*R)@PR
        guard_residual=A@R;protection=R@Q;projection_residual=R-PL@R@PR
        objective=float(np.sum(residual*residual)+ridge*np.sum(R*R))
        projected_objective=float(np.sum((R@S-TL)**2)+np.sum(left_unreachable**2)+ridge*np.sum(R*R))
    if (not all(np.isfinite(value).all() for value in
        (R,residual,left_unreachable,row_unreachable,gradient,guard_residual,protection,projection_residual))
        or not np.isfinite(objective) or not np.isfinite(projected_objective)):
        raise DomainError("Ridge edit or diagnostics are nonfinite")
    return {"R":R,"left_projector":PL,"left_null_basis":left["null_basis"],
        "right_projector":PR,"projected_inputs":S,"projected_target":TL,
        "input_pseudoinverse":Sdag,"target_residual":residual,
        "left_unreachable_target":left_unreachable,"retained_input_row_residual":row_unreachable,
        "guard_residual":guard_residual,"right_protection_residual":protection,
        "two_sided_projection_residual":projection_residual,"projected_normal_residual":gradient,
        "objective":objective,"objective_with_left_constant":projected_objective,
        "ridge":ridge,"method":method,"rcond":rcond,
        "guard_singular_values":left["singular_values"],"guard_cutoff":left["cutoff"],
        "guard_retained_rank":left["retained_rank"],"left_nullity":m-left["retained_rank"],
        "guard_discarded_nonzero_singular_values":left["discarded_nonzero_singular_values"],
        "input_singular_values":s,"input_cutoff":cutoff,"input_rank_at_cutoff":int(np.sum(retained)),
        "input_below_diagnostic_cutoff_singular_values":s[(s>0)&(~retained)],
        "input_truncation_used":bool(ridge==0),
        "input_row_residual_scope":"Residual relative to the declared TSVD input projector; not an original-matrix infeasibility proof.",
        "guard_projection_scope":"Nullspace of the SVD-retained guard model; original A@R is checked separately.",
        "retained_guard_forces_zero":bool(left["retained_rank"]==m)}

def apply_first_layer_edit(layers,R,scale=1.0):
    layers=layers_checked(layers);R=matrix(R,"R")
    if R.shape!=layers[0]["D"].shape: raise DomainError("Edit shape differs from layer-zero D")
    scale=float(scale)
    if not np.isfinite(scale) or not 0<=scale<=1: raise DomainError("Path scale must lie in [0,1]")
    answer=[{key:value.copy() for key,value in layer.items()} for layer in layers]
    with np.errstate(over="ignore",invalid="ignore"):
        answer[0]["D"]=answer[0]["D"]-scale*R
    if not np.isfinite(answer[0]["D"]).all(): raise DomainError("Edited weight is nonfinite")
    return answer

def predicted_call_changes(propagation,R,X,scale=1.0):
    R=matrix(R,"R");X=matrix(X,"X")
    if R.shape[1]!=X.shape[0]: raise DomainError("Edit and input dimensions differ")
    scale=float(scale)
    if not np.isfinite(scale): raise DomainError("Scale must be finite")
    if len(propagation)!=3: raise DomainError("Three propagation matrices are required")
    matrices=[matrix(G,"G") for G in propagation]
    if any(G.shape[1]!=R.shape[0] for G in matrices):
        raise DomainError("Propagation matrices and edit rows differ")
    with np.errstate(over="ignore",invalid="ignore"):
        base=scale*(R@X)
        changes=[G@base for G in matrices]
    if not np.isfinite(base).all() or not all(np.isfinite(value).all() for value in changes):
        raise DomainError("Predicted finite Call changes are outside floating range")
    return changes



