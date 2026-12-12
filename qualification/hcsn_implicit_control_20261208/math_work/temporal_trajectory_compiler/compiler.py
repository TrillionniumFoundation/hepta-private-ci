"""Conditional construction of all 166 temporal-QVI parameters.

Inputs are sequences, target boundary paths and target output logits. No
teacher parameters, observations, states, or controls enter reconstruction.
The complete law is rebuilt using the pinned independent dense oracle.
"""
from dataclasses import dataclass
import hashlib
import importlib.util
import math
from pathlib import Path
import sys
import time

import numpy as np


HERE = Path(__file__).resolve().parent
ORACLE_SHA256 = "57dbe6a76220da09e29e55ca53a071c67cd9d25bff9e0ea447449e6475ede199"
NEURON_SHA256 = "fb9560c4d7d194a40c99e6728cd5a2f4c9161174c3db0b24dc0d76c30d8ac13c"
for name,expected in (("numpy_oracle.py",ORACLE_SHA256),("neuron.py",NEURON_SHA256)):
    if hashlib.sha256((HERE/"upstream"/name).read_bytes()).hexdigest()!=expected:
        raise RuntimeError("Pinned temporal source changed: "+name)
spec = importlib.util.spec_from_file_location("_temporal_compilation_oracle",HERE/"upstream/numpy_oracle.py")
oracle = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = oracle
spec.loader.exec_module(oracle)


class CompilationRejected(ValueError):
    def __init__(self, code, message, details=None):
        super().__init__(message)
        self.code = code
        self.details = {} if details is None else details


@dataclass(frozen=True)
class Policy:
    rank_relative_tolerance: float = 1e-12
    residual_absolute_tolerance: float = 1e-10
    residual_relative_tolerance: float = 1e-10
    law_mass_tolerance: float = 1e-10
    replay_boundary_tolerance: float = 1e-9
    replay_law_tolerance: float = 1e-9
    replay_logit_tolerance: float = 1e-8

    def __post_init__(self):
        values = tuple(vars(self).values())
        if not all(math.isfinite(v) and v>0 for v in values):
            raise ValueError("All numerical acceptance tolerances must be finite and positive")
        if self.rank_relative_tolerance>=1:
            raise ValueError("The relative rank tolerance must be less than one")


def logit(probability):
    p = np.asarray(probability,dtype=np.float64)
    if not np.isfinite(p).all() or np.any(p<=0) or np.any(p>=1):
        raise CompilationRejected("noninvertible_sigmoid","A finite inverse sigmoid requires probabilities strictly between zero and one")
    return np.log(p)-np.log1p(-p)


def inverse_softplus(gain):
    g = np.asarray(gain,dtype=np.float64)
    if not np.isfinite(g).all() or np.any(g<=0):
        raise CompilationRejected("nonpositive_gain","Every fitted Call/Risk gain must be strictly positive",{"gain":g.tolist()})
    value = g+np.log(-np.expm1(-g))
    if not np.isfinite(value).all():
        raise CompilationRejected("nonfinite_inverse_gain","The inverse softplus is not representable")
    return value


def _finite_inputs(inputs,boundaries,target_logits):
    x = np.asarray(inputs,dtype=np.float64)
    b = np.asarray(boundaries,dtype=np.float64)
    logits = np.asarray(target_logits,dtype=np.float64)
    if (x.ndim!=3 or x.shape[-1]!=5 or min(x.shape[:2])<1
            or not np.isfinite(x).all()):
        raise CompilationRejected("invalid_inputs","Expected finite nonempty [batch,time,5] inputs")
    if b.shape!=(len(x),x.shape[1]+1,8) or not np.isfinite(b).all():
        raise CompilationRejected("invalid_boundaries","Expected finite [batch,time+1,8] target boundaries")
    if logits.shape!=(len(x),10) or not np.isfinite(logits).all():
        raise CompilationRejected("invalid_logits","Expected finite [batch,10] target logits")
    if np.any(b<=oracle.LOW) or np.any(b>=oracle.HIGH):
        raise CompilationRejected("boundary_domain","Every target boundary must be strictly inside the admitted interval")
    if not np.array_equal(b[:,0],np.broadcast_to(b[0,0],b[:,0].shape)):
        raise CompilationRejected("incompatible_initial_boundary","The network has one shared initial boundary per cell, not one per sample")
    return x.copy(),b.copy(),logits.copy()


