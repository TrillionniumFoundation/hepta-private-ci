"""Independent fixed-feature KL/energy solver with a whole-path probability floor.

Complete-vocabulary original-coordinate diagnostics; no model loading, clipping,
probability buffer, or claim of a rigorous floating-point interval certificate.
"""
from dataclasses import asdict, dataclass, replace
import math
import time
import numpy as np
from scipy.linalg import solve_triangular
from scipy.optimize import minimize
from scipy.special import logsumexp
from functional_kl import joint_feature_lift, matrix, prepare_calibration, rank
from newton_cg import refine_inner


class EvaluationBudgetReached(RuntimeError):
    pass


def scalar(value, name, *, positive=False, nonnegative=False):
    if (isinstance(value,(bool,np.bool_))
            or not isinstance(value,(int,float,np.integer,np.floating))
            or not np.isfinite(value)):
        raise ValueError(name+": finite real scalar required")
    out = float(value)
    if (positive and out <= 0) or (nonnegative and out < 0):
        raise ValueError(name+": scalar outside permitted range")
    return out


@dataclass(frozen=True)
class SolverOptions:
    rank_rtol: float = 1e-12
    initial_lambda: float = 1.
    max_lambda: float = 2.**40
    max_bracket_steps: int = 41
    max_bisections: int = 60
    inner_maxiter: int = 2000
    inner_maxfun: int = 4000
    inner_maxls: int = 50
    inner_gtol: float = 1e-10
    inner_ftol: float = 1e-15
    refinement_max_steps: int = 12
    refinement_max_cg_iterations: int = 256
    refinement_max_backtracks: int = 24
    refinement_armijo: float = 1e-4
    relative_gap_tolerance: float = 1e-6
    stationarity_tolerance: float = 1e-7
    protection_tolerance: float = 1e-8
    consistency_tolerance: float = 1e-8
    retain_candidate: bool = True

    def validate(self):
        zero_allowed = {"max_bisections","refinement_max_steps"}
        integer_names = ("max_bracket_steps","max_bisections","inner_maxiter","inner_maxfun",
                         "inner_maxls","refinement_max_steps","refinement_max_cg_iterations",
                         "refinement_max_backtracks")
        for name in integer_names:
            value = getattr(self,name)
            if (isinstance(value,(bool,np.bool_)) or not isinstance(value,(int,np.integer))
                    or value < (0 if name in zero_allowed else 1)):
                raise ValueError(name+": invalid integer limit")
        for name in ("rank_rtol","initial_lambda","max_lambda","inner_gtol",
                     "relative_gap_tolerance","stationarity_tolerance",
                     "protection_tolerance","consistency_tolerance","refinement_armijo"):
            scalar(getattr(self,name),name,positive=True)
        scalar(self.inner_ftol,"inner_ftol",nonnegative=True)
        if self.rank_rtol >= 1 or not self.refinement_armijo < .5:
            raise ValueError("rank tolerance or Armijo coefficient outside range")
        if self.max_lambda < self.initial_lambda:
            raise ValueError("max_lambda must be at least initial_lambda")
        if not isinstance(self.retain_candidate,(bool,np.bool_)):
            raise ValueError("retain_candidate must be Boolean")


@dataclass(frozen=True)
class PreparedProblem:
    hidden: np.ndarray
    target_logits: np.ndarray
    targets: np.ndarray
    writable: np.ndarray
    calibration_features: np.ndarray
    calibration_logits: np.ndarray
    protection: np.ndarray
    metric: np.ndarray
    cholesky: np.ndarray
    lift: np.ndarray
    reduced_hidden: np.ndarray
    reduced_calibration: np.ndarray
    writable_baseline: np.ndarray
    frozen_logmass: np.ndarray
    target_columns: np.ndarray
    calibration_kernel: object
    calibration_parent_logp: np.ndarray
    calibration_parent_probabilities: np.ndarray
    dual_protection_left: np.ndarray
    dual_protection_singular: np.ndarray
    dual_protection_right: np.ndarray
    dual_protection_rank: int
    null_basis: np.ndarray
    kappa: float
    rho: float
    alpha: float
    reduction: dict

    @property
    def shape(self):
        return (self.lift.shape[1],len(self.writable))


