#!/usr/bin/env python3
"""Read-only saved-data bounds; no model, law, solver, training or network."""
import time
START_WALL = time.perf_counter()
START_CPU = time.process_time()
import argparse
import csv
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import platform
import sys
import traceback
import zipfile
import numpy as np

ARCHIVE_SHA = "68004d36837b091dd4c0f6cf22163d8ba66438f7d8488cb4d6b1048f90b0725f"
ARCHIVE_SIZE = 21510946
VARIANTS = ["linear_sum", "column_max", "column_max_state_cap"]
TAUS = [-1.0, -0.5, -0.25, -0.125, 1.0, 0.5, 0.25, 0.125]
ROOT = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument("--archive", required=True)
parser.add_argument("--out", required=True)
args = parser.parse_args()
out = Path(args.out)
out.mkdir(exist_ok=False)
(out / "trajectories").mkdir()
np.seterr(over="raise", invalid="raise", divide="raise")
errors = []
checks = []
inputs = {}
candidates = []
matrices = []
example_rows = []
counts = {
    "model_forwards": 0, "body_vjp": 0, "body_jvp": 0,
    "new_model_finite_differences": 0, "law_replays": 0,
    "training_updates": 0, "solver_calls": 0, "cloud_requests": 0,
    "constant_field_points": 0, "forced_rows_read": 0,
    "inverse_drive_rows_checked": 0, "candidate_residual_rows": 0,
    "recurrence_cell_updates": 0, "fixed_head_rows": 0,
    "ce_rows": 0, "softmax_rows": 0, "rounds_complete": 0,
    "candidates_complete": 0, "examples_complete": 0,
}
check_stream = gzip.open(out / "CHECKS.jsonl.gz", "wt", encoding="utf8")
example_stream = gzip.open(out / "EXAMPLES.jsonl.gz", "wt", encoding="utf8")

def sha(b):
    return hashlib.sha256(b).hexdigest()

def write_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n")

def check(name, ok, **details):
    record = {"name": name, "passed": bool(ok), **details}
    checks.append(record)
    check_stream.write(json.dumps(record, allow_nan=False) + "\n")
    return bool(ok)

def require(name, ok, **details):
    if not check(name, ok, **details):
        raise ValueError(name)

def close_check(name, x, y, atol=1e-11, rtol=2e-12):
    x, y = np.asarray(x), np.asarray(y)
    if x.shape != y.shape:
        return require(name, False, left_shape=list(x.shape), right_shape=list(y.shape))
    difference = np.abs(x - y)
    tolerance = atol + rtol * np.maximum(np.abs(x), np.abs(y))
    return require(name, np.all(np.isfinite(x)) and np.all(np.isfinite(y)) and
                   np.all(difference <= tolerance),
                   maximum_absolute_error=float(np.max(difference)) if x.size else 0.0,
                   absolute_tolerance=atol, relative_tolerance=rtol)

def finite_json(v):
    if isinstance(v, np.ndarray):
        return v.tolist()
    if isinstance(v, np.generic):
        return v.item()
    return v

def stats(a):
    a = np.asarray(a, dtype=float).ravel()
    if not a.size:
        return {"count": 0}
    require("summary_finite", np.all(np.isfinite(a)))
    return {"count": int(a.size), "min": float(a.min()),
            "median": float(np.median(a)), "mean": float(a.mean()),
            "p95": float(np.quantile(a, .95)), "max": float(a.max())}

def safe_ratio(numerator, denominator):
    return float(numerator / denominator) if denominator > 0 else None