def reconstruct(inputs,boundaries,target_logits,*,grid=None,policy=Policy()):
    """Rebuild all local law observations from target kinematics alone."""
    grid = oracle.Grid() if grid is None else grid
    x,b,logits = _finite_inputs(inputs,boundaries,target_logits)
    with np.errstate(over="raise",invalid="raise",divide="raise"):
        try:
            velocity = np.diff(b,axis=1)/grid.dt
            target = b[:,:-1]+velocity/oracle.RELAXATION
            normalized_target = (target-oracle.LOW)/oracle.SPAN
        except FloatingPointError as error:
            raise CompilationRejected("nonfinite_kinematics","Target boundary kinematics are not representable") from error
    if np.any(target<=oracle.LOW) or np.any(target>=oracle.HIGH):
        raise CompilationRejected("target_speed_domain","The inverse target b+bdot/alpha must be strictly inside the boundary box",
                                  {"minimum_target":float(target.min()),"maximum_target":float(target.max())})
    drive = logit(normalized_target)
    active = oracle.deposit(b[:,0],grid=grid)
    age = np.zeros((len(x),8,grid.age_cells))
    escape = np.zeros((len(x),8))
    laws = [np.concatenate((active,age,escape[...,None]),axis=-1)]
    observations,events = [],[]
    mass_error,minimum = 0.,0.
    for step in range(x.shape[1]):
        c_active,psi,amplitude,c_age,r_age = oracle._phase_fields(b[:,step],"qvi",grid)
        call = np.einsum("bng,g->bn",active,c_active)+np.sum(age*c_age,axis=-1)
        risk = amplitude*np.einsum("bng,g->bn",active,psi)+np.sum(age*r_age,axis=-1)
        observations.append(np.stack((call,risk),axis=-1))
        try:
            active,age,escape,hit = oracle.law_step_dense(
                active,age,escape,b[:,step],velocity[:,step],grid=grid)
        except (ValueError,FloatingPointError) as error:
            raise CompilationRejected("law_domain","Target law reconstruction left the pinned law domain",{"step":step}) from error
        law = np.concatenate((active,age,escape[...,None]),axis=-1)
        mass_error = max(mass_error,float(abs(law.sum(-1)-1).max()))
        minimum = min(minimum,float(law.min()))
        if not np.isfinite(law).all() or mass_error>policy.law_mass_tolerance or minimum<-2e-14:
            raise CompilationRejected("law_invariant","Full-law probability check failed",
                                      {"step":step,"mass_error":mass_error,"minimum":minimum})
        laws.append(law.copy());events.append(hit)
    normalized = 2*(b-oracle.LOW)/oracle.SPAN-1
    # The head consumes post-update upper boundaries, exactly as the source.
    features = np.concatenate((normalized[:,1:,4:].mean(1),normalized[:,-1,4:]),axis=-1)
    return dict(inputs=x,boundaries=b,target_logits=logits,velocity=velocity,
                target=target,drive=drive,observations=np.stack(observations,axis=1),
                laws=np.stack(laws,axis=1),events=np.stack(events,axis=1),
                features=features,normalized_boundaries=normalized,
                mass_error=mass_error,minimum_probability=minimum,grid=grid)