def prepare_problem(hidden, target_logits, targets, writable, calibration_features,
                    calibration_logits, protection=None, metric=None, *,
                    kappa=0., rho=.95, rank_rtol=1e-12):
    """Prepare immutable input copies and a Q-orthonormal JOINT feature lift."""
    h,z = matrix(hidden,"hidden"),matrix(target_logits,"target_logits")
    r,zc = matrix(calibration_features,"calibration_features"),matrix(calibration_logits,"calibration_logits")
    if (not all(h.shape) or not all(r.shape) or h.shape[1] != r.shape[1]
            or z.shape[0] != len(h) or zc.shape[0] != len(r)
            or z.shape[1] < 2 or zc.shape[1] != z.shape[1]):
        raise ValueError("nonempty compatible target/calibration rows and full vocabulary required")
    y,s = np.asarray(targets),np.asarray(writable)
    if y.ndim != 1 or s.ndim != 1 or y.dtype.kind not in "iu" or s.dtype.kind not in "iu":
        raise ValueError("integer target and writable vectors required")
    y,s = y.astype(np.int64),s.astype(np.int64)
    if (y.shape != (len(h),) or not 0 < len(s) < z.shape[1]
            or len(np.unique(s)) != len(s) or np.any(s<0) or np.any(s>=z.shape[1])
            or np.any(y<0) or np.any(y>=z.shape[1])
            or not set(y.tolist()).issubset(set(s.tolist()))):
        raise ValueError("valid proper unique writable subset must contain all targets")
    kap = scalar(kappa,"kappa",nonnegative=True)
    probability = scalar(rho,"rho",positive=True)
    tolerance = scalar(rank_rtol,"rank_rtol",positive=True)
    if probability >= 1 or tolerance >= 1:
        raise ValueError("rho and rank_rtol must be strictly less than one")
    d = h.shape[1]
    p = np.empty((0,d)) if protection is None else matrix(protection,"protection")
    q = np.eye(d) if metric is None else matrix(metric,"metric")
    if p.shape[1] != d or q.shape != (d,d):
        raise ValueError("protection/metric width differs")
    if np.max(np.abs(q-q.T)) > 1e-12*max(1.,float(np.max(np.abs(q)))):
        raise ValueError("symmetric metric required")
    q = .5*q+.5*q.T
    lift,reduction = joint_feature_lift(h,r,p,q,rank_rtol=tolerance)
    chol = np.linalg.cholesky(q)
    white_p = solve_triangular(chol,p.T,lower=True).T
    if len(p):
        pl,ps,pv = np.linalg.svd(white_p,full_matrices=True)
        pr = rank(ps,white_p.shape,tolerance,"original-coordinate dual protection")
        if pr != reduction["protection_rank"]:
            raise ValueError("joint lift and dual recovery protection ranks disagree")
        null = pv[pr:].T
    else:
        pl,ps,pv,pr,null = np.empty((0,0)),np.empty(0),np.eye(d),0,np.eye(d)
    a,c = h@lift,r@lift
    with np.errstate(over="raise",invalid="raise",divide="raise"):
        offset = np.max(z,axis=1,keepdims=True)
        active = z[:,s]-offset
        mask = np.ones(z.shape[1],dtype=bool)
        mask[s] = False
        frozen = logsumexp(z[:,mask]-offset,axis=1)
        shifted_calibration = zc-np.max(zc,axis=1,keepdims=True)
        parent_logp = shifted_calibration-logsumexp(shifted_calibration,axis=1)[:,None]
        parent_probabilities = np.exp(parent_logp)
    index = {int(token):i for i,token in enumerate(s)}
    columns = np.array([index[int(token)] for token in y],dtype=np.int64)
    # The reviewed factory validates original nonempty inputs. Replacing only
    # features by their lift also permits a mathematically valid zero-width
    # reduced space, which the outer solver handles without an optimizer.
    calibration_kernel = replace(prepare_calibration(r,zc,s),features=c)
    for value in (h,z,y,s,r,zc,p,q,chol,lift,a,c,active,frozen,columns,parent_logp,
                  parent_probabilities,pl,ps,pv,null):
        if not np.isfinite(value).all():
            raise ValueError("nonfinite prepared input or reduction")
        value.flags.writeable = False
    reduction = {**reduction,"original_width":d,"variables":lift.shape[1]*len(s),
                 "writable_columns":len(s),"target_rows":len(h),"calibration_rows":len(r),
                 "cholesky_calls":2,"svd_calls":int(bool(len(p)))*2+int(null.shape[1]>0),
                 "joint_H_R_reduction_used_for_every_kappa":True,
                 "dual_recovery_uses_original_protection":True}
    return PreparedProblem(h,z,y,s,r,zc,p,q,chol,lift,a,c,active,frozen,columns,
        calibration_kernel,parent_logp,parent_probabilities,pl,ps,pv,pr,null,
        kap,probability,-math.log(probability),reduction)


