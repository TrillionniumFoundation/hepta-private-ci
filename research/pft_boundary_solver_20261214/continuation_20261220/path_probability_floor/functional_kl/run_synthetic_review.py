"""One fixed review of KL compression, derivatives and joint geometry."""
import hashlib
import json
import math
from pathlib import Path
import platform
import time
import numpy as np
import scipy
from scipy.optimize import brentq
from scipy.special import logsumexp
from functional_kl import prepare_calibration, joint_feature_lift


def main():
    started = time.perf_counter()
    r = np.array([[1.,1.,1.,0.],[.3,.2,-.7,.1],[-.2,.6,.5,0.]])
    z = np.array([[.2,-.4,.1,.7,-.1,.3,-.8],[-.3,.6,-.2,.1,.4,-.5,.2],[.5,-.7,.3,-.2,.8,.1,-.4]])
    s = np.array([1,4])
    u = np.array([[.2,-.3],[-.1,.4],[.35,-.2],[0.,0.]])
    v = np.array([[-.3,.1],[.4,-.2],[.1,.7],[.2,-.1]])
    model = prepare_calibration(r,z,s)
    output = model.evaluate(u,v)
    parent_logp = z-logsumexp(z,axis=1)[:,None]
    parent_p = np.exp(parent_logp)
    candidate = z.copy()
    candidate[:,s] += r@u
    logp = candidate-logsumexp(candidate,axis=1)[:,None]
    p = np.exp(logp)
    full_rows = np.sum(parent_p*(parent_logp-logp),axis=1)
    full_grad = r.T@(p[:,s]-parent_p[:,s])/len(r)
    full_hvp = np.zeros_like(u)
    for i in range(len(r)):
        covariance = np.diag(p[i])-np.outer(p[i],p[i])
        full_tangent = np.zeros(7)
        full_tangent[s] = r[i]@v
        full_hvp += np.outer(r[i],(covariance@full_tangent)[s])/len(r)
    eps = 2e-6
    difference_grad = np.zeros_like(u)
    for ij in np.ndindex(u.shape):
        step = np.zeros_like(u)
        step[ij] = eps
        difference_grad[ij]=(model.evaluate(u+step)["mean_kl"]-model.evaluate(u-step)["mean_kl"])/(2*eps)
    difference_hvp=(model.evaluate(u+eps*v)["gradient"]-model.evaluate(u-eps*v)["gradient"])/(2*eps)
    derivatives = {
        "compressed_minus_full_max_abs":float(np.max(np.abs(output["per_row_kl"]-full_rows))),
        "gradient_full_max_abs":float(np.max(np.abs(output["gradient"]-full_grad))),
        "hvp_full_max_abs":float(np.max(np.abs(output["hessian_vector"]-full_hvp))),
        "gradient_finite_difference_max_abs":float(np.max(np.abs(output["gradient"]-difference_grad))),
        "hvp_finite_difference_max_abs":float(np.max(np.abs(output["hessian_vector"]-difference_hvp))),
        "zero_update_kl":model.evaluate(np.zeros_like(u))["mean_kl"],
        "hessian_quadratic":float(np.sum(v*output["hessian_vector"])),
        "hessian_upper":float(np.linalg.norm(r,2)**2/(2*len(r))*np.sum(v*v)),
        "mean_kl":output["mean_kl"],"minimum_unclipped_row_kl":output["minimum_unclipped_row_kl"]}
    derivatives["passed"] = bool(all(derivatives[k]<1e-13 for k in ["compressed_minus_full_max_abs","gradient_full_max_abs","hvp_full_max_abs"])
        and derivatives["gradient_finite_difference_max_abs"]<5e-8
        and derivatives["hvp_finite_difference_max_abs"]<5e-8 and derivatives["zero_update_kl"]==0.
        and -1e-14<=derivatives["hessian_quadratic"]<=derivatives["hessian_upper"]+1e-14)
    h = np.array([[1.,0.,0.,0.],[0.,1.,0.,0.]])
    protection = np.array([[0.,0.,0.,1.]])
    q = np.diag([1.,2.,3.,4.])
    lift, geometry = joint_feature_lift(h,r,protection,q)
    projected = lift@(lift.T@q@u)
    geometry["target_output_difference"] = float(np.max(np.abs(h@(projected-u))))
    geometry["calibration_output_difference"] = float(np.max(np.abs(r@(projected-u))))
    lost = np.array([0.,0.,1.,0.])
    geometry["target_only_missing_direction_target_norm"] = float(np.linalg.norm(h@lost))
    geometry["target_only_missing_direction_calibration_norm"] = float(np.linalg.norm(r@lost))
    geometry["passed"] = bool(geometry["joint_rank"]==3 and geometry["protection_rank"]==1
        and geometry["target_output_difference"]<1e-13 and geometry["calibration_output_difference"]<1e-13
        and geometry["target_only_missing_direction_target_norm"]==0
        and geometry["target_only_missing_direction_calibration_norm"]>0)
    # Non-diagonal Q and a genuine joint-null component: the observable rows
    # fix coordinates 1..3, protection fixes coordinate 5, and coordinate 4
    # has a separate analytic minimum-energy value.
    dense_cholesky = np.array([[2.,0.,0.,0.,0.],
                              [.5,1.5,0.,0.,0.],
                              [.25,-.25,1.25,0.,0.],
                              [.5,.25,-.5,1.,0.],
                              [0.,.25,.125,-.25,1.75]])
    dense_metric = dense_cholesky@dense_cholesky.T
    dense_h = np.array([[1.,0.,0.,0.,0.],[0.,1.,0.,0.,0.]])
    dense_r = np.array([[1.,1.,1.,0.,0.],[.3,.2,-.7,0.,0.],[-.2,.6,.5,0.,0.]])
    dense_p = np.array([[0.,0.,0.,0.,1.]])
    dense_u = np.array([[.2,-.3],[-.1,.4],[.35,-.2],[2.,-1.5],[0.,0.]])
    dense_lift, dense_geometry = joint_feature_lift(dense_h,dense_r,dense_p,dense_metric)
    dense_projected = dense_lift@(dense_lift.T@dense_metric@dense_u)
    dense_removed = dense_u-dense_projected
    analytic_projected = dense_u.copy()
    analytic_projected[3] = -(dense_metric[3,:3]@dense_u[:3])/dense_metric[3,3]
    energy_before = float(.5*np.sum(dense_u*(dense_metric@dense_u)))
    energy_after = float(.5*np.sum(dense_projected*(dense_metric@dense_projected)))
    energy_removed = float(.5*np.sum(dense_removed*(dense_metric@dense_removed)))
    dense_geometry.update({
        "metric_off_diagonal_norm":float(np.linalg.norm(dense_metric-np.diag(np.diag(dense_metric)))),
        "input_protection_max_abs":float(np.max(np.abs(dense_p@dense_u))),
        "projected_protection_max_abs":float(np.max(np.abs(dense_p@dense_projected))),
        "target_output_difference":float(np.max(np.abs(dense_h@(dense_projected-dense_u)))),
        "calibration_output_difference":float(np.max(np.abs(dense_r@(dense_projected-dense_u)))),
        "analytic_projection_max_abs_difference":float(np.max(np.abs(dense_projected-analytic_projected))),
        "removed_frobenius_norm":float(np.linalg.norm(dense_removed)),
        "energy_before":energy_before,"energy_after":energy_after,"energy_removed":energy_removed,
        "metric_cross_inner_product":float(np.sum(dense_projected*(dense_metric@dense_removed))),
        "pythagorean_residual":energy_before-energy_after-energy_removed})
    dense_geometry["passed"] = bool(dense_geometry["protection_rank"]==1
        and dense_geometry["joint_rank"]==3 and dense_geometry["protected_width"]==4
        and dense_geometry["metric_off_diagonal_norm"]>0
        and dense_geometry["input_protection_max_abs"]==0
        and dense_geometry["projected_protection_max_abs"]<1e-11
        and dense_geometry["errors"]["metric_orthonormality"]<1e-11
        and dense_geometry["target_output_difference"]<1e-11
        and dense_geometry["calibration_output_difference"]<1e-11
        and dense_geometry["analytic_projection_max_abs_difference"]<1e-11
        and dense_geometry["removed_frobenius_norm"]>1
        and energy_before>energy_after and energy_removed>0
        and abs(dense_geometry["metric_cross_inner_product"])<1e-11
        and abs(dense_geometry["pythagorean_residual"])<1e-11)
    rho=.95
    m=math.log(rho/(1-rho))
    logcosh=lambda x: float(np.logaddexp(x,-x)-math.log(2.))
    toy=[]
    for kappa in [0.,.1,1.,10.,100.]:
        u2=0. if kappa==0 else brentq(lambda x:x+.5*kappa*math.tanh((m+x)/2),-m,0.,xtol=1e-14,rtol=1e-14)
        kl=logcosh((m+u2)/2)
        energy=.5*(m*m+u2*u2)
        calibration_derivative=.5*kappa*math.tanh((m+u2)/2)
        linear_multiplier=m-u2
        nll_multiplier=linear_multiplier/(1-rho)
        target_probability=1/(1+math.exp(-m))
        nll_constraint=math.log1p(math.exp(-m))+math.log(rho)
        linear_stationarity=[m+calibration_derivative-linear_multiplier,
                             u2+calibration_derivative]
        nll_stationarity=[m+calibration_derivative-nll_multiplier*(1-target_probability),
                          u2+calibration_derivative]
        row={"kappa":kappa,"u":[m,u2],"calibration_kl":kl,"energy":energy,
             "joint_objective":energy+kappa*kl,
             "target_only_objective":m*m/2+kappa*logcosh(m/2),
             "stationarity_u2":u2+calibration_derivative,
             "linear_margin_multiplier":linear_multiplier,"path_nll_multiplier":nll_multiplier,
             "linear_margin_constraint":0.,"path_nll_constraint":nll_constraint,
             "target_probability":target_probability,
             "linear_margin_stationarity":linear_stationarity,"path_nll_stationarity":nll_stationarity,
             "path_nll_complementarity":nll_multiplier*nll_constraint}
        row["passed"]=bool(abs(row["stationarity_u2"])<1e-12
                          and row["linear_margin_multiplier"]>0 and row["path_nll_multiplier"]>0
                          and max(abs(x) for x in linear_stationarity)<1e-12
                          and max(abs(x) for x in nll_stationarity)<1e-12
                          and abs(nll_constraint)<1e-14
                          and abs(row["path_nll_complementarity"])<1e-12
                          and row["joint_objective"]<=row["target_only_objective"]+1e-13)
        toy.append(row)
    pareto=all(toy[i+1]["calibration_kl"]<=toy[i]["calibration_kl"] and toy[i+1]["energy"]>=toy[i]["energy"] for i in range(4))
    conflict={"same_target_and_calibration_bernoulli_KL_lower_bound":.5*math.log(.5/rho)+.5*math.log(.5/(1-rho)),
              "logcosh_identity":logcosh(m/2)}
    conflict["passed"]=abs(conflict["same_target_and_calibration_bernoulli_KL_lower_bound"]-conflict["logcosh_identity"])<1e-14
    invalid=[]
    for name,call in [("duplicate_writable",lambda:prepare_calibration(r,z,[1,1])),
                      ("all_columns_writable",lambda:prepare_calibration(r,z,list(range(7)))),
                      ("wrong_update_shape",lambda:model.evaluate(np.zeros((3,2)))),
                      ("nonfinite_update",lambda:model.evaluate(np.full((4,2),np.nan))),
                      ("indefinite_metric",lambda:joint_feature_lift(h,r,protection,-np.eye(4)))]:
        try:
            call()
            invalid.append({"name":name,"refused":False})
        except (ValueError,np.linalg.LinAlgError):
            invalid.append({"name":name,"refused":True})
    result={"schema":"pft.functional-kl.synthetic-review.v1","runtime":{"python":platform.python_version(),"numpy":np.__version__,"scipy":scipy.__version__},
            "source_sha256":{f:hashlib.sha256(Path(__file__).with_name(f).read_bytes()).hexdigest() for f in ["functional_kl.py","run_synthetic_review.py"]},
            "derivatives":derivatives,"joint_geometry":geometry,"non_diagonal_joint_null_geometry":dense_geometry,
            "analytic_toy":toy,"pareto_monotonicity":pareto,
            "same_condition_conflict":conflict,"invalid_input_controls":invalid,"model_calls":0,"physical_owner_jobs":0,"hia_executions":0,
            "scientific_scope":"Fixed synthetic algebra/derivative/reduction validation and one-dimensional analytic example, not model quality or a trained candidate.",
            "passed":bool(derivatives["passed"] and geometry["passed"] and dense_geometry["passed"]
                          and all(t["passed"] for t in toy) and pareto and conflict["passed"] and all(x["refused"] for x in invalid)),
            "wall_seconds":time.perf_counter()-started}
    with Path(__file__).with_name("SYNTHETIC_RESULTS.json").open("x") as stream:
        json.dump(result,stream,indent=2,allow_nan=False)
        stream.write("\n")
    print(json.dumps(result,allow_nan=False))


if __name__=="__main__":
    main()
