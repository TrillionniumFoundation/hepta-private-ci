"""Conditional direct writing of 24 compact QVI controller/coupling weights.

For supplied target controls and full laws, all C/R/b columns are known. The
compiler computes an unconstrained minimum-change equality projection, then
checks a fixed weighted contraction domain and edit budget. Rejection means
this candidate was not accepted; it does not prove every constrained fit is
infeasible. No task targets or representation are learned by this module.
"""
from dataclasses import dataclass
import numpy as np


class CompilationRefused(ValueError):
    pass


@dataclass(frozen=True)
class Program:
    # Lower row: bias, x1, x2, own C, own R, self b.
    # Upper row: bias, own C, own R, self b, lower-0 b, lower-1 b.
    rows: np.ndarray

    def __post_init__(self):
        rows=np.array(self.rows,dtype=float,copy=True)
        if rows.shape!=(4,6) or not np.isfinite(rows).all():
            raise ValueError("A finite compact (4,6) program is required")
        rows.flags.writeable=False
        object.__setattr__(self,"rows",rows)

    def expand(self):
        drive=np.zeros((4,3));gains=np.zeros((4,2));links=np.zeros((4,4))
        for i in range(2):
            drive[i]=self.rows[i,:3]
            gains[i]=self.rows[i,3:5]
            links[i,i]=self.rows[i,5]
        for i in range(2,4):
            drive[i,0]=self.rows[i,0]
            gains[i]=self.rows[i,1:3]
            links[i,i]=self.rows[i,3]
            links[i,:2]=self.rows[i,4:6]
        return drive,gains,links

    def drive(self,inputs):
        inputs=np.asarray(inputs,dtype=float)
        if inputs.shape!=(2,) or not np.isfinite(inputs).all():
            raise ValueError("Two finite lower-layer input features required")
        weights,_,_=self.expand()
        return weights@np.r_[1.,inputs]


def from_expanded(drive,gains,links):
    drive,gains,links=np.asarray(drive),np.asarray(gains),np.asarray(links)
    rows=np.zeros((4,6))
    for i in range(2):rows[i]=np.r_[drive[i],gains[i],links[i,i]]
    for i in range(2,4):rows[i]=np.r_[drive[i,0],gains[i],links[i,i],links[i,:2]]
    program=Program(rows)
    if not all(np.array_equal(a,b) for a,b in zip(program.expand(),(drive,gains,links))):
        raise ValueError("Expanded parameters contain forbidden paths")
    return program


def evaluate(layer,program,inputs,laws):
    _,gains,links=program.expand()
    return layer.solve(program.drive(inputs),laws,gains,links)


def design_context(layer,inputs,laws,target_control):
    inputs=np.asarray(inputs,dtype=float)
    u=np.asarray(target_control,dtype=float)
    laws=layer.laws(laws)
    if (layer.count!=4 or inputs.shape!=(2,) or u.shape!=(4,)
            or not np.isfinite(inputs).all() or not np.isfinite(u).all()
            or np.any(abs(u)>=layer.limits)):
        raise CompilationRefused("Targets must be strictly inside the four-cell control box")
    local=[layer.local(i,float(u[i])) for i in range(4)]
    values=np.stack([law@v["fields"] for law,v in zip(laws,local)])
    boundaries=np.array([v["boundary"] for v in local])
    design=np.zeros((4,6))
    for i in range(2):design[i]=np.r_[1.,inputs,values[i],boundaries[i]]
    for i in range(2,4):design[i]=np.r_[1.,values[i],boundaries[i],boundaries[:2]]
    preactivation=layer.limits*np.arctanh(u/layer.limits)
    return design,preactivation


def weighted_row_bounds(layer,program,weights):
    weights=np.asarray(weights,dtype=float)
    if weights.shape!=(4,) or not np.isfinite(weights).all() or np.min(weights)<=0:
        raise ValueError("Four positive finite norm weights required")
    _,gains,links=program.expand()
    own=np.sum(np.abs(gains)*layer.value_control_bounds,axis=1)
    return own+(np.abs(links)*layer.boundary_control_bounds[None,:])@weights/weights


def project_design(layer,original,design,target,weights,contraction_budget=.75,
                   equality_tolerance=2e-10,maximum_change=np.inf):
    design,target=np.asarray(design,dtype=float),np.asarray(target,dtype=float)
    if (design.ndim!=3 or design.shape[1:]!=(4,6) or len(design)<1
            or target.shape!=(len(design),4) or not np.isfinite(design).all()
            or not np.isfinite(target).all()):
        raise CompilationRefused("Invalid finite linear target system")
    if (not np.isfinite([contraction_budget,equality_tolerance]).all()
            or not 0<contraction_budget<1 or equality_tolerance<=0
            or np.isnan(maximum_change) or maximum_change<0):
        raise CompilationRefused("Invalid compile domain")
    rows=original.rows.copy();ranks=[];singular_values=[];residuals=[]
    for i in range(4):
        A=design[:,i,:];b=target[:,i]
        try:
            with np.errstate(over='raise',invalid='raise'):
                delta,_,rank,sv=np.linalg.lstsq(A,b-A@rows[i],rcond=1e-12)
                rows[i]+=delta
                residual=float(np.max(abs(A@rows[i]-b)))
        except (np.linalg.LinAlgError,FloatingPointError) as error:
            raise CompilationRefused("Equality projection is not numerically resolved") from error
        if (not np.isfinite(delta).all() or not np.isfinite(rows[i]).all()
                or not np.isfinite(residual) or residual>equality_tolerance):
            raise CompilationRefused("Target and retention equalities are not resolved by the projection")
        ranks.append(int(rank));singular_values.append(sv);residuals.append(residual)
    candidate=Program(rows)
    bounds=weighted_row_bounds(layer,candidate,weights)
    if np.any(bounds>contraction_budget):
        raise CompilationRefused("Minimum-change equality candidate exceeds the weighted contraction budget")
    # Independently reuse the execution API's complete domain guard.
    _,gains,links=candidate.expand()
    layer.domain(gains,links)
    # hypot scaling avoids squaring an otherwise representable large edit.
    with np.errstate(over='ignore',invalid='ignore'):
        change=float(np.hypot.reduce((candidate.rows-original.rows).ravel()))
    if not np.isfinite(change):
        raise CompilationRefused("Equality edit norm is not representable")
    if change>maximum_change:
        raise CompilationRefused("Minimum-change equality candidate exceeds the edit budget")
    return {"program":candidate,"maximum_preactivation_residual":max(residuals),
            "per_row_residuals":residuals,"per_row_rank":ranks,
            "singular_values":singular_values,"weighted_row_bounds":bounds,
            "norm_weights":np.asarray(weights),"contraction_budget":contraction_budget,
            "minimum_equality_change_norm":change,"linear_systems_solved":4}


def compile_targets(layer,original,contexts,weights,**kwargs):
    designs,targets=[],[]
    for context in contexts:
        D,t=design_context(layer,context["inputs"],context["laws"],context["control"])
        designs.append(D);targets.append(t)
    result=project_design(layer,original,np.stack(designs),np.stack(targets),weights,**kwargs)
    result["target_contexts"]=len(contexts)
    result["local_target_value_evaluations"]=4*len(contexts)
    return result