def grouped_evaluate(problem, coordinates, multiplier):
    """Complete compressed vocabulary objective/gradient; no NLL or KL clip."""
    v = matrix(coordinates,"coordinates")
    lam = scalar(multiplier,"multiplier",nonnegative=True)
    if v.shape != problem.shape:
        raise ValueError("reduced coordinate dimensions differ")
    with np.errstate(over="raise",invalid="raise",divide="raise"):
        active = problem.writable_baseline+problem.reduced_hidden@v
        target = active[np.arange(len(active)),problem.target_columns]
        relative = active-target[:,None]
        losses = logsumexp(np.column_stack((relative,problem.frozen_logmass-target)),axis=1)
        probabilities = np.exp(relative-losses[:,None])
        shift_gradient = probabilities.copy()
        shift_gradient[np.arange(len(active)),problem.target_columns] -= 1.
        path_gradient = problem.reduced_hidden.T@shift_gradient
        path_loss = float(np.sum(losses))
        calibration = problem.calibration_kernel.evaluate(v)
        energy = float(.5*np.sum(v*v))
        objective = float(energy+problem.kappa*calibration["mean_kl"]+lam*path_loss)
        gradient = v+problem.kappa*calibration["gradient"]+lam*path_gradient
    if not np.isfinite(objective) or not np.isfinite(gradient).all():
        raise FloatingPointError("nonfinite complete joint objective or gradient")
    return {"objective":objective,"gradient":gradient,"path_loss":path_loss,
            "path_gradient":path_gradient,"path_probabilities":probabilities,
            "conditional_nll":losses,"calibration_kl":calibration["mean_kl"],
            "calibration_gradient":calibration["gradient"],
            "calibration_probabilities":calibration["active_probabilities"],
            "minimum_unclipped_row_kl":calibration["minimum_unclipped_row_kl"],
            "energy":energy,"coordinates":v,"multiplier":lam}


def _admit_probabilities(value, rows, columns):
    p = np.asarray(value,dtype=np.float64)
    allowance = 32*np.finfo(float).eps*max(1,columns)
    if (p.shape != (rows,columns) or not np.isfinite(p).all()
            or np.any(p<0) or np.any(p>1)
            or np.any(np.sum(p,axis=1)>1+allowance)):
        raise FloatingPointError("probabilities lost complete-distribution qualification")
    return p


def joint_hessian_vector(problem, state, direction):
    """I + kappa R.T Cov(pcal_S) R/m + lambda H.T Cov(ppath_S) H."""
    v = matrix(direction,"direction")
    if v.shape != problem.shape:
        raise ValueError("Hessian direction dimensions differ")
    q = len(problem.writable)
    pp = _admit_probabilities(state["path_probabilities"],len(problem.hidden),q)
    pc = _admit_probabilities(state["calibration_probabilities"],len(problem.calibration_features),q)
    with np.errstate(over="raise",invalid="raise"):
        ht = problem.reduced_hidden@v
        rt = problem.reduced_calibration@v
        path = problem.reduced_hidden.T@(pp*(ht-np.sum(pp*ht,axis=1,keepdims=True)))
        calibration = problem.reduced_calibration.T@(pc*(rt-np.sum(pc*rt,axis=1,keepdims=True)))
        result = v+state["multiplier"]*path+problem.kappa*calibration/len(pc)
    if not np.isfinite(result).all():
        raise FloatingPointError("nonfinite complete joint Hessian-vector product")
    return result


def joint_jacobi_diagonal(problem, state):
    """Diagonal of the complete joint Hessian; both path and KL are included."""
    q = len(problem.writable)
    pp = _admit_probabilities(state["path_probabilities"],len(problem.hidden),q)
    pc = _admit_probabilities(state["calibration_probabilities"],len(problem.calibration_features),q)
    with np.errstate(over="raise",invalid="raise"):
        diagonal = (1+state["multiplier"]*((problem.reduced_hidden**2).T@(pp*(1-pp)))
                    +problem.kappa*((problem.reduced_calibration**2).T@(pc*(1-pc)))/len(pc))
    if not np.isfinite(diagonal).all() or np.any(diagonal<=0):
        raise FloatingPointError("nonpositive/nonfinite complete Jacobi diagonal")
    return diagonal


