"""Independent read-only audit of saved multilayer finite-edit arrays.
Never imports producer code, calls an edit solve, SVD, pseudoinverse, W or root.
80-digit elementary forward references use exactly the saved binary64 inputs.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import time
import traceback
sys.dont_write_bytecode = True
import mpmath as mp
import numpy as np

COMMIT = "9f6b39f23341ff44ccf19bbea621586f0fdecd11"
MANIFEST = "6a34125b665ce814428ce9a17484d619a1cffe28ec0f69074ec5126ece6f0e45"
CASES = ["guarded_nontrivial", "risk_only_old_head_changes",
         "full_rank_guard_forces_zero", "out_of_guard_risk_drift"]
COUNTS = dict(guard_constructions=4, ridge_solves=4, baseline_forward_calls=12,
              path_forward_calls=60, prediction_calls=60, completed_cases=4)

def read(path):
    return json.loads(path.read_text(encoding="utf-8"))

def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False, allow_nan=False)
        f.write("\n")

def npzwrite(path, arrays):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as f:
        np.savez_compressed(f, **arrays)

def identity(path, name=None):
    b = path.read_bytes()
    return dict(file=name or path.name, bytes=len(b), sha256=hashlib.sha256(b).hexdigest())

def maxabs(a):
    a = np.asarray(a)
    return float(np.max(np.abs(a))) if a.size else 0.

def fro(a):
    a = np.asarray(a, dtype=float)
    return float(np.sqrt(np.sum(a*a)))

def ids(arrays):
    return {k: dict(shape=list(a.shape), dtype=a.dtype.str,
                    sha256=hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest())
            for k, a in sorted(arrays.items())}

class Checks:
    def __init__(self):
        self.rows = []

    def check(self, name, passed, **kw):
        self.rows.append(dict(check=name, passed=bool(passed), **kw))

    def close(self, name, x, y, atol, rtol=0.):
        x, y = np.asarray(x), np.asarray(y)
        valid = x.shape == y.shape and np.isfinite(x).all() and np.isfinite(y).all()
        e = np.abs(x-y) if valid else np.empty(0)
        lim = atol+rtol*np.abs(y)
        fraction = None
        if valid and e.size and not np.any((lim == 0) & (e != 0)):
            fraction = maxabs(np.divide(e, lim, out=np.zeros_like(e, dtype=float), where=lim != 0))
        self.check(name, valid and np.all(e <= lim),
                   maximum_absolute_error=maxabs(e) if valid else None,
                   maximum_error_fraction=fraction)

    def equal(self, name, x, y):
        x, y = np.asarray(x), np.asarray(y)
        self.check(name, x.shape == y.shape and np.array_equal(x, y),
                   actual_shape=list(x.shape), expected_shape=list(y.shape))

    def nonzero(self, name, x, minimum):
        x = np.asarray(x)
        self.check(name, np.isfinite(x).all() and maxabs(x) > minimum,
                   maximum_absolute_value=maxabs(x), strict_lower_bound=minimum)

class Audit:
    def __init__(self, root, out):
        self.root, self.out = root, out
        self.sources = root/"sources"
        self.results = root/"results_original_v1"
        self.controller = root/"execution_controller_original_v1"
        self.a, self.g = Checks(), Checks()
        self.cache, self.cases = {}, []
        self.reference_states = self.local_layers = self.cell_evaluations = 0
        self.max_errors = dict(mp_full_forward=0., mp_local_forward=0.,
            guarded_call_formula=0., guarded_risk_change=0.,
            protected_channels_change=0., protected_head_change=0.)

    def inventory(self):
        return [identity(p, str(p.relative_to(self.root)))
                for p in sorted(self.root.rglob("*")) if p.is_file()]

    def arrays(self, name):
        if name not in self.cache:
            with np.load(self.results/name, allow_pickle=False) as z:
                d = {k: z[k].copy() for k in z.files}
            valid = all(x.dtype.kind != "O" for x in d.values())
            finite = all(np.isfinite(x).all() for x in d.values() if x.dtype.kind in "biufc")
            self.a.check("arrays/"+name, valid and finite, array_keys=sorted(d))
            self.cache[name] = d
        return self.cache[name]

    def compare_map(self, prefix, actual, expected, atol=1e-11, rtol=1e-11):
        self.a.check(prefix+"/keys", set(actual) == set(expected),
                     missing=sorted(set(expected)-set(actual)), extra=sorted(set(actual)-set(expected)))
        for k in sorted(set(actual) & set(expected)):
            x, y = np.asarray(actual[k]), np.asarray(expected[k])
            if x.dtype.kind in "USb" or y.dtype.kind in "USb":
                self.a.equal(prefix+"/"+k, x, y)
            else:
                self.a.close(prefix+"/"+k, x, y, atol, rtol)

def parameters(cfg, case):
    p = {f"layer_{j}_{k}": np.asarray(v, dtype=float)
         for j, layer in enumerate(cfg["network_layers"]) for k, v in layer.items()}
    p.update({"head_"+k: np.asarray(v, dtype=float) for k, v in cfg["heads"][case["head"]].items()})
    return p

def mpmatrix(a):
    return mp.matrix([[mp.mpf(float(x)) for x in row] for row in np.asarray(a)])

def affine(A, x, b):
    ans = mpmatrix(A)*x
    for i in range(ans.rows):
        for n in range(ans.cols):
            ans[i, n] += mp.mpf(float(b[i]))
    return ans

def layer_reference(p, j, x):
    q = affine(p[f"layer_{j}_B"], x, p[f"layer_{j}_b"])
    v = affine(p[f"layer_{j}_D"], x, p[f"layer_{j}_d"])
    call, risk = mp.zeros(q.rows, q.cols), mp.zeros(q.rows, q.cols)
    for i in range(q.rows):
        for n in range(q.cols):
            z = mp.exp(q[i, n])
            f = z+mp.expm1(-z)
            logp = mp.log1p(z)-z
            call[i, n] = mp.log(f)-v[i, n]
            risk[i, n] = logp-mp.log(-mp.expm1(logp))
    channels = mp.matrix([[call[i, n] if i < call.rows else risk[i-call.rows, n]
                           for n in range(call.cols)] for i in range(2*call.rows)])
    return dict(input=x, log_z=q, log_decay=v, log_call=call, risk_logit=risk, channels=channels)

def convert(matrix):
    a = np.asarray([[float(matrix[i, j]) for j in range(matrix.cols)] for i in range(matrix.rows)])
    s = np.asarray([[mp.nstr(matrix[i, j], 80, strip_zeros=False)
                     for j in range(matrix.cols)] for i in range(matrix.rows)])
    return a, s

def verify_state(A, name, p, x, saved):
    refs, allkeys = {}, set()
    with mp.workdps(80):
        current = mpmatrix(x)
        for j in range(3):
            full = layer_reference(p, j, current)
            local = layer_reference(p, j, mpmatrix(saved[f"layer_{j}_input"]))
            for field, val in full.items():
                key = f"layer_{j}_{field}"; allkeys.add(key)
                ref, digits = convert(val)
                refs["full_"+key], refs["mp80_"+key] = ref, digits
                refs["error_"+key] = saved[key]-ref
                A.a.close(name+"/mp_full/"+key, saved[key], ref, 5e-12, 5e-12)
                A.max_errors["mp_full_forward"] = max(A.max_errors["mp_full_forward"], maxabs(saved[key]-ref))
            for field in ("log_z", "log_decay", "log_call", "risk_logit"):
                key = f"layer_{j}_{field}"
                ref, digits = convert(local[field])
                refs["local_"+key], refs["mp80_local_"+key] = ref, digits
                A.a.close(name+"/mp_local/"+key, saved[key], ref, 5e-12, 5e-12)
                A.max_errors["mp_local_forward"] = max(A.max_errors["mp_local_forward"], maxabs(saved[key]-ref))
            A.a.equal(name+f"/input_chain_{j}", saved[f"layer_{j}_input"],
                      x if j == 0 else saved[f"layer_{j-1}_channels"])
            A.a.equal(name+f"/channel_stack_{j}", saved[f"layer_{j}_channels"],
                      np.vstack((saved[f"layer_{j}_log_call"], saved[f"layer_{j}_risk_logit"])))
            current = full["channels"]
            A.local_layers += 1
            A.cell_evaluations += 2*full["log_z"].rows*full["log_z"].cols
        logits = mpmatrix(p["head_H_call"])*full["log_call"]+mpmatrix(p["head_H_risk"])*full["risk_logit"]
        for i in range(logits.rows):
            for n in range(logits.cols):
                logits[i, n] += mp.mpf(float(p["head_bias"][i]))
        for key, val in (("terminal_channels", current), ("old_head_logits", logits)):
            allkeys.add(key)
            ref, digits = convert(val)
            refs["full_"+key], refs["mp80_"+key], refs["error_"+key] = ref, digits, saved[key]-ref
            A.a.close(name+"/mp_full/"+key, saved[key], ref, 5e-12, 5e-12)
            A.max_errors["mp_full_forward"] = max(A.max_errors["mp_full_forward"], maxabs(saved[key]-ref))
    A.a.equal(name+"/terminal_alias", saved["terminal_channels"], saved["layer_2_channels"])
    A.a.check(name+"/state_key_coverage", allkeys == set(saved))
    npzwrite(A.out/"mp_references"/(name+".npz"), refs)
    A.reference_states += 1

def fit_gates(A, cfg, case, guard, fit, X, T, M, Q, R, Rref):
    g = A.g; prefix = case["id"]+"/fit_"; aa = ar = 1e-11; nz = .001
    PL, PR = np.diag(case["expected_left_mask"]), np.diag(cfg["expected_right_mask"])
    G = [np.asarray(x, dtype=float) for x in cfg["expected_propagation"]]
    Hc = np.asarray(cfg["heads"][case["head"]]["H_call"], dtype=float)
    hg = Hc@G[-1]
    blocks = [np.asarray(cfg["network_layers"][j]["B"], dtype=float)[:, :4]@G[j-1] for j in (1, 2)]
    if case["protect_old_head"]: blocks.append(hg)
    guard_ref = np.vstack(blocks)
    g.close(prefix+"guard", guard["guard"], guard_ref, aa, ar)
    for j in range(3): g.close(prefix+f"propagation_{j}", guard[f"G_{j}"], G[j], aa, ar)
    g.check(prefix+"guard_rank", fit["guard_retained_rank"] == case["expected_guard_rank"],
            observed=int(fit["guard_retained_rank"]), expected=case["expected_guard_rank"])
    g.check(prefix+"left_nullity", fit["left_nullity"] == 4-case["expected_guard_rank"])
    for label, x, y in (("left_projector", fit["left_projector"], PL),
                        ("right_projector", fit["right_projector"], PR),
                        ("left_symmetry", fit["left_projector"], fit["left_projector"].T),
                        ("left_idempotence", fit["left_projector"]@fit["left_projector"], PL),
                        ("Q_orthonormality", Q.T@Q, np.eye(Q.shape[1])),
                        ("analytic_ridge_reference", fit["R"], Rref),
                        ("input_gram", (PR@X)@(PR@X).T, 2*PR),
                        ("input_singular_values", fit["input_singular_values"], np.asarray([np.sqrt(2.)]*3+[0.]))):
        g.close(prefix+label, x, y, aa, ar)
    g.check(prefix+"positive_ridge_uses_full_input", fit["input_truncation_used"] is False)
    g.check(prefix+"full_rank_means_forced_zero", fit["retained_guard_forces_zero"] == (case["expected_guard_rank"] == 4))
    g.close(prefix+"fitted_guard_residual", guard_ref@fit["R"], np.zeros_like(fit["guard_residual"]), aa)
    g.close(prefix+"fitted_Q_protection", fit["R"]@Q, np.zeros_like(fit["R"]@Q), aa)
    g.close(prefix+"two_sided_feasibility", fit["R"], PL@fit["R"]@PR, aa, ar)
    normal = PL@((fit["R"]@X-T)@X.T+.25*fit["R"])@PR
    g.close(prefix+"projected_normal_equation", normal, np.zeros_like(normal), 1e-10)
    g.close(prefix+"saved_normal_equation", fit["projected_normal_residual"], normal, aa, ar)
    g.close(prefix+"original_target_residual", fit["target_residual"], fit["R"]@X-T, aa, ar)
    obj = float(np.sum((fit["R"]@X-T)**2)+.25*np.sum(fit["R"]**2))
    left_const = float(np.sum((T-PL@T)**2))
    g.close(prefix+"original_objective", fit["objective"], obj, aa, ar)
    g.close(prefix+"left_constant_retained", fit["objective_with_left_constant"], obj, aa, ar)
    g.close(prefix+"left_target_component", fit["left_unreachable_target"], T-PL@T, aa, ar)
    if case["expected_left_unreachable_nonzero"]:
        g.nonzero(prefix+"left_incompatible_target_is_retained", fit["left_unreachable_target"], nz)
    else:
        g.close(prefix+"no_left_incompatible_target", fit["left_unreachable_target"], np.zeros_like(T), aa)
    g.nonzero(prefix+"target_is_not_exactly_realized", fit["target_residual"], nz)
    if case["expected_guard_rank"] < 4:
        g.nonzero(prefix+"target_conflicts_with_Q", PL@M@Q, nz)
    else:
        g.close(prefix+"left_projection_annuls_all_target", PL@T, np.zeros_like(T), aa)
    active_head = hg@np.diag([0., 0., 1., 1.])
    g.nonzero(prefix+"old_head_guard_is_nonzero", hg, nz)
    g.nonzero(prefix+"old_head_guard_is_not_redundant_with_risk", active_head, nz)
    g.close(prefix+"applied_Q_protection", R@Q, np.zeros_like(R@Q), aa)
    if case["expected_risk_invariant"]:
        g.close(prefix+"applied_guard_feasible", guard_ref@R, np.zeros_like(guard_ref@R), aa)
    else:
        g.nonzero(prefix+"deliberate_guard_violation", guard_ref@R, nz)
    if case["expected_nonzero_edit"]:
        g.nonzero(prefix+"applied_edit_nonzero", R, nz)
    else:
        g.close(prefix+"only_zero_edit", R, np.zeros_like(R), 1e-12)
    return dict(expected_guard=guard_ref, expected_left_projector=PL, expected_right_projector=PR,
        analytic_R_reference=Rref, applied_R=R, applied_guard_residual=guard_ref@R, applied_Q_residual=R@Q,
        old_head_guard=hg, old_head_on_risk_nullspace=active_head, projected_target_on_Q=PL@M@Q,
        original_objective=obj, left_target_constant=left_const, recomputed_projected_normal_residual=normal)

def path_gates(A, cfg, case, name, X, baseline, state, R, scale, pred):
    g = A.g; prefix = name+"_"; na = nr = 1e-10; nz = .001
    G = [np.asarray(x, dtype=float) for x in cfg["expected_propagation"]]
    expected = [scale*(Gj@R@X) for Gj in G]
    out = dict(scale=scale, input=X)
    protected = name.endswith("/protected")
    for j in range(3):
        delta = {k: state[f"layer_{j}_{k}"]-baseline[f"layer_{j}_{k}"]
                 for k in ("log_z", "log_decay", "log_call", "risk_logit", "channels")}
        out.update({f"delta_layer_{j}_{k}": v for k, v in delta.items()})
        out[f"predicted_call_layer_{j}"] = expected[j]
        out[f"helper_predicted_call_layer_{j}"] = pred[f"layer_{j}"]
        out[f"call_prediction_error_layer_{j}"] = delta["log_call"]-expected[j]
        g.close(prefix+f"helper_prediction_{j}", pred[f"layer_{j}"], expected[j], na, nr)
        if j == 0 or case["expected_risk_invariant"]:
            for label, key in (("risk_preservation", "risk_logit"), ("q_preservation", "log_z")):
                g.close(prefix+f"{label}_{j}", state[f"layer_{j}_{key}"], baseline[f"layer_{j}_{key}"], na, nr)
            g.close(prefix+f"finite_call_propagation_{j}", delta["log_call"], expected[j], na, nr)
            A.max_errors["guarded_call_formula"] = max(A.max_errors["guarded_call_formula"], maxabs(delta["log_call"]-expected[j]))
            A.max_errors["guarded_risk_change"] = max(A.max_errors["guarded_risk_change"], maxabs(delta["risk_logit"]))
        if protected or scale == 0 or not case["expected_nonzero_edit"]:
            for key in ("log_z", "log_decay", "channels"):
                g.close(prefix+f"unchanged_{j}_{key}", state[f"layer_{j}_{key}"], baseline[f"layer_{j}_{key}"], na, nr)
        if protected:
            A.max_errors["protected_channels_change"] = max(A.max_errors["protected_channels_change"], maxabs(delta["channels"]))
        if case["expected_risk_invariant"] and case["expected_nonzero_edit"] and not protected and scale > 0:
            g.nonzero(prefix+f"actual_call_signal_reaches_layer_{j}", delta["log_call"], nz)
            g.nonzero(prefix+f"predicted_call_signal_reaches_layer_{j}", expected[j], nz)
        if not case["expected_risk_invariant"] and not protected and scale > 0 and j == 1:
            g.nonzero(prefix+"deliberate_downstream_q_drift", delta["log_z"], nz)
            g.nonzero(prefix+"deliberate_downstream_risk_drift", delta["risk_logit"], nz)
            g.nonzero(prefix+"guarded_call_formula_no_longer_applies", delta["log_call"]-expected[j], nz)
    Hc = np.asarray(cfg["heads"][case["head"]]["H_call"], dtype=float)
    change = state["old_head_logits"]-baseline["old_head_logits"]
    predicted = Hc@expected[-1]
    out.update(old_head_change=change, predicted_old_head_change=predicted, old_head_prediction_error=change-predicted)
    if case["expected_risk_invariant"]:
        g.close(prefix+"finite_old_head_formula", change, predicted, na, nr)
    if case["old_head_mode"] == "preserve" or protected or scale == 0:
        g.close(prefix+"old_head_preserved", state["old_head_logits"], baseline["old_head_logits"], na, nr)
    elif case["old_head_mode"] == "must_change":
        g.nonzero(prefix+"omitting_head_guard_changes_old_logits", change, nz)
    if protected:
        A.max_errors["protected_head_change"] = max(A.max_errors["protected_head_change"], maxabs(change))
    return out

def verify_case(A, cfg, case):
    cid, a, g = case["id"], A.a, A.g
    gate_start = len(g.rows)
    p = parameters(cfg, case)
    X = np.asarray(cfg["train_inputs"], dtype=float)
    Q = np.asarray(cfg["protection_basis"], dtype=float)
    M = np.asarray(cfg["target_generator"], dtype=float)
    coefficients = np.asarray(cfg["protection_coefficients"], dtype=float)
    T = M@X
    inputs = dict(train=X, probe=np.asarray(cfg["probe_inputs"], dtype=float), protected=Q@coefficients)
    PL, PR = np.diag(case["expected_left_mask"]), np.diag([1, 1, 1, 0])
    Rref = (8./9.)*PL@M@PR
    raw = A.arrays(cid+"/inputs_and_parameters.npz")
    expected = dict(p, train_inputs=X, probe_inputs=inputs["probe"], protected_inputs=inputs["protected"],
        protection_basis=Q, protection_coefficients=coefficients, target=T, target_generator=M,
        path_scales=cfg["path_scales"], expected_left_mask=case["expected_left_mask"],
        expected_right_mask=cfg["expected_right_mask"], expected_propagation=cfg["expected_propagation"],
        guard_violation=cfg["guard_violation"])
    A.compare_map(cid+"/declared_inputs", raw, expected, 0., 0.)
    a.check(cid+"/case_declaration", read(A.results/cid/"declared_case.json") == case)
    before_ids = read(A.results/cid/"parameter_identity_before.json")
    after_ids = read(A.results/cid/"parameter_identity_after.json")
    a.check(cid+"/initial_parameter_hashes", before_ids == ids(p) == after_ids)
    guard = A.arrays(cid+"/guard.npz")
    rawfit = A.arrays(cid+"/solve.npz")
    fit = {k: v.item() if v.ndim == 0 else v for k, v in rawfit.items()}
    fitted = fit["R"]
    violation = np.asarray(cfg["guard_violation"], dtype=float)
    R = fitted+(violation if case["applied_edit"] == "ridge_plus_fixed_guard_violation" else 0.)
    diagnosis = fit_gates(A, cfg, case, guard, fit, X, T, M, Q, R, Rref)
    applied = A.arrays(cid+"/applied_edit_and_fit_checks.npz")
    A.compare_map(cid+"/applied_diagnosis", applied, dict(fitted_R=fitted, fixed_violation=violation, **diagnosis))
    G = [np.asarray(x, dtype=float) for x in cfg["expected_propagation"]]
    blocks = [p[f"layer_{j}_B"][:, :4]@G[j-1] for j in (1, 2)]
    labels = ["risk_layer_1", "risk_layer_2"]
    if case["protect_old_head"]:
        blocks.append(p["head_H_call"]@G[-1]); labels.append("old_log_linear_head")
    expected_guard = dict(guard=np.vstack(blocks), guard_labels=labels, protect_old_head=case["protect_old_head"])
    expected_guard.update({f"block_{j}": x for j, x in enumerate(blocks)})
    expected_guard.update({f"G_{j}": x for j, x in enumerate(G)})
    A.compare_map(cid+"/complete_guard", guard, expected_guard)
    Ag, S = expected_guard["guard"], PR@X
    TL, Sd = PL@T, .5*S.T
    gram = Ag.T@Ag
    a.close(cid+"/orthogonal_guard_columns", gram, np.diag(np.diag(gram)), 1e-14)
    spectrum = np.sqrt(np.sort(np.diag(gram))[::-1])
    rank = int(np.count_nonzero(np.diag(gram)))
    null = fit["left_null_basis"]
    a.close(cid+"/saved_null_basis_orthonormal", null.T@null, np.eye(4-rank), 1e-11)
    a.close(cid+"/saved_null_basis_kernel", Ag@null, np.zeros((Ag.shape[0], 4-rank)), 1e-11)
    a.close(cid+"/saved_null_basis_projector", null@null.T, PL, 1e-11)
    expected_fit = dict(R=Rref, left_projector=PL, left_null_basis=null, right_projector=PR,
        projected_inputs=S, projected_target=TL, input_pseudoinverse=Sd,
        target_residual=fitted@X-T, left_unreachable_target=T-TL,
        retained_input_row_residual=TL-TL@Sd@S, guard_residual=Ag@fitted,
        right_protection_residual=fitted@Q, two_sided_projection_residual=fitted-PL@fitted@PR,
        projected_normal_residual=PL@((fitted@X-T)@X.T+.25*fitted)@PR,
        objective=float(np.sum((fitted@X-T)**2)+.25*np.sum(fitted*fitted)),
        objective_with_left_constant=float(np.sum((fitted@S-TL)**2)+np.sum((T-TL)**2)+.25*np.sum(fitted*fitted)),
        ridge=.25, method="two_sided_ridge_primal", rcond=1e-12,
        guard_singular_values=spectrum, guard_cutoff=1e-12*spectrum[0],
        guard_retained_rank=rank, left_nullity=4-rank,
        guard_discarded_nonzero_singular_values=np.empty(0),
        input_singular_values=np.asarray([np.sqrt(2.)]*3+[0.]),
        input_cutoff=1e-12*np.sqrt(2.), input_rank_at_cutoff=3,
        input_below_diagnostic_cutoff_singular_values=np.empty(0), input_truncation_used=False,
        input_row_residual_scope="Residual relative to the declared TSVD input projector; not an original-matrix infeasibility proof.",
        guard_projection_scope="Nullspace of the SVD-retained guard model; original A@R is checked separately.",
        retained_guard_forces_zero=(rank == 4))
    A.compare_map(cid+"/complete_solve", rawfit, expected_fit)
    a.close(cid+"/S_Sdag_S", S@fit["input_pseudoinverse"]@S, S, 1e-11)
    a.close(cid+"/Sdag_S_Sdag", fit["input_pseudoinverse"]@S@fit["input_pseudoinverse"], Sd, 1e-11)
    obj_exact = {CASES[0]: 389/288, CASES[1]: 221/288, CASES[2]: 93/32, CASES[3]: 389/288}[cid]
    norm2_exact = {CASES[0]: 56/81, CASES[1]: 77/81, CASES[2]: 0., CASES[3]: 56/81}[cid]
    a.close(cid+"/exact_rational_objective", fit["objective"], obj_exact, 1e-12)
    a.close(cid+"/exact_rational_norm_squared", np.sum(fitted*fitted), norm2_exact, 1e-12)
    a.close(cid+"/target_norm_squared", np.sum(T*T), 93/32, 1e-14)
    npzwrite(A.out/"matrix_references"/(cid+".npz"),
        dict(guard=Ag, guard_gram=gram, guard_spectrum=spectrum, left_projector=PL, right_projector=PR,
             S=S, Sdag=Sd, fitted_R_reference=Rref, applied_R=R, applied_guard_residual=Ag@R,
             applied_Q_residual=R@Q, objective_exact=obj_exact, fitted_norm_squared_exact=norm2_exact))
    baseline = {}
    for name, value in inputs.items():
        rel = cid+"/baseline/"+name
        baseline[name] = A.arrays(rel+".npz")
        g.check(rel+"_completed", True)
        verify_state(A, rel, p, value, baseline[name])
    path_metrics, endpoints = [], {}
    for path_index, scale in enumerate([0., .25, .5, .75, 1.]):
        prefix = cid+f"/path_{path_index:02d}"
        raw_params = A.arrays(prefix+"/parameters.npz")
        edited = {k: raw_params[k] for k in p}
        a.close(prefix+"/saved_scale", raw_params["scale"], scale, 0.)
        a.check(prefix+"/parameter_keys", set(raw_params) == set(p) | {"scale"})
        for key, value in p.items():
            expected = value-scale*R if key == "layer_0_D" else value
            g.close(prefix+"/parameter_"+key, edited[key], expected, 1e-11, 1e-11)
            a.equal(prefix+"/exact_parameter_change/"+key, edited[key], expected)
        path_ids = read(A.results/(prefix+"/parameter_identity.json"))
        a.check(prefix+"/parameter_hashes", path_ids["before"] == ids(edited) == path_ids["after"])
        for name, value in inputs.items():
            rel = prefix+"/"+name
            state = A.arrays(rel+".npz")
            pred = A.arrays(rel+"_predictions.npz")
            g.check(rel+"_completed", True)
            verify_state(A, rel, edited, value, state)
            delta = path_gates(A, cfg, case, rel, value, baseline[name], state, R, scale, pred)
            A.compare_map(rel+"/all_saved_deltas", A.arrays(rel+"_deltas.npz"), delta, 1e-13, 1e-13)
            A.compare_map(rel+"/all_predictions", pred,
                {f"layer_{j}": Gj@(scale*(R@value)) for j, Gj in enumerate(G)}, 1e-13, 1e-13)
            metric = dict(input_set=name, path_scale=scale,
                max_call_change_by_layer=[maxabs(delta[f"delta_layer_{j}_log_call"]) for j in range(3)],
                max_risk_change_by_layer=[maxabs(delta[f"delta_layer_{j}_risk_logit"]) for j in range(3)],
                max_q_change_by_layer=[maxabs(delta[f"delta_layer_{j}_log_z"]) for j in range(3)],
                max_call_prediction_error_by_layer=[maxabs(delta[f"call_prediction_error_layer_{j}"]) for j in range(3)],
                max_old_head_change=maxabs(delta["old_head_change"]))
            path_metrics.append(metric)
            if scale == 1.: endpoints[name] = metric
            if cid == CASES[1] and name == "train":
                a.close(rel+"/explicit_omitted_head_counterexample", delta["old_head_change"][0, 0], -2*scale/9, 1e-12)
            if cid == CASES[3] and name == "train":
                a.close(rel+"/explicit_guard_violation_q_counterexample", delta["delta_layer_1_log_z"][0, 0], scale/8, 1e-12)
        g.check(prefix+"/forward_did_not_mutate_parameters", path_ids["before"] == path_ids["after"])
    g.check(cid+"/original_network_and_head_unchanged", before_ids == after_ids)
    cs = read(A.results/cid/"summary.json")
    global_summary = read(A.results/"summary.json")
    a.check(cid+"/saved_path_metrics", cs["path_metrics"] == path_metrics)
    a.check(cid+"/summary_case", cs["case"] == case)
    case_gates = g.rows[gate_start:]
    a.check(cid+"/case_gate_names", [x["check"] for x in cs["checks"]] == [x["check"] for x in case_gates])
    a.check(cid+"/case_gates_match_global", cs["checks"] == [x for x in global_summary["checks"] if x["check"].startswith(cid+"/")])
    top_case = next(x for x in global_summary["case_summaries"] if x["case"]["id"] == cid)
    a.check(cid+"/top_case_consistency", top_case == {k: cs[k] for k in top_case})
    a.check(cid+"/case_gate_count", cs["checks_total"] == len(case_gates))
    a.check(cid+"/case_no_failure", cs["checks_failed"] == 0 and cs["failed_checks"] == [] and cs["passed"] is True)
    a.check(cid+"/case_counts", cs["counts"] == {k: v//4 for k, v in COUNTS.items()})
    expected_summary = dict(guard_rank=rank, left_nullity=4-rank,
        fitted_R_norm_fro=fro(fitted), applied_R_norm_fro=fro(R), fitted_target_objective=fit["objective"],
        left_target_constant=diagnosis["left_target_constant"],
        applied_guard_residual_max=maxabs(Ag@R), applied_Q_residual_max=maxabs(R@Q))
    for key, value in expected_summary.items():
        a.close(cid+"/summary/"+key, cs[key], value, 1e-13, 1e-13)
    result = dict(case=cid, guard_rank=rank, nullity=4-rank,
        fitted_norm_fro=fro(fitted), applied_norm_fro=fro(R), fitted_objective=float(fit["objective"]),
        left_target_constant=float(diagnosis["left_target_constant"]),
        target_residual_max=maxabs(fitted@X-T), applied_guard_residual_max=maxabs(Ag@R),
        applied_Q_residual_max=maxabs(R@Q), endpoint=endpoints,
        interpretation=case.get("interpretation", "Finite algebraic edit; not a task-learning result."))
    A.cases.append(result)
    write(A.out/"cases"/(cid+".json"), result)

def verify_files(A, cfg, summary):
    a = A.a
    freeze = read(A.sources/"SOURCE_FREEZE.json")
    a.check("source/manifest_hash", identity(A.sources/"SOURCE_FREEZE.json")["sha256"] == MANIFEST)
    sources = [identity(A.sources/x["file"]) for x in freeze["files"]]
    a.check("source/frozen_bytes", sources == freeze["files"])
    for which in ("before", "after"):
        a.check("source/producer_"+which, read(A.results/f"source_identity_{which}.json") == sources
                and summary["source_identity_"+which] == sources)
    a.check("source/commit", summary["source_commit"] == COMMIT and summary["manifest_sha256"] == MANIFEST)
    a.check("protocol/panel", [x["id"] for x in cfg["cases"]] == CASES
            and cfg["path_scales"] == [0, .25, .5, .75, 1] and cfg["ridge"] == .25 and cfg["pinv_rcond"] == 1e-12)
    a.check("protocol/tolerances", cfg["tolerances"] == dict(algebra_atol=1e-11, algebra_rtol=1e-11,
        network_atol=1e-10, network_rtol=1e-10, normal_atol=1e-10, nontrivial_change_minimum=.001, zero_edit_atol=1e-12))
    expected = {"started.json", "source_identity_before.json", "source_identity_after.json",
                "artifact_manifest.json", "summary.json"}
    for cid in CASES:
        expected.update(cid+"/"+x for x in ("declared_case.json", "parameter_identity_before.json",
            "parameter_identity_after.json", "inputs_and_parameters.npz", "guard.npz", "solve.npz",
            "applied_edit_and_fit_checks.npz", "summary.json"))
        expected.update(cid+"/baseline/"+x+".npz" for x in ("train", "probe", "protected"))
        for i in range(5):
            prefix = cid+f"/path_{i:02d}/"
            expected.update(prefix+x for x in ("parameters.npz", "parameter_identity.json"))
            expected.update(prefix+inp+suffix for inp in ("train", "probe", "protected")
                            for suffix in (".npz", "_predictions.npz", "_deltas.npz"))
    observed = {str(p.relative_to(A.results)) for p in A.results.rglob("*") if p.is_file()}
    a.check("artifacts/layout", observed == expected, expected=len(expected), observed=len(observed),
            missing=sorted(expected-observed), extra=sorted(observed-expected))
    listed = read(A.results/"artifact_manifest.json")["files"]
    a.check("artifacts/manifest_coverage", {x["file"] for x in listed} == expected-{"artifact_manifest.json", "summary.json"}
            and len(listed) == len({x["file"] for x in listed}))
    for entry in listed:
        name = entry["file"]
        a.check("hash/"+name, identity(A.results/name, name) == {k: v for k, v in entry.items() if k != "array_keys"})
        if name.endswith(".npz"):
            a.check("keys/"+name, sorted(A.arrays(name)) == entry["array_keys"])
    a.check("artifacts/summary_manifest_identity", summary["artifact_manifest"] == identity(A.results/"artifact_manifest.json"))
    a.check("artifacts/no_failure_file", not any("failure" in name for name in observed))

def verify_costs(A, summary):
    a = A.a
    receipt = read(A.controller/"receipt.json")
    started = read(A.results/"started.json")
    lines = (A.controller/"stdout.txt").read_text().splitlines()
    stdout = json.loads(lines[0])
    a.check("execution/single_stdout_record", len(lines) == 1)
    a.check("execution/one_successful_invocation", receipt["exit_code"] == 0 and receipt["retries"] == 0
            and receipt["failure"] is None and receipt["source_manifest_unchanged"] is True)
    a.check("execution/no_stderr", (A.controller/"stderr.txt").read_bytes() == b"")
    a.check("execution/source", receipt["source_commit"] == COMMIT and receipt["manifest_sha256"] == MANIFEST
            and started["source_commit"] == COMMIT and started["manifest_sha256"] == MANIFEST)
    a.check("execution/threads", receipt["environment_threads"] == started["thread_environment"]
            == dict(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1"))
    a.check("execution/no_training", summary["training_runs"] == started["training_runs"] == 0
            and summary["heldout_loaded"] is started["heldout_loaded"] is False
            and summary["previous_qualification_replays"] == 0 and started["previous_qualification_replay"] is False)
    for f in receipt["files"]:
        a.check("execution/hash/"+f["file"], identity(A.controller/f["file"]) == f)
    before, after = summary["phase_seconds_before_summary"], stdout["phase_seconds_after_summary"]
    a.check("cost/phases_nonnegative", set(before) == set(after)
            and all(np.isfinite(v) and v >= 0 for v in list(before.values())+list(after.values())))
    a.close("cost/before_accounting", sum(before.values())+summary["unclassified_before_summary_seconds"],
            summary["wall_before_summary_seconds"], 1e-12)
    a.check("cost/after_summary_only_io", all(after[k] == v for k, v in before.items() if k != "artifact_io")
            and after["artifact_io"] >= before["artifact_io"])
    a.check("cost/wall_envelope", 0 <= sum(before.values()) <= summary["wall_before_summary_seconds"]
            <= stdout["wall_after_summary_seconds"] <= receipt["controller_wall_seconds"])
    a.check("cost/memory_reported", receipt["child_peak_rss_bytes"] > 0)
    a.check("cost/counts_agree", summary["counts"] == stdout["counts"] == COUNTS)
    a.check("execution/gates_agree", summary["checks_total"] == stdout["checks_total"] == 1706
            and summary["checks_failed"] == stdout["checks_failed"] == 0
            and summary["passed"] is stdout["passed"] is True and summary["exceptions"] == [])
    return dict(original_phase_seconds_before_summary=before, original_phase_seconds_after_summary=after,
        original_unclassified_before_summary_seconds=summary["unclassified_before_summary_seconds"],
        original_wall_before_summary_seconds=summary["wall_before_summary_seconds"],
        original_wall_after_summary_seconds=stdout["wall_after_summary_seconds"],
        original_controller_wall_seconds=receipt["controller_wall_seconds"],
        original_child_peak_rss_bytes=receipt["child_peak_rss_bytes"],
        cost_scope="Nested times; do not add audit, child, phase and controller wall durations.")

def compare_gates(A, original):
    recs, a = A.g.rows, A.a
    original_names, names = [x["check"] for x in original], [x["check"] for x in recs]
    a.check("gates/all_1706_names_and_order", original_names == names and len(names) == 1706)
    a.check("gates/no_duplicate_names", len(set(names)) == len(names))
    lookup = {x["check"]: x for x in recs}
    for row in original:
        name = row["check"]
        if name not in lookup:
            a.check("gate_missing/"+name, False)
            continue
        other = lookup[name]
        a.check("gate_pass/"+name, row["passed"] == other["passed"] and other["passed"])
        a.check("gate_fields/"+name, set(row) == set(other))
        for key in (set(row) & set(other))-{"check", "passed"}:
            x, y = row[key], other[key]
            if isinstance(x, (int, float)) and not isinstance(x, bool) and isinstance(y, (int, float)):
                a.close("gate_metric/"+name+"/"+key, x, y, 5e-12, 1e-10)
            else:
                a.check("gate_detail/"+name+"/"+key, x == y)

def frozen_auditor(expected):
    home = Path(__file__).resolve().parent
    manifest = home/"AUDITOR_SOURCE_FREEZE.json"
    if identity(manifest)["sha256"] != expected:
        raise ValueError("Audit source manifest identity differs")
    files = read(manifest)["files"]
    actual = [identity(home/f["file"]) for f in files]
    if actual != files:
        raise ValueError("Audit sources changed")
    return actual

def run(root, out, expected_audit_manifest):
    start = time.perf_counter()
    own_before = frozen_auditor(expected_audit_manifest)
    out.mkdir(parents=True, exist_ok=False)
    A = Audit(root, out)
    before = A.inventory()
    write(out/"original_inventory_before.json", before)
    write(out/"started.json", dict(source_commit=COMMIT, source_manifest=MANIFEST,
        audit_source_manifest=expected_audit_manifest, python=platform.python_version(),
        numpy=np.__version__, mpmath=mp.__version__, producer_imports=0,
        new_edit_solves=0, new_svd_calls=0, new_root_calls=0, new_training_runs=0,
        mp_working_decimal_digits=80, thread_environment={k: os.environ.get(k) for k in
            ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")}))
    failures, costs = [], {}
    try:
        members = read(root/"ORIGINAL_MEMBER_IDENTITIES.json")
        actual_members = [identity(root/x["file"], x["file"]) for x in members["files"]]
        A.a.check("recovery/all_282_original_members", actual_members == members["files"] and len(actual_members) == 282)
        A.a.check("recovery/exact_283_file_layout",
            {x["file"] for x in before} == {x["file"] for x in actual_members} | {"ORIGINAL_MEMBER_IDENTITIES.json"}
            and len(before) == 283)
        A.a.check("recovery/manifest_source", members["source_commit"] == COMMIT and members["manifest_sha256"] == MANIFEST)
        archive = root.parent/"archives/multilayer_edit_original_results_v1.tar.gz"
        archive_data = archive.read_bytes()
        A.a.check("recovery/archive_identity", len(archive_data) == 443217
            and hashlib.sha256(archive_data).hexdigest() == "06d4acf914494d46400c58931bb4b68ca1da405f6546f7116559f1fe516fbb9c"
            and hashlib.sha1(b"blob "+str(len(archive_data)).encode()+b"\0"+archive_data).hexdigest()
                == "b088d66078d643bc26bc08e9eaffda66abb82248")
        cfg, summary = read(A.sources/"protocol.json"), read(A.results/"summary.json")
        verify_files(A, cfg, summary)
        for case in cfg["cases"]:
            verify_case(A, cfg, case)
        A.g.check("all_frozen_sources_unchanged",
                  read(A.results/"source_identity_before.json") == read(A.results/"source_identity_after.json"))
        for name, expected in COUNTS.items():
            A.g.check("expected_count_"+name, summary["counts"][name] == expected,
                      observed=summary["counts"][name], expected=expected)
        compare_gates(A, summary["checks"])
        A.a.check("references/72_full_networks", A.reference_states == 72)
        A.a.check("references/216_local_layers", A.local_layers == 216)
        A.a.check("references/10944_cell_evaluations", A.cell_evaluations == 10944)
        A.a.check("arrays/all_228_npz_loaded", len(A.cache) == 228)
        costs = verify_costs(A, summary)
    except Exception as error:
        failure = dict(exception_type=type(error).__name__, reason=str(error), traceback=traceback.format_exc())
        failures.append(failure)
        write(out/"failure.json", failure)
        A.a.check("audit_completed_without_exception", False, **failure)
    after = A.inventory()
    A.a.check("originals/unchanged", before == after, files_before=len(before), files_after=len(after))
    A.a.check("auditor/frozen_source_unchanged", own_before == frozen_auditor(expected_audit_manifest))
    write(out/"original_inventory_after.json", after)
    write(out/"all_checks.json", A.a.rows)
    write(out/"reconstructed_producer_gates.json", A.g.rows)
    write(out/"case_results.json", A.cases)
    failed = [x for x in A.a.rows if not x["passed"]]
    report = dict(schema="hcsn.multilayer.independent-raw-audit.v1",
        passed=not failed and not failures, checks_total=len(A.a.rows), checks_failed=len(failed),
        failed_checks=failed, exceptions=failures, source_commit=COMMIT, source_manifest=MANIFEST,
        audit_source_manifest=expected_audit_manifest, original_files=len(before), original_result_npz=len(A.cache),
        producer_gate_count=len(A.g.rows), reconstructed_gate_failures=sum(not x["passed"] for x in A.g.rows),
        maximum_errors=A.max_errors, cases=A.cases, costs=costs,
        independent_reference_counts=dict(full_mp_network_states=A.reference_states,
            local_mp_layers=A.local_layers, elementary_cell_evaluations=A.cell_evaluations),
        producer_imports=0, producer_driver_replays=0, new_svd_calls=0, new_pseudoinverse_calls=0,
        new_edit_solves=0, new_root_calls=0, new_training_runs=0,
        limitations=["Four fixed cases, positive primal ridge, fixed network and preset inputs/scales.",
            "80 working decimal digits are not certified intervals.",
            "Finite residuals support this panel; all-input real-matrix preservation is a separate theorem.",
            "Forced zero edit is a negative control, not nontrivial learning success.",
            "Out-of-guard downstream risk drift and propagation mismatch are retained.",
            "No exact target fit; left and protected-input conflicts stay in the objective.",
            "No classification, generalization, BP replacement, full spike statistics or training-time advantage."],
        audit_wall_before_summary_seconds=time.perf_counter()-start)
    write(out/"summary.json", report)
    print(json.dumps(dict(passed=report["passed"], checks_total=len(A.a.rows), checks_failed=len(failed),
        producer_gate_count=len(A.g.rows), original_files=len(before),
        audit_wall_after_summary_seconds=time.perf_counter()-start), allow_nan=False))
    return 0 if report["passed"] else 1

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--original-root", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--audit-manifest-sha256", required=True)
    args = p.parse_args()
    raise SystemExit(run(args.original_root.resolve(), args.output.resolve(), args.audit_manifest_sha256))