def _svd_solve(design,rhs,name,policy):
    """Unregularized least squares; require full column rank and low residual.

    For an exactly realizable full-rank system the solution is unique, hence
    also its minimum-norm and minimum-change solution for every prior. This
    does not minimize change over a residual-tolerance tube.
    """
    X,y = np.asarray(design,dtype=np.float64),np.asarray(rhs,dtype=np.float64)
    if not np.isfinite(X).all() or not np.isfinite(y).all():
        raise CompilationRejected("nonfinite_design","A linear system contains nonfinite data",{"system":name})
    try:
        u,s,vh = np.linalg.svd(X,full_matrices=False)
    except np.linalg.LinAlgError as error:
        raise CompilationRejected("svd_failure","The unregularized SVD did not converge",{"system":name}) from error
    if not len(s) or not np.isfinite(s).all() or s[0]<=0:
        raise CompilationRejected("rank_deficient","No finite positive leading singular value",{"system":name})
    rank = int(np.sum(s>s[0]*policy.rank_relative_tolerance))
    metadata = dict(system=name,rows=X.shape[0],columns=X.shape[1],rank=rank,
                    singular_values=s.tolist(),rank_relative_tolerance=policy.rank_relative_tolerance,
                    condition_number=float(s[0]/s[-1]) if s[-1]>0 else None)
    if rank<X.shape[1]:
        raise CompilationRejected("rank_deficient","The target design does not identify every coefficient",metadata)
    try:
        with np.errstate(over="raise",invalid="raise",divide="raise"):
            projected = u.T@y
            solution = vh.T@(projected/s if y.ndim==1 else projected/s[:,None])
            residual = X@solution-y
    except FloatingPointError as error:
        raise CompilationRejected("nonfinite_solution","The linear solution is not representable",metadata) from error
    maximum = float(abs(residual).max())
    tolerance = policy.residual_absolute_tolerance+policy.residual_relative_tolerance*float(abs(y).max())
    metadata.update(maximum_absolute_residual=maximum,declared_residual_tolerance=tolerance,
                    solution_l2_norm=math.hypot(*solution.ravel().tolist()))
    if not np.isfinite(solution).all() or not math.isfinite(maximum):
        raise CompilationRejected("nonfinite_solution","A fitted coefficient is nonfinite",metadata)
    if maximum>tolerance:
        raise CompilationRejected("excessive_residual","The supplied target equations are not satisfied",metadata)
    return solution,metadata


def trajectory_from_replay(parameters,inputs,*,grid=None):
    grid = oracle.Grid() if grid is None else grid
    result = oracle.forward(parameters,inputs,"qvi",spacing=grid.spacing,
                            age_cells=grid.age_cells,record_trace=True)
    initial = oracle.LOW+oracle.SPAN*oracle._sigmoid(parameters["initial_boundary"])
    b0 = np.broadcast_to(initial,(len(inputs),8))
    boundaries = np.concatenate((b0[:,None],result["trace"]["boundary"]),axis=1)
    initial_active = oracle.deposit(b0,grid=grid)
    first_law = np.concatenate((initial_active,np.zeros((len(inputs),8,grid.age_cells+1))),axis=-1)
    later_laws = np.concatenate((result["trace"]["active"],result["trace"]["age"],
                                result["trace"]["escape"][...,None]),axis=-1)
    laws = np.concatenate((first_law[:,None],later_laws),axis=1)
    return result,boundaries,laws