def full_evaluate(problem, update):
    """Independent full-vocabulary original-input evaluation, not grouped replay."""
    u = matrix(update,"update")
    if u.shape != (problem.hidden.shape[1],len(problem.writable)):
        raise ValueError("original update dimensions differ")
    with np.errstate(over="raise",invalid="raise",divide="raise"):
        target_logits = problem.target_logits.copy()
        target_logits[:,problem.writable] += problem.hidden@u
        relative = target_logits-target_logits[np.arange(len(target_logits)),problem.targets,None]
        conditional = logsumexp(relative,axis=1)
        path_probabilities = np.exp(relative[:,problem.writable]-conditional[:,None])
        shift_gradient = path_probabilities.copy()
        shift_gradient[np.arange(len(target_logits)),problem.target_columns] -= 1.
        path_gradient = problem.hidden.T@shift_gradient
        path_loss = float(np.sum(conditional))
        calibration_logits = problem.calibration_logits.copy()
        calibration_logits[:,problem.writable] += problem.calibration_features@u
        shifted = calibration_logits-np.max(calibration_logits,axis=1,keepdims=True)
        logp = shifted-logsumexp(shifted,axis=1)[:,None]
        probabilities = np.exp(logp[:,problem.writable])
        per_row_kl = np.sum(problem.calibration_parent_probabilities*
                            (problem.calibration_parent_logp-logp),axis=1)
        calibration_kl = float(np.mean(per_row_kl))
        calibration_gradient = problem.calibration_features.T@(
            probabilities-problem.calibration_parent_probabilities[:,problem.writable])/len(probabilities)
        qu = problem.metric@u
        energy = float(.5*np.sum(u*qu))
        objective = float(energy+problem.kappa*calibration_kl)
        objective_gradient = qu+problem.kappa*calibration_gradient
    if (not all(np.isfinite(x) for x in (path_loss,calibration_kl,energy,objective))
            or not all(np.isfinite(x).all() for x in
                       (path_gradient,calibration_gradient,objective_gradient,per_row_kl))):
        raise FloatingPointError("nonfinite full-vocabulary objective or derivatives")
    return {"objective":objective,"energy":energy,"calibration_kl":calibration_kl,
            "per_row_kl":per_row_kl,"path_loss":path_loss,"conditional_nll":conditional,
            "path_gradient":path_gradient,"calibration_gradient":calibration_gradient,
            "objective_gradient":objective_gradient}