try:
    freeze = json.loads((ROOT / "FREEZE.json").read_text())
    for e in freeze["files"]:
        b = (ROOT / e["path"]).read_bytes()
        require("frozen_source:" + e["path"], len(b) == e["bytes"] and sha(b) == e["sha256"])
    raw = Path(args.archive).read_bytes()
    require("whole_archive", len(raw) == ARCHIVE_SIZE and sha(raw) == ARCHIVE_SHA)
    z = zipfile.ZipFile(io.BytesIO(raw))
    artifact = json.loads(z.read("ARTIFACTS.json"))
    artifact_entries = {e["path"]: e for e in artifact["files"]}

    def read(name):
        b = z.read(name)
        e = artifact_entries[name]
        if name not in inputs:
            require("input:" + name, len(b) == e["bytes"] and sha(b) == e["sha256"])
            inputs[name] = {"bytes": len(b), "sha256": sha(b)}
        return b

    def jread(name):
        return json.loads(read(name))

    def f64(name, shape):
        b = read(name)
        require("array_size:" + name, len(b) == int(np.prod(shape)) * 8)
        x = np.frombuffer(b, dtype="<f8").reshape(shape)
        require("array_finite:" + name, np.all(np.isfinite(x)))
        return x

    def csv_rows(name):
        rows = list(csv.DictReader(io.StringIO(read(name).decode("utf8"))))
        require("csv_row_count:" + name, len(rows) == 32)
        samples = np.array([int(x["sample"]) for x in rows])
        labels = np.array([int(x["label"]) for x in rows])
        features = np.array([[float(x["f" + str(i)]) for i in range(8)] for x in rows])
        logits = np.array([[float(x["l" + str(i)]) for i in range(10)] for x in rows])
        ces = np.array([float(x["ce"]) for x in rows])
        predictions = np.array([int(x["prediction"]) for x in rows])
        mass = np.array([float(x["maximum_mass_error"]) for x in rows])
        minimum = np.array([float(x["minimum_probability"]) for x in rows])
        require("csv_finite:" + name, np.all(np.isfinite(features)) and
                np.all(np.isfinite(logits)) and np.all(np.isfinite(ces)))
        return samples, labels, features, logits, ces, predictions, mass, minimum

    # Native source constants, independently tied to the frozen source text.
    source = (ROOT / "input-source/hcsn_qvi.rs").read_text()
    expected_declarations = [
        "pub const MU: f64 = -0.5;", "pub const SIGMA: f64 = 0.25;",
        "pub const R: f64 = 0.5;", "pub const Q: f64 = 1.0;",
        "pub const RESET: f64 = 0.2;", "pub const TAU: f64 = 0.1;",
        "pub const LOW: f64 = -0.45;", "pub const HIGH: f64 = -0.05;",
        "pub const RELAXATION: f64 = 1.5;", "pub const LENGTH: f64 = 2.0;",
        "pub const SPACING: f64 = 0.05;", "pub const AGE: usize = 8;",
        "pub const DT: f64 = TAU / AGE as f64;",
    ]
    require("actual_constant_declarations", all(s in source for s in expected_declarations))
    mu, sigma, discount, Q, reset, tau = -.5, .25, .5, 1., .2, .1
    low, high, rho, length, spacing, age = -.45, -.05, 1.5, 2., .05, 8
    span, dt, diffusion = high - low, tau / age, .5 * sigma * sigma
    disc = math.sqrt(mu * mu + 4. * diffusion * discount)
    kp = (-mu + disc) / (2. * diffusion)
    km = -discount / (diffusion * kp)
    root_exp = math.exp((km - kp) * length)
    a_upper = -math.expm1(km * length) / -math.expm1((km - kp) * length)
    a = a_upper * math.exp(-kp * length)
    bw = 1. - a
    hit_denom = kp - km * root_exp

    def exp_remainder(value):
        if abs(value) > .5:
            return math.expm1(value) - value
        term = .5 * value * value
        result = term
        for n in range(3, 25):
            term *= value / n
            result += term
        return result

    def field_point(y):
        counts["constant_field_points"] += 1
        call = -Q / discount * (a * exp_remainder(kp * y) / kp +
                                bw * exp_remainder(km * y) / km)
        hit_dy = kp * km / hit_denom * math.exp(km * y) * -math.expm1((km - kp) * (length - y))
        call_dyy = -Q / discount * (
            kp * a_upper * math.exp(kp * (y - length)) +
            km * bw * math.exp(km * y))
        return {"y": y, "call": call, "hit_dy": hit_dy, "call_dyy": call_dyy}

    points = {key: field_point(value) for key, value in
              [("zero", 0.), ("upper", length), ("gap_low_boundary", reset-low),
               ("gap_high_boundary", reset-high)]}
    call_scale = points["upper"]["call"]
    H1 = -points["zero"]["hit_dy"]
    missing = -math.expm1(-discount * tau)
    delta = math.exp(-discount * tau)
    waiting = np.array([math.exp(-discount * (i + .5) * dt) for i in range(age)])
    gamma = []
    for b, key in [(low, "gap_low_boundary"), (high, "gap_high_boundary")]:
        intercept = (Q*b + diffusion*points["zero"]["call_dyy"]) / discount
        gamma.append((waiting * (intercept + points[key]["call"]) - intercept) / call_scale)
    FC = max(1., float(np.max(np.abs(gamma))))
    LC, LP = Q / (discount * call_scale), 2. * H1 / missing
    cv, cb = dt / spacing, 3. / (2. * spacing)
    vmax = rho * span
    max_relative = max(abs(mu-vmax), abs(mu+vmax))
    min_rate = diffusion / spacing**2 - max_relative / (2.*spacing)
    max_outgoing = 3.*diffusion / spacing**2 + max_relative / (2.*spacing)
    min_stay = 1. - dt * max_outgoing
    require("domain_physics", 0 < dt*rho < 1 and min_rate > 0 and min_stay > 0 and
            2*spacing < reset-high <= reset-low < length-2*spacing)
    require("positive_observation_constants", call_scale > 0 and H1 > 0 and
            missing > 0 and FC > 0 and LC > 0 and LP > 0)
    constants = {
        "scope": "Binary64 evaluation of declared analytic bounds, no interval enclosure",
        "physics": dict(mu=mu,sigma=sigma,discount=discount,Q=Q,reset=reset,tau=tau,
                        low=low,high=high,span=span,rho=rho,L=length,h=spacing,dt=dt,
                        diffusion=diffusion),
        "analytic_points": points, "call_scale": call_scale, "H1": H1,
        "delta": delta, "missing": missing, "age_gamma_endpoints": np.asarray(gamma).tolist(),
        "F_C": FC, "L_C": LC, "L_P": LP, "c_v": cv, "c_b": cb,
        "domain": {"maximum_abs_velocity": vmax, "minimum_transition_rate": min_rate,
                   "minimum_pre_reflection_stay": min_stay,
                   "reset_gap": [reset-high, reset-low], "dt_rho": dt*rho},
    }
    write_json(out / "CONSTANTS.json", constants)

    initial = f64("direct_search/INITIAL.f64le", (166,))
    weights = initial[76:156].reshape(8,10)
    bias = initial[156:166]
    mutable = [24+i for i in range(4)] + [48+i for i in range(4)] + list(range(52,68)) + list(range(36,44))
    frozen = np.array([i for i in range(166) if i not in mutable])
    require("frozen_support_count", len(mutable) == 32 and len(set(mutable)) == 32 and len(frozen) == 134)
    pair_abs = np.abs(weights[:,:,None]-weights[:,None,:])
    head_linf = float(np.max(pair_abs.sum(axis=0)))
    head_l2 = float(np.max(np.sqrt((pair_abs*pair_abs).sum(axis=0))))

    def head(features, labels):
        counts["fixed_head_rows"] += len(features)
        logits = features @ weights + bias
        maximum = logits.max(axis=1)
        exponential = np.exp(logits - maximum[:,None])
        denom = exponential.sum(axis=1)
        counts["ce_rows"] += len(features)
        counts["softmax_rows"] += len(features)
        ce = maximum + np.log(denom) - logits[np.arange(len(labels)),labels]
        return logits, ce, exponential/denom[:,None]

    def radius(budget, gradient, labels):
        result = np.full((len(labels),2), np.nan)
        for i, label in enumerate(labels):
            D = float(budget[i])
            if D <= 0:
                continue
            for norm_index in range(2):
                dual = 1 if norm_index == 0 else 2
                G = float(np.linalg.norm(gradient[i],ord=dual))
                S = head_linf if norm_index == 0 else head_l2
                Sy = float(np.max(np.linalg.norm(weights-weights[:,label,None],ord=dual,axis=0)))
                if S <= 0 or Sy <= 0:
                    continue
                rH = 2.*D/(G+math.sqrt(G*G+S*S*D/2.))
                result[i,norm_index] = max(rH,D/Sy)
        return result

    def first_cap(flags):
        present = flags.any(axis=1)
        value = np.argmax(flags,axis=1)+1
        return np.where(present,value,-1)

    def bound_upper(features_bound, gradient, labels):
        linear = np.sum(np.abs(gradient)*features_bound,axis=1)
        ranges = np.einsum("nj,jkl->nkl",features_bound,pair_abs,optimize=False).max(axis=(1,2))
        quadratic = linear + ranges*ranges/8.
        linear_ce = np.empty(len(labels))
        for n,label in enumerate(labels):
            linear_ce[n] = np.max(np.sum(np.abs(weights-weights[:,label,None]) *
                                        features_bound[n,:,None],axis=0))
        return np.minimum(quadratic,linear_ce)

    for round_index in range(24):
        prefix = f"direct_search/round_{round_index:02d}"
        try:
            evidence = jread(prefix+"/direct/EVIDENCE_ROWS.json")
            require(f"complete_rows:{round_index}", evidence["steps_per_example"]==80 and
                    evidence["q_rows"]["rows"]==10240 and evidence["collocation_rows"]["rows"]==10240 and
                    evidence["collocation_rows"]["columns"]==["1","self","lower0","lower1","lower2","lower3","negative_Call","Risk","drive"])
            direct = jread(prefix+"/direct/DIRECT_SUMMARY.json")
            require(f"native_direct_completed:{round_index}", direct["usable"] is True and
                    direct["fatal_invariant_failure"] is False and
                    direct["counters"]["forced_examples_completed"] == 32)
            rows = f64(prefix+"/direct/COLLOCATION_ROWS.f64le",(32,80,4,9))
            qrows = f64(prefix+"/direct/Q_ROWS.f64le",(32,80,4,2))
            counts["forced_rows_read"] += 10240
            targets = jread(prefix+"/direct/TARGETS.json")["examples"]
            collocation = jread(prefix+"/direct/COLLOCATION.json")
            forced_records = collocation["examples"]
            require(f"forced_complete:{round_index}", len(targets)==32 and len(forced_records)==32 and
                    all(t["position"]==i and t["stage"]=="complete" for i,t in enumerate(targets)) and
                    all(t["position"]==i for i,t in enumerate(forced_records)) and
                    collocation["maximum_lower_state_error"]==0 and
                    collocation["maximum_mean_final_feature_error"]<=1e-12)
            sample, labels, base_features, base_logits, base_ce, _, _, _ = csv_rows(prefix+"/BASELINE.csv")
            expected_samples=np.array([(37*(32*round_index+j)+17)%1000 for j in range(32)])
            require(f"sample_schedule:{round_index}", np.array_equal(sample,expected_samples) and
                    all(targets[i]["label"]==int(labels[i]) for i in range(32)))
            forced_features=np.array([r["actual_features"] for r in forced_records])
            displacement=np.array([t["adjusted_target"] for t in targets])
            close_check(f"forced_baseline:{round_index}",[r["baseline_features"] for r in forced_records],base_features)
            close_check(f"forced_target:{round_index}",forced_features,base_features+displacement,atol=1e-12,rtol=0.)
            require(f"forced_design_domain:{round_index}", np.all(rows[:,:,:,0]==1.) and
                    np.max(np.abs(rows[:,:,:,1:6]))<=1.+1e-12 and
                    np.max(np.abs(rows[:,:,:,6]))<=FC+1e-12 and
                    np.min(rows[:,:,:,7])>=-1e-12 and np.max(rows[:,:,:,7])<=1.+1e-12)
            beta=np.array([t["beta"] for t in targets])[:,None,None]
            reference_q=qrows[:,:,:,0]+beta*qrows[:,:,:,1]
            inverse_q=1./(1.+np.exp(-rows[:,:,:,8]))
            counts["inverse_drive_rows_checked"] += 10240
            require(f"forced_reference_q_domain:{round_index}", np.min(reference_q)>0 and np.max(reference_q)<1)
            close_check(f"saved_inverse_drive:{round_index}",reference_q,inverse_q,atol=2e-11,rtol=0.)
            head_base, checked_base_ce, _=head(base_features,labels)
            close_check(f"base_logits:{round_index}",head_base,base_logits)
            close_check(f"base_ce:{round_index}",checked_base_ce,base_ce)
            forced_logits, forced_ce, forced_probability=head(forced_features,labels)
            budget=checked_base_ce-forced_ce
            qtarget=forced_probability.copy()
            qtarget[np.arange(32),labels]-=1.
            gradient=qtarget@weights.T
            radii=radius(budget,gradient,labels)
            selection=jread(prefix+"/SELECTION.json")
            require(f"selection_candidate_count:{round_index}",len(selection["candidates"])==8)
            round_residual=[]
            round_traces=[]
            round_features=[]
            round_errors=[]
            round_theta=[]
            round_flags=[]
            round_candidate_ids=[]
            for candidate_index in range(8):
                cprefix=prefix+f"/candidate_{candidate_index}"
                try:
                    candidate=jread(cprefix+"/CANDIDATE.json")
                    require(f"native_candidate_evaluated:{round_index}:{candidate_index}",
                            candidate["index"]==candidate_index and candidate["tau"]==TAUS[candidate_index] and
                            candidate["evaluated"] is True and candidate["status"]=="evaluated" and candidate["frozen134"] is True)
                    theta=np.array(candidate["installed_effective"],dtype=float)
                    require(f"actual_effective_shape:{round_index}:{candidate_index}",
                            theta.shape==(4,8) and np.all(np.isfinite(theta)) and np.all(theta[:,6:]>=1e-8))
                    raw_theta=f64(cprefix+"/PARAMETERS.f64le",(166,))
                    require(f"actual_frozen134:{round_index}:{candidate_index}",
                            np.array_equal(raw_theta.view("<u8")[frozen],initial.view("<u8")[frozen]))
                    extracted=np.empty((4,8))
                    for upper in range(4):
                        indices=[24+upper,48+upper]+list(range(52+4*upper,56+4*upper))+[36+2*upper,37+2*upper]
                        extracted[upper]=raw_theta[indices]
                        for j in [6,7]:
                            v=float(extracted[upper,j])
                            extracted[upper,j]=max(v,0.)+math.log1p(math.exp(-abs(v)))
                    close_check(f"installed_effective_cross_libm:{round_index}:{candidate_index}",
                                theta,extracted,atol=5e-15,rtol=5e-15)
                    c_sample,c_labels,free_features,free_logits,free_ce,_,mass,minimum=csv_rows(cprefix+"/PREDICTIONS.csv")
                    require(f"candidate_row_identity:{round_index}:{candidate_index}",
                            np.array_equal(c_sample,sample) and np.array_equal(c_labels,labels))
                    head_free,checked_free_ce,_=head(free_features,labels)
                    close_check(f"free_logits:{round_index}:{candidate_index}",head_free,free_logits)
                    close_check(f"free_ce:{round_index}:{candidate_index}",checked_free_ce,free_ce)
                    residual=np.einsum("ntij,ij->nti",rows[:,:,:,:8],theta,optimize=False)-rows[:,:,:,8]
                    counts["candidate_residual_rows"]+=residual.size
                    A_self=2*np.abs(theta[:,1])/span
                    A_call=theta[:,6]*LC
                    A_risk=theta[:,7]*LP
                    A=A_self+A_call+A_risk
                    G=theta[:,6]*FC+theta[:,7]
                    alpha=1-dt*rho+dt*rho*span*A/4.
                    lam=dt*rho*span*G/4.
                    eta=dt*rho*span/4.
                    av=rho*(1+span*A/4.)
                    gv=rho*span*G/4.
                    ev=rho*span/4.
                    M=np.empty((4,2,2))
                    M[:,0,0]=alpha
                    M[:,0,1]=lam
                    M[:,1,0]=cv*av+cb*alpha
                    M[:,1,1]=1+cv*gv+cb*lam
                    q=np.array([eta,cv*ev+cb*eta])
                    spectral=(M[:,0,0]+M[:,1,1]+np.sqrt((M[:,0,0]-M[:,1,1])**2+
                              4*M[:,0,1]*M[:,1,0]))/2.
                    require(f"nonnegative_bound_matrix:{round_index}:{candidate_index}",
                            np.all(M>=0) and np.all(q>=0) and np.all(M[:,1,1]>=1))
                    trajectories=np.zeros((3,32,81,4,2))
                    cap_flags=np.zeros((32,80,4,2),dtype=np.uint8)
                    for t in range(80):
                        abs_r=np.abs(residual[:,t,:])
                        old=trajectories[0,:,t]
                        trajectories[0,:,t+1]=np.einsum("cij,ncj->nci",M,old,optimize=False)+abs_r[:,:,None]*q
                        for variant in (1,2):
                            B=trajectories[variant,:,t,:,0]
                            E=trajectories[variant,:,t,:,1]
                            raw_B=alpha*B+lam*E+eta*abs_r
                            next_B=np.minimum(span,raw_B) if variant==2 else raw_B
                            V=av*B+gv*E+ev*abs_r
                            raw_E=E+np.maximum(cv*V,cb*next_B)
                            next_E=np.minimum(2.,raw_E) if variant==2 else raw_E
                            trajectories[variant,:,t+1,:,0]=next_B
                            trajectories[variant,:,t+1,:,1]=next_E
                            if variant==2:
                                cap_flags[:,t,:,0]=raw_B>=span
                                cap_flags[:,t,:,1]=raw_E>=2.
                    counts["recurrence_cell_updates"]+=3*residual.size
                    require(f"trajectory_finite:{round_index}:{candidate_index}",np.all(np.isfinite(trajectories)))
                    require(f"ordered_bounds:{round_index}:{candidate_index}",
                            np.all(trajectories[1]<=trajectories[0]+1e-12*(1+trajectories[0])) and
                            np.all(trajectories[2]<=trajectories[1]+1e-12*(1+trajectories[1])))
                    feature_bounds=np.concatenate(
                        [(2./span)*trajectories[:,:,1:,:,0].mean(axis=2),
                         (2./span)*trajectories[:,:,-1,:,0]],axis=2)
                    actual_error=free_features-forced_features
                    actual_inf=np.max(np.abs(actual_error),axis=1)
                    actual_l2=np.linalg.norm(actual_error,axis=1)
                    for variant,name in enumerate(VARIANTS):
                        require(f"saved_feature_within_bound:{round_index}:{candidate_index}:{name}",
                                np.all(np.abs(actual_error)<=feature_bounds[variant]+1e-10+
                                       2e-12*feature_bounds[variant]),
                                max_actual_feature_error=float(np.max(np.abs(actual_error))),
                                min_bound=float(np.min(feature_bounds[variant])))
                    logits_error=actual_error@weights
                    signed_upper=np.minimum(np.sum(qtarget*logits_error,axis=1)+
                                            np.ptp(logits_error,axis=1)**2/8.,
                                            logits_error.max(axis=1)-logits_error[np.arange(32),labels])
                    actual_change=checked_free_ce-checked_base_ce
                    actual_gap=budget-signed_upper
                    require(f"saved_signed_CE_bound:{round_index}:{candidate_index}",
                            np.all(actual_change<=-actual_gap+1e-10))
                    variant_upper=np.array([bound_upper(b,gradient,labels) for b in feature_bounds])
                    variant_gap=budget[None,:]-variant_upper
                    first_B=first_cap(cap_flags[:,:,:,0])
                    first_E=first_cap(cap_flags[:,:,:,1])
                    for upper in range(4):
                        matrices.append({"round":round_index,"candidate":candidate_index,"upper_cell":upper+4,
                            "theta":theta[upper].tolist(),"A_self":float(A_self[upper]),
                            "A_call":float(A_call[upper]),"A_risk":float(A_risk[upper]),
                            "A":float(A[upper]),"G":float(G[upper]),"M":M[upper].tolist(),
                            "q":q.tolist(),"upper_matrix_spectral_radius":float(spectral[upper])})
                    candidate_record={"round":round_index,"candidate":candidate_index,"tau":candidate["tau"],
                        "native_acceptable":candidate["acceptable"],
                        "native_selected":selection["selected_index"]==candidate_index,
                        "mean_target_budget":float(budget.mean()),
                        "actual_mean_saved_CE_change":float((free_ce-base_ce).mean()),
                        "actual_mean_head_CE_change":float(actual_change.mean()),
                        "actual_signed_mean_gap":float(actual_gap.mean()),
                        "actual_signed_CE_sufficient":bool(actual_gap.mean()>1e-10),
                        "actual_feature_error_inf":stats(actual_inf),
                        "residual_abs":stats(np.abs(residual)),
                        "upper_matrix_spectral_radius":spectral.tolist(),
                        "saved_maximum_mass_error":float(mass.max()),
                        "saved_minimum_probability":float(minimum.min()),
                        "variants":{}}
                    for variant,name in enumerate(VARIANTS):
                        b_inf=feature_bounds[variant].max(axis=1)
                        gap=variant_gap[variant]
                        candidate_record["variants"][name]={
                            "mean_gap":float(gap.mean()),"CE_sufficient":bool(gap.mean()>1e-10),
                            "gap_exceeds_gate_and_diagnostic_margin":bool(gap.mean()>2e-10),
                            "individual_positive_gap_count":int(np.count_nonzero(gap>1e-10)),
                            "feature_bound_inf":stats(b_inf),
                            "max_boundary_bound":float(trajectories[variant,:,:,:,0].max()),
                            "max_population_bound":float(trajectories[variant,:,:,:,1].max()),
                            "mean_U":float(variant_upper[variant].mean())}
                    candidate_record["state_caps"]={
                        "boundary_first_steps":first_B.tolist(),"population_first_steps":first_E.tolist(),
                        "boundary_hit_cell_steps":int(cap_flags[:,:,:,0].sum()),
                        "population_hit_cell_steps":int(cap_flags[:,:,:,1].sum()),
                        "boundary_saturated_at_final":int(np.count_nonzero(trajectories[2,:,-1,:,0]>=span)),
                        "population_saturated_at_final":int(np.count_nonzero(trajectories[2,:,-1,:,1]>=2.))}
                    candidates.append(candidate_record)
                    for n in range(32):
                        er={"round":round_index,"candidate":candidate_index,"position":n,
                            "sample":int(sample[n]),"label":int(labels[n]),"tau":candidate["tau"],
                            "native_acceptable":candidate["acceptable"],
                            "native_selected":selection["selected_index"]==candidate_index,
                            "budget_actual_forced_target":float(budget[n]),
                            "forced_actual_features":forced_features[n].tolist(),
                            "actual_free_feature_error":actual_error[n].tolist(),
                            "actual_error_inf":float(actual_inf[n]),"actual_error_l2":float(actual_l2[n]),
                            "actual_CE_change":float(actual_change[n]),"actual_signed_U":float(signed_upper[n]),
                            "actual_signed_gap":float(actual_gap[n]),
                            "radius_inf":float(radii[n,0]) if np.isfinite(radii[n,0]) else None,
                            "radius_l2":float(radii[n,1]) if np.isfinite(radii[n,1]) else None,
                            "residual_abs_max":float(np.abs(residual[n]).max()),
                            "residual_rms":float(np.sqrt(np.mean(residual[n]**2))),
                            "first_boundary_cap":first_B[n].tolist(),
                            "first_population_cap":first_E[n].tolist(),"variants":{}}
                        for variant,name in enumerate(VARIANTS):
                            b=feature_bounds[variant,n]
                            binf=float(np.max(b))
                            bl2=float(np.linalg.norm(b))
                            er["variants"][name]={"feature_bound":b.tolist(),"bound_inf":binf,
                                "bound_l2":bl2,"U":float(variant_upper[variant,n]),
                                "gap":float(variant_gap[variant,n]),
                                "bound_inf_over_actual_error":safe_ratio(binf,actual_inf[n]),
                                "bound_inf_over_radius":safe_ratio(binf,radii[n,0]) if np.isfinite(radii[n,0]) else None,
                                "bound_l2_over_radius":safe_ratio(bl2,radii[n,1]) if np.isfinite(radii[n,1]) else None}
                        example_rows.append(er)
                        example_stream.write(json.dumps(er,allow_nan=False)+"\n")
                    round_residual.append(residual)
                    round_traces.append(trajectories)
                    round_features.append(feature_bounds)
                    round_errors.append(actual_error)
                    round_theta.append(theta)
                    round_flags.append(cap_flags)
                    round_candidate_ids.append(candidate_index)
                    counts["candidates_complete"]+=1
                    counts["examples_complete"]+=32
                except Exception as exc:
                    errors.append({"scope":"candidate","round":round_index,"candidate":candidate_index,
                                   "type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()})
            if round_candidate_ids:
                np.savez_compressed(out/"trajectories"/f"round_{round_index:02d}.npz",
                    candidate_ids=np.array(round_candidate_ids,dtype=np.int16),
                    installed_theta=np.stack(round_theta),
                    residual=np.stack(round_residual),
                    bounds=np.stack(round_traces),
                    feature_bounds=np.stack(round_features),
                    actual_feature_error=np.stack(round_errors),
                    capped_flags=np.stack(round_flags),
                    samples=sample,labels=labels,forced_features=forced_features,
                    budget=budget,radii=radii)
            if len(round_candidate_ids)==8:
                counts["rounds_complete"]+=1
            print(json.dumps({"round":round_index,"candidates_completed":len(round_candidate_ids),
                              "total_errors":len(errors)}),flush=True)
        except Exception as exc:
            errors.append({"scope":"round","round":round_index,"type":type(exc).__name__,
                           "message":str(exc),"traceback":traceback.format_exc()})
    require("declared_complete_counts",counts["rounds_complete"]==24 and
            counts["candidates_complete"]==192 and counts["examples_complete"]==6144 and
            counts["forced_rows_read"]==245760 and counts["candidate_residual_rows"]==1966080)
except Exception as exc:
    errors.append({"scope":"run","type":type(exc).__name__,"message":str(exc),
                   "traceback":traceback.format_exc()})

# Always retain partial work and failures. No retries or source edits here.
write_json(out/"INPUT_USAGE.json",{"archive_path":args.archive,"archive_sha256":ARCHIVE_SHA,
                                 "members_read":len(inputs),"members":inputs})
write_json(out/"MATRICES.json",matrices)
write_json(out/"CANDIDATES.json",candidates)
write_json(out/"ERRORS.json",errors)
summary={}
if candidates:
    for name in VARIANTS:
        rows=[e["variants"][name] for e in example_rows]
        ratios=[r["bound_inf_over_actual_error"] for r in rows if r["bound_inf_over_actual_error"] is not None]
        radius_ratios=[r["bound_inf_over_radius"] for r in rows if r["bound_inf_over_radius"] is not None]
        summary[name]={
            "candidate_batch_CE_sufficient":sum(c["variants"][name]["CE_sufficient"] for c in candidates),
            "candidate_batch_gap_exceeds_gate_and_margin":sum(c["variants"][name]["gap_exceeds_gate_and_diagnostic_margin"] for c in candidates),
            "individual_CE_sufficient":sum(r["gap"]>1e-10 for r in rows),
            "feature_bound_inf":stats([r["bound_inf"] for r in rows]),
            "feature_bound_l2":stats([r["bound_l2"] for r in rows]),
            "bound_inf_over_actual_error":stats(ratios),
            "bound_inf_over_radius":stats(radius_ratios),
            "batch_gap":stats([c["variants"][name]["mean_gap"] for c in candidates])}
    boundary_first=[x for c in candidates for row in c["state_caps"]["boundary_first_steps"] for x in row if x>0]
    population_first=[x for c in candidates for row in c["state_caps"]["population_first_steps"] for x in row if x>0]
    summary["actual"]={
        "candidate_CE_decreased":sum(c["actual_mean_saved_CE_change"]<-1e-10 for c in candidates),
        "candidate_native_acceptable":sum(c["native_acceptable"] for c in candidates),
        "candidate_selected":sum(c["native_selected"] for c in candidates),
        "candidate_signed_CE_sufficient":sum(c["actual_signed_CE_sufficient"] for c in candidates),
        "feature_error_inf":stats([e["actual_error_inf"] for e in example_rows]),
        "target_budget":stats([e["budget_actual_forced_target"] for e in example_rows]),
        "residual_rms_per_example":stats([e["residual_rms"] for e in example_rows])}
    summary["caps"]={"first_boundary_step":stats(boundary_first),"first_population_step":stats(population_first),
        "boundary_final_saturated_cells":sum(c["state_caps"]["boundary_saturated_at_final"] for c in candidates),
        "population_final_saturated_cells":sum(c["state_caps"]["population_saturated_at_final"] for c in candidates),
        "boundary_hit_cell_steps":sum(c["state_caps"]["boundary_hit_cell_steps"] for c in candidates),
        "population_hit_cell_steps":sum(c["state_caps"]["population_hit_cell_steps"] for c in candidates)}
    summary["matrix_spectral_radius"]=stats([m["upper_matrix_spectral_radius"] for m in matrices])
    summary["A_terms"]={k:stats([m[k] for m in matrices]) for k in ["A_self","A_call","A_risk","A","G"]}
check_stream.close()
example_stream.close()
report={
    "schema":"joint-hcsn-upper32-saved-drive-propagation-v1",
    "complete":not errors and counts["candidates_complete"]==192,
    "passed_consistency":not errors and all(c["passed"] for c in checks),
    "scope":"Binary64 diagnostic on saved 192 Direct candidates; not interval proof, no body/law rerun",
    "protocol_sha256":sha((ROOT/"PROTOCOL.md").read_bytes()),
    "script_sha256":sha(Path(__file__).read_bytes()),
    "freeze_sha256":sha((ROOT/"FREEZE.json").read_bytes()),
    "environment":{"python":sys.version,"numpy":np.__version__,"platform":platform.platform()},
    "counts":counts,"check_count":len(checks),"failed_check_count":sum(not c["passed"] for c in checks),
    "error_count":len(errors),"summary":summary,
    "trajectory_schema":{
        "residual_axes":["candidate","example","old_time","upper_cell"],
        "bounds_axes":["candidate","variant","example","time_including_zero","upper_cell","B_or_E"],
        "variants":VARIANTS,"feature_order":["mean0","mean1","mean2","mean3","final0","final1","final2","final3"],
        "capped_flags_axes":["candidate","example","new_time","upper_cell","B_or_E"],
        "scalar":"IEEE754 binary64; cap flags uint8; numpy NPZ compressed; allow_pickle=False",
        "first_cap_steps":"one-based step, -1 if absent"},
    "wall_seconds_before_report_write":time.perf_counter()-START_WALL,
    "cpu_seconds_before_report_write":time.process_time()-START_CPU}
write_json(out/"REPORT.json",report)
files=[]
for f in sorted(out.rglob("*")):
    if f.is_file():
        b=f.read_bytes();files.append({"path":str(f.relative_to(out)),"bytes":len(b),"sha256":sha(b)})
write_json(out/"OUTPUT_MANIFEST.json",{"files":files,"files_count":len(files)})
print(json.dumps({"complete":report["complete"],"error_count":len(errors),"counts":counts,
                  "summary":summary,"wall_seconds":report["wall_seconds_before_report_write"],
                  "cpu_seconds":report["cpu_seconds_before_report_write"]},allow_nan=False),flush=True)
sys.exit(0 if report["complete"] and report["passed_consistency"] else 1)