def compile_parameters(inputs,boundaries,target_logits,*,prior=None,grid=None,policy=Policy()):
    """Compile all seven trainable arrays from x/b/logits, then replay them.

    `prior` is optional and used only to report edit distances. Full rank makes
    every accepted exact row solution unique, so it cannot change that answer.
    The compiler never receives a teacher law, feature tensor or parameter set.
    """
    began = time.perf_counter()
    prior_parameters = None if prior is None else oracle.load_parameters(prior)
    law_started = time.perf_counter()
    rebuilt = reconstruct(inputs,boundaries,target_logits,grid=grid,policy=policy)
    law_seconds = time.perf_counter()-law_started
    grid = rebuilt["grid"]
    x,obs = rebuilt["inputs"],rebuilt["observations"]
    normalized = rebuilt["normalized_boundaries"][:,:-1]
    parameters = {key:np.empty(shape,dtype=np.float64) for key,shape in oracle.PARAMETER_SHAPES.items()}
    systems = []
    solve_started = time.perf_counter()
    ones = np.ones(x.shape[:2]+(1,))
    for cell in range(8):
        own = obs[:,:,cell]
        if cell<4:
            design = np.concatenate((x,ones,-own[:,:,:1],own[:,:,1:],normalized[:,:,cell:cell+1]),axis=-1)
        else:
            design = np.concatenate((ones,-own[:,:,:1],own[:,:,1:],normalized[:,:,cell:cell+1],normalized[:,:,:4]),axis=-1)
        design = design.reshape(-1,design.shape[-1])
        coefficients,stats = _svd_solve(design,rebuilt["drive"][:,:,cell].ravel(),f"controller_{cell}",policy)
        if cell<4:
            parameters["input"][cell] = coefficients[:5]
            bias,gains,self_link = coefficients[5],coefficients[6:8],coefficients[8]
        else:
            bias,gains,self_link = coefficients[0],coefficients[1:3],coefficients[3]
            parameters["links"][8+4*(cell-4):12+4*(cell-4)] = coefficients[4:8]
        if np.any(gains<=0):
            raise CompilationRejected("nonpositive_gain","The unique row fit violates strict positive Call/Risk gains",
                                      dict(stats,effective_gains=gains.tolist()))
        parameters["bias"][cell] = bias
        parameters["raw_gains"][cell] = inverse_softplus(gains)
        parameters["links"][cell] = self_link
        stats["effective_gains"] = gains.tolist()
        systems.append(stats)
    parameters["initial_boundary"] = logit((rebuilt["boundaries"][0,0]-oracle.LOW)/oracle.SPAN)
    design = np.column_stack((rebuilt["features"],np.ones(len(x))))
    head,head_stats = _svd_solve(design,rebuilt["target_logits"],"readout",policy)
    parameters["readout"],parameters["offset"] = head[:-1].copy(),head[-1].copy()
    systems.append(head_stats)
    parameters = oracle.load_parameters(parameters)
    linear_seconds = time.perf_counter()-solve_started
    replay_started = time.perf_counter()
    replay,replay_boundaries,replay_laws = trajectory_from_replay(parameters,x,grid=grid)
    errors = dict(boundaries=float(abs(replay_boundaries-rebuilt["boundaries"]).max()),
                  full_law=float(abs(replay_laws-rebuilt["laws"]).max()),
                  observations=float(abs(replay["trace"]["observations"]-obs).max()),
                  features=float(abs(replay["features"]-rebuilt["features"]).max()),
                  logits=float(abs(replay["logits"]-rebuilt["target_logits"]).max()),
                  mass_error=float(replay["maximum_mass_error"]))
    replay_seconds = time.perf_counter()-replay_started
    if (not np.isfinite(list(errors.values())).all()
            or errors["boundaries"]>policy.replay_boundary_tolerance
            or errors["full_law"]>policy.replay_law_tolerance
            or errors["logits"]>policy.replay_logit_tolerance
            or errors["mass_error"]>policy.law_mass_tolerance):
        raise CompilationRejected("autonomous_replay_mismatch","Compiled parameters did not autonomously reproduce the target",errors)
    edit = None
    if prior_parameters is not None:
        with np.errstate(over="raise",invalid="raise"):
            try:
                differences = [parameters[k]-prior_parameters[k] for k in parameters]
                edit = math.hypot(*np.concatenate([a.ravel() for a in differences]).tolist())
            except FloatingPointError as error:
                raise CompilationRejected("unrepresentable_edit_norm","The requested edit distance is not representable") from error
        if not math.isfinite(edit):
            raise CompilationRejected("unrepresentable_edit_norm","The requested edit distance is not representable")
    diagnostics = dict(parameter_count=oracle.PARAMETER_COUNT,
                       parameter_counts_by_group={k:v.size for k,v in parameters.items()},
                       controller_coefficients=68,initial_boundary_parameters=8,head_parameters=90,
                       systems=systems,reconstruction_mass_error=rebuilt["mass_error"],
                       autonomous_replay=errors,prior_supplied=prior is not None,raw_parameter_edit_l2=edit,
                       timing_seconds=dict(law_reconstruction=law_seconds,linear_solve_and_decoding=linear_seconds,
                                           autonomous_replay=replay_seconds,total_compile=time.perf_counter()-began),
                       policy=vars(policy))
    return dict(parameters=parameters,diagnostics=diagnostics,reconstructed=rebuilt,
                autonomous_output=replay,autonomous_boundaries=replay_boundaries,autonomous_laws=replay_laws)