def original_diagnostics(problem, coordinates, multiplier, options, grouped_state=None):
    """Recover Xi and a global original-coordinate Q-strong convex dual bound.

    Includes <Xi,P U>; numerical protection is never silently assumed exact.
    """
    value = matrix(coordinates,"coordinates")
    if value.shape != problem.shape:
        raise ValueError("diagnostic coordinate dimensions differ")
    lam = scalar(multiplier,"multiplier",nonnegative=True)
    u = problem.lift@value
    full = full_evaluate(problem,u)
    with np.errstate(over="raise",invalid="raise",divide="raise"):
        gradient = full["objective_gradient"]+lam*full["path_gradient"]
        whitened_gradient = solve_triangular(problem.cholesky,gradient,lower=True)
        pr = problem.dual_protection_rank
        if pr:
            xi = -problem.dual_protection_left[:,:pr]@(
                (problem.dual_protection_right[:pr]@whitened_gradient)/
                problem.dual_protection_singular[:pr,None])
        else:
            xi = np.zeros((len(problem.protection),len(problem.writable)))
        pu = problem.protection@u
        residual = gradient+problem.protection.T@xi
        white_residual = solve_triangular(problem.cholesky,residual,lower=True)
        stationarity = float(np.linalg.norm(white_residual))
        original_stationarity = float(np.linalg.norm(residual))
        tangent_stationarity = float(np.linalg.norm(problem.null_basis.T@whitened_gradient))
        equality_term = float(np.sum(xi*pu))
        complementarity = lam*(full["path_loss"]-problem.alpha)
        lower = full["objective"]+complementarity+equality_term-.5*stationarity**2
        path_probability = math.exp(-full["path_loss"])
        protection_max = float(np.max(np.abs(pu),initial=0.))
        target_range_error = float(np.linalg.norm(problem.hidden@u-problem.reduced_hidden@value))
        calibration_range_error = float(np.linalg.norm(
            problem.calibration_features@u-problem.reduced_calibration@value))
        reduced_energy = float(.5*np.sum(value*value))
        energy_error = abs(full["energy"]-reduced_energy)
    if not all(np.isfinite(x) for x in (stationarity,equality_term,complementarity,lower,
            path_probability,protection_max,target_range_error,calibration_range_error,energy_error,
            original_stationarity,tangent_stationarity)):
        raise FloatingPointError("nonfinite original-coordinate dual diagnostic")
    scale = max(1.,abs(full["objective"]),abs(full["energy"]),abs(problem.kappa*full["calibration_kl"]))
    energy_scale = max(1.,abs(full["energy"]),abs(reduced_energy))
    consistency = {
        "metric_energy_identity":energy_error <= options.consistency_tolerance*energy_scale,
        "target_lift":target_range_error <= options.consistency_tolerance*max(1.,float(np.linalg.norm(problem.hidden@u))),
        "calibration_lift":calibration_range_error <= options.consistency_tolerance*max(1.,float(np.linalg.norm(problem.calibration_features@u)))}
    differences = {}
    if grouped_state is not None:
        differences = {
            "path_loss":abs(full["path_loss"]-grouped_state["path_loss"]),
            "calibration_kl":abs(full["calibration_kl"]-grouped_state["calibration_kl"]),
            "complete_gradient":float(np.linalg.norm(problem.lift.T@gradient-grouped_state["gradient"]))}
        consistency.update({
            "full_grouped_path_loss":differences["path_loss"] <= options.consistency_tolerance*max(1.,abs(full["path_loss"])),
            "full_grouped_calibration_kl":differences["calibration_kl"] <= options.consistency_tolerance*max(1.,abs(full["calibration_kl"])),
            "complete_chain_gradient":differences["complete_gradient"] <= options.consistency_tolerance*max(
                1.,float(np.linalg.norm(problem.lift.T@gradient)),float(np.linalg.norm(grouped_state["gradient"])))})
    strict_loss = full["path_loss"] <= problem.alpha
    strict_probability = path_probability >= problem.rho
    primal = (strict_loss and strict_probability and protection_max <= options.protection_tolerance
              and all(consistency.values()))
    roundoff_scale = max(scale,abs(complementarity),abs(equality_term),.5*stationarity**2)
    roundoff_allowance = 64*np.finfo(float).eps*(
        problem.hidden.shape[1]+len(problem.hidden)+len(problem.calibration_features)+len(problem.writable))*roundoff_scale
    report = {"objective":full["objective"],"energy":full["energy"],"calibration_kl":full["calibration_kl"],
        "minimum_unclipped_row_kl":float(np.min(full["per_row_kl"])),
        "path_loss":full["path_loss"],"alpha":problem.alpha,"path_probability_F64":path_probability,
        "conditional_target_probabilities_F64":np.exp(-full["conditional_nll"]).tolist(),
        "strict_loss_passed":bool(strict_loss),"strict_probability_passed":bool(strict_probability),
        "original_primal_gates_passed":bool(primal),"multiplier":lam,"equality_multiplier":xi.tolist(),
        "equality_dual_term":equality_term,"complementarity":complementarity,
        "original_protection_max":protection_max,"original_Q_inverse_stationarity_norm":stationarity,
        "original_stationarity_Frobenius_norm":original_stationarity,
        "original_tangent_stationarity_norm":tangent_stationarity,
        "dual_lower_diagnostic":lower,"reduced_energy":reduced_energy,"energy_identity_error":energy_error,
        "target_range_error":target_range_error,"calibration_range_error":calibration_range_error,
        "full_grouped_differences":differences,"consistency_gates":consistency,
        "objective_scale":scale,"negative_gap_roundoff_allowance":float(roundoff_allowance),
        "negative_gap_allowance_is_not_an_interval_bound":True}
    return u,report


def solve_functional_kl_floor(hidden, logits, targets, writable, calibration_features,
                             calibration_logits, protection=None, metric=None, *,
                             kappa=0., rho=.95, options=None, **option_overrides):
    """Return (original-coordinate U, report), or (None, full rejection report).

    The exact-real scalar dual is bracketed and bisected. Numerical inner loss
    signs are not certified dual-derivative intervals. Final acceptance therefore
    independently requires original feasibility, stationarity, complementarity,
    and the best original-coordinate strong-convexity lower diagnostic.
    """
    started = time.monotonic()
    names = ("inner_solves","lbfgs_objective_requests","lbfgs_objective_gradient_evaluations",
             "lbfgs_callback_iterations","lbfgs_reported_iterations","lbfgs_reported_nfev",
             "lbfgs_reported_njev","inner_budget_exhaustions","lbfgs_numerical_failures",
             "grouped_evaluations","refinement_grouped_evaluations","diagnostic_grouped_evaluations",
             "original_diagnostic_requests","full_vocabulary_evaluations","dual_lower_evaluations",
             "bracket_evaluations","bisection_evaluations","refinement_calls",
             "refinement_evaluations","refinement_hvp_evaluations","refinement_jacobi_builds",
             "refinement_cg_iterations","refinement_steps_attempted","refinement_steps_accepted",
             "refinement_backtracking_evaluations","network_forward_calls","network_backprop_calls")
    counts = {name:0 for name in names}
    report = {"schema":"pft.functional-kl-floor.v1","accepted":False,
              "general_infeasibility_proven":False,"ordinary_F64_diagnostics_only":True,
              "counts":counts,"inner_trace":[],"probability_buffer":0.,
              "no_clipping_of_KL_or_probability":True,
              "numerical_dual_bracket_not_an_interval_certificate":True,
              "low_level_BLAS_operations_not_instrumented":True,
              "scientific_scope":"Fixed-feature numeric optimization only; no model or quality evaluation."}
    best_lower,best_lower_source = 0.,"analytic_zero_objective_lower_bound"
    last_value,last_diag,best = None,None,None
    problem,opt = None,None

    def finish(status, update=None):
        report.update(status=status,wall_seconds=time.monotonic()-started,
                      best_dual_lower_diagnostic=best_lower,best_lower_source=best_lower_source)
        identity = (counts["grouped_evaluations"] ==
                    counts["lbfgs_objective_gradient_evaluations"]+
                    counts["refinement_grouped_evaluations"]+
                    counts["diagnostic_grouped_evaluations"])
        refinement_identity = counts["refinement_grouped_evaluations"] == counts["refinement_evaluations"]
        report["counter_identities"] = {"grouped_partition":identity,
                                        "refinement_evaluation_partition":refinement_identity}
        if report["accepted"] and not (identity and refinement_identity):
            report.update(accepted=False,status="counter_identity_rejection")
            update = None
        if isinstance(opt,SolverOptions) and opt.retain_candidate and last_value is not None and problem is not None:
            candidate = problem.lift@last_value
            if np.isfinite(candidate).all() and np.isfinite(last_value).all():
                report["terminal_candidate_audit"] = {
                    "available":True,"update":candidate.tolist(),"reduced_coordinates":last_value.tolist(),
                    "accepted":bool(report["accepted"]),"not_model_installed":True,
                    "scope":"Terminal or selected finite candidate; retention never overrides rejection."}
        return update,report

    try:
        if options is not None and option_overrides:
            raise ValueError("use either SolverOptions or keyword overrides, not both")
        opt = SolverOptions(**option_overrides) if options is None else options
        if not isinstance(opt,SolverOptions):
            raise ValueError("options must be a SolverOptions instance")
        opt.validate()
        report["options"] = {key:(value.item() if isinstance(value,np.generic) else value)
                             for key,value in asdict(opt).items()}
        opt = SolverOptions(**report["options"])
        problem = prepare_problem(hidden,logits,targets,writable,calibration_features,
                                  calibration_logits,protection,metric,kappa=kappa,rho=rho,
                                  rank_rtol=opt.rank_rtol)
        maximum_inner = opt.max_bracket_steps+opt.max_bisections
        report.update(kappa=problem.kappa,rho=problem.rho,alpha=problem.alpha,reduction=problem.reduction,
            maximum_inner_solves=maximum_inner,
            maximum_lbfgs_objective_gradient_evaluations=maximum_inner*opt.inner_maxfun,
            maximum_grouped_evaluations=2+maximum_inner*(
                opt.inner_maxfun+1+opt.refinement_max_steps*opt.refinement_max_backtracks),
            maximum_refinement_evaluations=maximum_inner*(1+opt.refinement_max_steps*opt.refinement_max_backtracks),
            maximum_refinement_hvp_evaluations=maximum_inner*opt.refinement_max_steps*(
                min(opt.refinement_max_cg_iterations,np.prod(problem.shape).item())+1),
            maximum_full_vocabulary_evaluations=maximum_inner+2)

        def evaluate(value, multiplier, kind):
            counts["grouped_evaluations"] += 1
            counts[kind] += 1
            return grouped_evaluate(problem,value,multiplier)

        def diagnose(value, multiplier, state):
            nonlocal best_lower,best_lower_source
            counts["original_diagnostic_requests"] += 1
            counts["full_vocabulary_evaluations"] += 1
            update,details = original_diagnostics(problem,value,multiplier,opt,state)
            counts["dual_lower_evaluations"] += 1
            if details["dual_lower_diagnostic"] > best_lower:
                best_lower = details["dual_lower_diagnostic"]
                best_lower_source = counts["original_diagnostic_requests"]
            return update,details

        def path_feasible(details):
            return details["strict_loss_passed"] and details["strict_probability_passed"]

        def acceptance_gates(details):
            gap = details["objective"]-best_lower
            scale = details["objective_scale"]
            stationarity_limit = opt.stationarity_tolerance*max(
                1.,math.sqrt(max(0.,2*details["energy"])))
            return {
                "original_primal":details["original_primal_gates_passed"],
                "stationarity":details["original_Q_inverse_stationarity_norm"] <= stationarity_limit,
                "complementarity":abs(details["complementarity"]) <= opt.relative_gap_tolerance*scale,
                "best_lower_gap":(-details["negative_gap_roundoff_allowance"] <= gap
                                  <= opt.relative_gap_tolerance*scale)},gap,stationarity_limit

        def ready():
            return best is not None and all(acceptance_gates(best["details"])[0].values())

        def inner(multiplier, start, stage):
            nonlocal last_value,last_diag,best
            counts["inner_solves"] += 1
            entry = {"index":counts["inner_solves"],"stage":stage,"multiplier":multiplier,
                     "complete":False,"optimizer_termination":"not_started"}
            report["inner_trace"].append(entry)
            calls,requests,callbacks = 0,0,0
            best_objective,best_point = math.inf,None
            optimizer = None

            def objective(flat):
                nonlocal calls,requests,best_objective,best_point
                requests += 1
                counts["lbfgs_objective_requests"] += 1
                if calls >= opt.inner_maxfun:
                    raise EvaluationBudgetReached("hard per-inner objective/gradient limit reached")
                calls += 1
                value = np.asarray(flat,dtype=np.float64).reshape(problem.shape)
                state = evaluate(value,multiplier,"lbfgs_objective_gradient_evaluations")
                if state["objective"] < best_objective:
                    best_objective,best_point = state["objective"],value.copy()
                return state["objective"],state["gradient"].ravel()

            def callback(_flat):
                nonlocal callbacks
                callbacks += 1
                counts["lbfgs_callback_iterations"] += 1

            try:
                optimizer = minimize(objective,start.ravel(),method="L-BFGS-B",jac=True,
                    callback=callback,options={"maxiter":opt.inner_maxiter,"maxfun":opt.inner_maxfun,
                        "maxls":opt.inner_maxls,"gtol":opt.inner_gtol,"ftol":opt.inner_ftol})
                counts["lbfgs_reported_iterations"] += int(optimizer.nit)
                counts["lbfgs_reported_nfev"] += int(optimizer.nfev)
                counts["lbfgs_reported_njev"] += int(optimizer.njev)
                entry.update(optimizer_termination="returned",optimizer_success=bool(optimizer.success),
                    optimizer_status=int(optimizer.status),optimizer_message=str(optimizer.message),
                    optimizer_nit=int(optimizer.nit),optimizer_nfev=int(optimizer.nfev),
                    optimizer_njev=int(optimizer.njev))
            except EvaluationBudgetReached as error:
                counts["inner_budget_exhaustions"] += 1
                entry.update(optimizer_termination="hard_evaluation_budget",optimizer_error=str(error))
            except (FloatingPointError,OverflowError,np.linalg.LinAlgError) as error:
                counts["lbfgs_numerical_failures"] += 1
                entry.update(optimizer_termination="numerical_failure",optimizer_error=repr(error))
            finally:
                entry.update(objective_requests=requests,objective_gradient_evaluations=calls,
                             callback_iterations=callbacks)
            if best_point is None:
                raise FloatingPointError("no finite L-BFGS point available")
            entry["refinement_start_rule"] = "least finite evaluated complete inner objective"
            entry["best_evaluated_lbfgs_objective"] = best_objective
            counts["refinement_calls"] += 1

            def refinement_evaluate(value):
                return evaluate(value,multiplier,"refinement_grouped_evaluations")

            def make_hessian(state):
                return (lambda direction:joint_hessian_vector(problem,state,direction),
                        joint_jacobi_diagonal(problem,state))

            value,state,refinement = refine_inner(best_point,refinement_evaluate,make_hessian,
                gradient_rtol=opt.inner_gtol,max_steps=opt.refinement_max_steps,
                max_cg_iterations=opt.refinement_max_cg_iterations,
                max_backtracks=opt.refinement_max_backtracks,armijo=opt.refinement_armijo)
            for name,count in refinement["counts"].items():
                counts["refinement_"+name] += count
            entry["refinement"] = refinement
            if state is None:
                raise FloatingPointError("refinement produced no finite complete state")
            _,details = diagnose(value,multiplier,state)
            entry.update(complete=True,original=details,
                         complete_reduced_gradient_norm=float(np.linalg.norm(state["gradient"])),
                         full_grouped_kl_difference=abs(details["calibration_kl"]-state["calibration_kl"]))
            last_value,last_diag = value.copy(),details
            if details["original_primal_gates_passed"] and (
                    best is None or details["objective"] < best["details"]["objective"]):
                best = {"coordinates":value.copy(),"details":details,
                        "multiplier":multiplier,"inner_index":entry["index"]}
            return value,details

        zero = np.zeros(problem.shape)
        zero_state = evaluate(zero,0.,"diagnostic_grouped_evaluations")
        _,initial = diagnose(zero,0.,zero_state)
        report["initial_original"] = initial
        last_value,last_diag = zero,initial
        if initial["original_primal_gates_passed"]:
            best = {"coordinates":zero,"details":initial,"multiplier":0.,"inner_index":0}
            search_status = "zero_update_already_feasible"
        elif not problem.shape[0]:
            report["terminal_original"] = initial
            return finish("zero_joint_rank_cannot_meet_registered_boundary")
        else:
            low,high = 0.,None
            multiplier,start = float(opt.initial_lambda),zero
            high_value = None
            for _ in range(opt.max_bracket_steps):
                counts["bracket_evaluations"] += 1
                value,details = inner(multiplier,start,"bracket")
                if path_feasible(details):
                    high,high_value = multiplier,value
                    break
                low,start = multiplier,value
                if multiplier >= opt.max_lambda:
                    break
                multiplier = min(opt.max_lambda,2*multiplier)
            if high is None:
                report.update(terminal_original=last_diag,terminal_multiplier_bracket=[low,None],
                              search_status="bounded_bracketing_exhausted")
                return finish("bounded_multiplier_search_found_no_feasible_point")
            search_status = "bisection_limit_or_original_gate"
            for _ in range(opt.max_bisections):
                if ready():
                    search_status = "original_gap_stationarity_complementarity_reached"
                    break
                midpoint = low+.5*(high-low)
                if midpoint == low or midpoint == high:
                    search_status = "floating_point_multiplier_interval_exhausted"
                    break
                counts["bisection_evaluations"] += 1
                value,details = inner(midpoint,high_value,"bisection")
                if path_feasible(details):
                    high,high_value = midpoint,value
                else:
                    low = midpoint
            report["terminal_multiplier_bracket"] = [low,high]
        report["search_status"] = search_status
        if best is None:
            report["terminal_original"] = last_diag
            return finish("no_candidate_passed_original_primal_gates")
        last_value = best["coordinates"]
        final_state = evaluate(last_value,best["multiplier"],"diagnostic_grouped_evaluations")
        update,final = diagnose(last_value,best["multiplier"],final_state)
        last_diag = final
        gates,gap,stationarity_limit = acceptance_gates(final)
        report.update(final,accepted=bool(all(gates.values())),acceptance_gates=gates,
                      selected_inner_index=best["inner_index"],ordinary_F64_duality_gap=gap,
                      relative_duality_gap=gap/final["objective_scale"],
                      stationarity_limit=stationarity_limit)
        return finish("accepted" if report["accepted"] else "final_original_coordinate_gates_rejected",
                      update if report["accepted"] else None)
    except (ValueError,TypeError) as error:
        report.update(error=repr(error),terminal_original=last_diag)
        return finish("invalid_input_or_reduction_rejection")
    except (FloatingPointError,OverflowError,np.linalg.LinAlgError) as error:
        report.update(error=repr(error),terminal_original=last_diag)
        return finish("numerical_rejection")
