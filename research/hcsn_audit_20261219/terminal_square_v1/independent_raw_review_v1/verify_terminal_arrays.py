"""Independent read-only terminal-square evidence audit.
No producer imports/calls, no SVD, inverse, pseudoinverse, root or edit solve.
MP80 elementary references use exactly saved binary64 parameters and inputs.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import tarfile
import time
import traceback
sys.dont_write_bytecode = True
import numpy as np
import mpmath as mp

COMMIT = "6b7eda23284efc06b3a3d1d632017820cfeea376"
MANIFEST = "70d9176dac6302ada42164f32bb0f201877560a56f02e93b4cead60c864907d2"
CASE_IDS = [
    "onehot_terminal_ridge", "reachable_terminal_zero_ridge",
    "unreachable_output_zero_ridge", "protected_input_conflict",
    "same_protected_head", "full_guard_forces_zero", "all_inputs_protected",
]
SOURCE_HASHES = {
    "terminal_square.py": "4a5ec4ca35ff132db951c6f79143b4a42ea41ce56ea841a3409ba959cde51841",
    "qualify_terminal_square.py": "57da3510df763d6bf96e8d8d527afa768e8d25c0a1e17157a9c6df86041c1aa9",
    "run_once.py": "4137a0762d3113fd1ee71787c2dc1d7ef8f2bce18c10317bea06b1f1e7e0c963",
    "protocol.json": "e3f503e751453884b03d77331961383438851278fded504776116f2154875b4b",
    "log_chart.py": "fe063d7de888080de211a63a7e31e001482233b89c6ff52294ce0975450d081a",
    "multilayer_edit.py": "ecf03629d59eb62efe256c3e5ec9f84434a3e3e2e53d17b6aabafae49ed97d97",
    "original_multilayer_protocol.json": "3961c19924c7ba646c8c452703754e4b62a8d004834a8159ac05bbe30f965d80",
}
COUNTS = dict(guard_calls=7, baseline_forward_calls=21, path_forward_calls=63,
              solver_successes=7, solver_attempts=12, expected_solver_rejections=5)
SETS = ("train", "probe", "protected")
FIELDS = ("input", "log_z", "log_decay", "log_call", "risk_logit", "channels")
STATE_KEYS = {f"layer_{j}_{k}" for j in range(3) for k in FIELDS} | {
    "terminal_channels", "old_head_logits", "new_logits"}
REJECTS = {
    "negative_ridge": "Invalid ridge or relative SVD cutoff",
    "nonorthogonal_Q": "Q must have orthonormal columns",
    "target_column_mismatch": "Input, target, guard, and terminal map shapes disagree",
    "nonfinite_terminal_map": "M must be a finite matrix of the required shape",
    "invalid_rcond": "Invalid ridge or relative SVD cutoff",
}

def read(path):
    return json.loads(path.read_text(encoding="utf-8"))

def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")

def save_arrays(path, arrays):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as f:
        np.savez_compressed(f, **arrays)

def maximum(value):
    a = np.asarray(value)
    return float(np.max(np.abs(a))) if a.size else 0.0

def fro(value):
    a = np.asarray(value, dtype=float)
    return float(np.sqrt(np.sum(a*a)))

def identity(path, base):
    b = path.read_bytes()
    return dict(file=str(path.relative_to(base)), bytes=len(b),
                sha256=hashlib.sha256(b).hexdigest())

def array_ids(arrays):
    return {name: dict(shape=list(a.shape), dtype=a.dtype.str,
                       sha256=hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest())
            for name, a in sorted(arrays.items())}

class Checks:
    def __init__(self):
        self.rows = []

    def check(self, name, passed, **info):
        self.rows.append(dict(name=name, passed=bool(passed), **info))

    def equal(self, name, actual, expected):
        x, y = np.asarray(actual), np.asarray(expected)
        if x.dtype.kind in "USO" or y.dtype.kind in "USO":
            good = x.shape == y.shape and np.array_equal(x, y)
        else:
            good = x.shape == y.shape and np.array_equal(x, y, equal_nan=True)
        self.check(name, good, actual_shape=list(x.shape), expected_shape=list(y.shape))

    def close(self, name, actual, expected, atol=2e-11, rtol=1e-12):
        x, y = np.asarray(actual), np.asarray(expected)
        valid = x.shape == y.shape and np.isfinite(x).all() and np.isfinite(y).all()
        err = np.abs(x-y) if valid else np.empty(0)
        lim = atol + rtol*np.abs(y)
        fraction = None
        if valid and err.size and not np.any((lim == 0) & (err != 0)):
            fraction = maximum(np.divide(err, lim, out=np.zeros_like(err, dtype=float), where=lim != 0))
        self.check(name, valid and np.all(err <= lim),
                   maximum_absolute_error=maximum(err) if valid else None,
                   maximum_error_fraction=fraction)

    def zero(self, name, actual, atol=2e-11):
        self.close(name, actual, np.zeros_like(actual), atol, 0.0)

class Gates:
    def __init__(self, tolerances):
        self.rows = []
        self.tol = tolerances

    def check(self, name, passed, **metrics):
        self.rows.append(dict(name=name, **{"pass": bool(passed)}, metrics=metrics))

    def equal(self, name, actual, wanted, threshold=None):
        error = maximum(np.asarray(actual)-np.asarray(wanted))
        gate = self.tol["matrix_atol"] if threshold is None else threshold
        self.check(name, error <= gate, maximum_absolute_error=error, tolerance=gate)

class Audit:
    def __init__(self, original, out):
        self.root, self.out = original, out
        self.results = original/"results_original_v1"
        self.controller = original/"execution_original_v1"
        self.protocol = read(original/"protocol.json")
        self.fixture = read(original/"original_multilayer_protocol.json")
        self.a, self.g = Checks(), Gates(self.protocol["tolerances"])
        self.cache, self.cases, self.exceptions = {}, [], []
        self.full_references = self.local_layers = self.cell_evaluations = 0
        self.max_errors = dict(mp_full=0.0, mp_local=0.0, finite_terminal=0.0,
                               call_propagation=0.0, preserved_q=0.0,
                               preserved_risk=0.0, preserved_old_head=0.0,
                               protected_channels=0.0, target_readdition=0.0)

    def inventory(self):
        paths = set()
        source_names = set(SOURCE_HASHES) | {"SOURCE_FREEZE.json"}
        freeze_path = self.root/"SOURCE_FREEZE.json"
        if freeze_path.exists():
            source_names.update(row["file"] for row in read(freeze_path)["files"])
        for name in source_names:
            path = self.root/name
            if path.exists():
                paths.add(path)
        for sub in (self.results, self.controller):
            paths.update(p for p in sub.rglob("*") if p.is_file())
        return [identity(p, self.root) for p in sorted(paths)]

    def arrays(self, relative):
        if relative not in self.cache:
            with np.load(self.results/relative, allow_pickle=False) as z:
                values = {k: z[k].copy() for k in z.files}
            self.a.check("arrays/"+relative+"/no_pickle_or_object",
                         all(a.dtype.kind != "O" for a in values.values()), keys=sorted(values))
            finite_values = {k: a for k, a in values.items() if a.dtype.kind in "biufc"}
            if relative == "reject_inputs_nonfinite_terminal_map.npz":
                finite_values = {k: a for k, a in finite_values.items() if k != "M"}
            self.a.check("arrays/"+relative+"/finite_expected_fields",
                         all(np.isfinite(a).all() for a in finite_values.values()))
            self.cache[relative] = values
        return self.cache[relative]

    def compare_json(self, prefix, actual, expected, atol=2e-13, rtol=2e-12):
        if isinstance(expected, dict):
            self.a.check(prefix+"/keys", isinstance(actual, dict) and set(actual) == set(expected))
            if isinstance(actual, dict):
                for k in sorted(expected.keys() & actual.keys()):
                    self.compare_json(prefix+"/"+k, actual[k], expected[k], atol, rtol)
        elif isinstance(expected, list):
            valid = isinstance(actual, list) and len(actual) == len(expected)
            self.a.check(prefix+"/length", valid)
            if isinstance(actual, list):
                for i, (x, y) in enumerate(zip(actual, expected)):
                    self.compare_json(prefix+"/"+str(i), x, y, atol, rtol)
        elif isinstance(expected, (bool, str)) or expected is None:
            self.a.check(prefix, type(actual) is type(expected) and actual == expected)
        elif isinstance(expected, (int, float)):
            self.a.close(prefix, actual, expected, atol, rtol)
        else:
            self.a.check(prefix, actual == expected)

def mat(a):
    a = np.asarray(a, dtype=float)
    return mp.matrix([[mp.mpf(float(v)) for v in row] for row in a])

def affine(A, x, b):
    y = mat(A)*x
    for i in range(y.rows):
        for n in range(y.cols):
            y[i, n] += mp.mpf(float(b[i]))
    return y

def layer_reference(layer, x):
    q = affine(layer["B"], x, layer["b"])
    v = affine(layer["D"], x, layer["d"])
    call, risk = mp.zeros(q.rows, q.cols), mp.zeros(q.rows, q.cols)
    for i in range(q.rows):
        for n in range(q.cols):
            z = mp.exp(q[i, n])
            F = z+mp.expm1(-z)
            logp = mp.log1p(z)-z
            call[i, n] = mp.log(F)-v[i, n]
            risk[i, n] = logp-mp.log(-mp.expm1(logp))
    channels = mp.matrix([[call[i, n] if i < call.rows else risk[i-call.rows, n]
                          for n in range(call.cols)] for i in range(2*call.rows)])
    return dict(input=x, log_z=q, log_decay=v, log_call=call,
                risk_logit=risk, channels=channels)

def head_reference(head, layer):
    z = mat(head["H_call"])*layer["log_call"]+mat(head["H_risk"])*layer["risk_logit"]
    for i in range(z.rows):
        for n in range(z.cols):
            z[i, n] += mp.mpf(float(head["bias"][i]))
    return z

def head_saved(head, state):
    return (np.asarray(head["H_call"])@state["layer_2_log_call"]
            + np.asarray(head["H_risk"])@state["layer_2_risk_logit"]
            + np.asarray(head["bias"])[:, None])

def convert(x):
    f = np.asarray([[float(x[i, j]) for j in range(x.cols)] for i in range(x.rows)])
    s = np.asarray([[mp.nstr(x[i, j], 80, strip_zeros=False) for j in range(x.cols)]
                    for i in range(x.rows)])
    return f, s

def verify_state(A, name, layers, old_head, new_head, Xin, saved):
    references = {}
    A.a.check(name+"/state_keys", set(saved) == STATE_KEYS)
    with mp.workdps(80):
        current = mat(Xin)
        for j in range(3):
            full = layer_reference(layers[j], current)
            local = layer_reference(layers[j], mat(saved[f"layer_{j}_input"]))
            for field, value in full.items():
                k = f"layer_{j}_{field}"
                ref, digits = convert(value)
                references["full_"+k] = ref
                references["mp80_"+k] = digits
                references["error_"+k] = saved[k]-ref
                A.a.close(name+"/mp_full/"+k, saved[k], ref, 5e-12, 5e-12)
                A.max_errors["mp_full"] = max(A.max_errors["mp_full"], maximum(saved[k]-ref))
            for field in ("log_z", "log_decay", "log_call", "risk_logit"):
                k = f"layer_{j}_{field}"
                ref, digits = convert(local[field])
                references["local_"+k], references["mp80_local_"+k] = ref, digits
                references["local_error_"+k] = saved[k]-ref
                A.a.close(name+"/mp_local/"+k, saved[k], ref, 5e-12, 5e-12)
                A.max_errors["mp_local"] = max(A.max_errors["mp_local"], maximum(saved[k]-ref))
            A.a.equal(name+f"/input_chain_{j}", saved[f"layer_{j}_input"],
                      Xin if j == 0 else saved[f"layer_{j-1}_channels"])
            A.a.equal(name+f"/stack_{j}", saved[f"layer_{j}_channels"],
                      np.vstack((saved[f"layer_{j}_log_call"], saved[f"layer_{j}_risk_logit"])))
            current = full["channels"]
            A.local_layers += 1
            A.cell_evaluations += 2*full["log_z"].rows*full["log_z"].cols
        values = dict(terminal_channels=current, old_head_logits=head_reference(old_head, full),
                      new_logits=head_reference(new_head, full))
        for k, value in values.items():
            ref, digits = convert(value)
            references["full_"+k], references["mp80_"+k] = ref, digits
            references["error_"+k] = saved[k]-ref
            A.a.close(name+"/mp_full/"+k, saved[k], ref, 5e-12, 5e-12)
            A.max_errors["mp_full"] = max(A.max_errors["mp_full"], maximum(saved[k]-ref))
    A.a.equal(name+"/terminal_alias", saved["terminal_channels"], saved["layer_2_channels"])
    for k, head in (("old_head_logits", old_head), ("new_logits", new_head)):
        A.a.close(name+"/saved_head/"+k, saved[k], head_saved(head, saved), 5e-13, 5e-13)
    save_arrays(A.out/"mp_references"/(name+".npz"), references)
    A.full_references += 1

def geometry(fixture, case, new_head):
    layers = fixture["network_layers"]
    G = [np.eye(4)]
    for j in (1, 2):
        G.append(-np.asarray(layers[j]["D"], dtype=float)[:, :4]@G[-1])
    blocks = [np.asarray(layers[j]["B"], dtype=float)[:, :4]@G[j-1] for j in (1, 2)]
    old_head = fixture["heads"][case["old_head"]]
    blocks.append(np.asarray(old_head["H_call"], dtype=float)@G[-1])
    guard = np.vstack(blocks)
    M = np.asarray(new_head["H_call"], dtype=float)@G[-1]
    return guard, M, G

def independent_R(case, X, Y, M):
    answer = np.zeros((4, 4))
    strings = np.full((4, 4), "0.0", dtype="<U100")
    with mp.workdps(80):
        if case["reference"] == "one_dimensional_normal":
            a = mat(M[:, 3:4])
            numerator = a.T*mat(Y)*mat(X).T
            denominator = mp.mpf(47)/8
            for j in range(3):
                q = numerator[0, j]/denominator
                answer[3, j] = float(q)
                strings[3, j] = mp.nstr(q, 80, strip_zeros=False)
        elif case["reference"] == "explicit_R":
            answer[3] = np.asarray([.75, .5, -.25, 0.0])
            strings = np.asarray([[mp.nstr(mp.mpf(float(v)), 80, strip_zeros=False)
                                   for v in row] for row in answer])
    return answer, strings

def verify_solver(A, case, d, meta, guard, M, Q, X):
    name = case["id"]
    a = A.a
    R, Z, U, V = (d[k] for k in ("R", "Z", "U", "V"))
    ar, sr = M@U, V.T@X
    gamma, rcond = case["ridge"], A.protocol["rcond"]
    left_mask = np.zeros(4) if case["old_head"] == "full_guard" else np.array([0.,0.,0.,1.])
    right_mask = np.zeros(4) if case["Q"] == "full" else np.array([1.,1.,1.,0.])
    PL, PR = np.diag(left_mask), np.diag(right_mask)
    for k, x, y in (
        ("left_projector", U@U.T, PL), ("right_projector", V@V.T, PR),
        ("A", d["A"], ar), ("S", d["S"], sr),
        ("ambient_reconstruction", R, U@Z@V.T),
        ("A_gram", ar.T@ar, d["A"].T@d["A"]),
        ("right_gram", sr@sr.T, 2*np.eye(V.shape[1])),
        ("left_orthogonal", U.T@U, np.eye(U.shape[1])),
        ("right_orthogonal", V.T@V, np.eye(V.shape[1])),
        ("guard_kernel", guard@U, np.zeros_like(guard@U)),
        ("Q_kernel", Q.T@V, np.zeros_like(Q.T@V))):
        a.close(name+"/solver/"+k, x, y)
    sg_ref = np.asarray([1.5,.5,5/16,5/32] if case["old_head"]=="full_guard"
                        else [.5,5/16,5/32,0.])
    a.close(name+"/solver/guard_spectrum", d["guard_singular_values"], sg_ref, 2e-13, 2e-13)
    a.close(name+"/solver/Q_spectrum", d["Q_singular_values"], np.ones(Q.shape[1]), 2e-13, 2e-13)
    sa, ss = d["A_singular_values"], d["S_singular_values"]
    if U.shape[1] == 0:
        sa_ref = np.empty(0)
    else:
        sa_ref = np.asarray([0. if case["new_head"]=="same_old" else 3*np.sqrt(5.)/4])
    ss_ref = np.full(V.shape[1], np.sqrt(2.))
    a.close(name+"/solver/A_spectrum", sa, sa_ref, 2e-13, 2e-13)
    a.close(name+"/solver/S_spectrum", ss, ss_ref, 2e-13, 2e-13)
    ua, vta, us, vts = (d[k] for k in (
        "A_left_singular_vectors", "A_right_singular_vectors_T",
        "S_left_singular_vectors", "S_right_singular_vectors_T"))
    for label, z, sing, l, rt in (("A", ar, sa, ua, vta), ("S", sr, ss, us, vts)):
        a.close(name+"/solver/"+label+"_SVD_reconstruction", (l*sing)@rt, z)
        a.close(name+"/solver/"+label+"_left_orthogonal", l.T@l, np.eye(sing.size))
        a.close(name+"/solver/"+label+"_right_orthogonal", rt@rt.T, np.eye(sing.size))
        a.check(name+"/solver/"+label+"_ordered_nonnegative", bool(np.all(sing>=0) and np.all(np.diff(sing)<=0)))
    cutoff_a = rcond*sa[0] if sa.size else 0.
    cutoff_s = rcond*ss[0] if ss.size else 0.
    product = sa[:,None]*ss[None,:]
    gain_ref = np.zeros_like(product)
    if gamma > 0:
        gain_ref = product/(product*product+gamma)
    else:
        keep = (sa>cutoff_a)[:,None] & (ss>cutoff_s)[None,:]
        gain_ref[keep] = 1./product[keep]
    transformed = ua.T@d["Y"]@vts.T
    zref = vta.T@(gain_ref*transformed)@us.T
    for label, x, y in (
        ("gain", d["spectral_gain"], gain_ref),
        ("transformed_target", d["transformed_target"], transformed),
        ("spectral_Z", Z, zref)):
        a.close(name+"/solver/"+label, x, y)
    residual = M@R@X-d["Y"]
    normal = ar.T@(ar@Z@sr-d["Y"])@sr.T+gamma*Z
    original_normal = PL@(M.T@residual@X.T+gamma*R)@PR
    projection = R-U@(U.T@R@V)@V.T
    derived = dict(predicted_change=M@R@X, target_residual=residual,
        reduced_normal_residual=normal, original_guard_residual=guard@R,
        right_protection_residual=R@Q, two_sided_projection_residual=projection)
    for k, value in derived.items():
        a.close(name+"/solver/stored_"+k, d[k], value)
    a.zero(name+"/solver/independent_original_normal", original_normal, 2e-10)
    a.zero(name+"/solver/independent_reduced_normal", normal, 2e-10)
    a.zero(name+"/solver/independent_guard", guard@R)
    a.zero(name+"/solver/independent_Q", R@Q)
    objective = float(np.sum(residual*residual)+gamma*np.sum(R*R))
    expected_meta = dict(
        objective=objective, ridge=gamma, rcond=rcond,
        guard_cutoff=rcond*sg_ref[0], guard_retained_rank=int(4-U.shape[1]),
        left_nullity=int(U.shape[1]), right_nullity=int(V.shape[1]),
        A_cutoff=float(cutoff_a), S_cutoff=float(cutoff_s),
        A_rank_at_cutoff=int(np.sum(sa>cutoff_a)), S_rank_at_cutoff=int(np.sum(ss>cutoff_s)),
        spectral_truncation_used=bool(gamma==0),
        norm_bound=fro(d["Y"])/(2*np.sqrt(gamma)) if gamma>0 else None,
        method="terminal_spectral_ridge" if gamma>0 else "terminal_tsvd_minimum_norm",
        scope="Original guard residual is retained; rank decisions describe the declared floating TSVD model.")
    A.compare_json(name+"/metadata", meta, expected_meta)
    for k in ("guard_cutoff","A_cutoff","S_cutoff","rcond"):
        a.close(name+"/metadata_small/"+k, meta[k], expected_meta[k], 1e-25, 2e-12)
    for k, value in (
        ("guard_discarded_nonzero", d["guard_singular_values"][(d["guard_singular_values"]>0)&(d["guard_singular_values"]<=meta["guard_cutoff"])]),
        ("A_below_diagnostic_cutoff", sa[(sa>0)&(sa<=cutoff_a)]),
        ("S_below_diagnostic_cutoff", ss[(ss>0)&(ss<=cutoff_s)])):
        a.equal(name+"/solver/"+k, d[k], value)
    reference, strings = independent_R(case, X, d["Y"], M)
    a.close(name+"/independent_R", R, reference)
    a.close(name+"/saved_reference_R", d["reference_R"], reference)
    error_R = R-reference
    error_objective = objective-float(np.sum((M@reference@X-d["Y"])**2)+gamma*np.sum(reference**2))
    a.close(name+"/reference_objective", error_objective, 0., 2e-10, 0.)
    save_arrays(A.out/"algebra"/(name+".npz"), dict(
        independent_R=reference, mp80_independent_R=strings, R_error=error_R,
        independently_rebuilt_gain=gain_ref, independently_rebuilt_Z=zref,
        reduced_normal=normal, projected_ambient_normal=original_normal,
        rebuilt_objective=np.asarray(objective), PL=PL, PR=PR,
        target_readdition_error=(d["Ltarget"]-d["L0"])-d["Y"]))
    return objective, reference

def verify_case(A, case):
    name = case["id"]
    start_gate = len(A.g.rows)
    cp = A.results/name
    a, g, tol = A.a, A.g, A.protocol["tolerances"]
    layers = A.fixture["network_layers"]
    old_head = A.fixture["heads"][case["old_head"]]
    new_head = old_head if case["new_head"]=="same_old" else A.protocol["new_head"]
    A.compare_json(name+"/case_definition", read(cp/"case.json"), case, 0., 0.)
    A.compare_json(name+"/network_heads", read(cp/"network_and_heads.json"),
                   dict(layers=layers, old_head=old_head, new_head=new_head), 0., 0.)
    X = np.asarray(A.fixture["train_inputs"], dtype=float)
    Q = np.eye(4) if case["Q"]=="full" else np.asarray(A.fixture["protection_basis"], dtype=float)
    protected = (np.column_stack((np.eye(4),np.ones(4))) if case["Q"]=="full"
                 else Q@np.asarray(A.fixture["protection_coefficients"], dtype=float))
    inputs = dict(train=X, probe=np.asarray(A.fixture["probe_inputs"], dtype=float), protected=protected)
    guard, M, G = geometry(A.fixture, case, new_head)
    for j, expected in enumerate(A.fixture["expected_propagation"]):
        a.equal(name+f"/geometry/G_{j}", G[j], expected)
    baselines = {}
    for group, Xin in inputs.items():
        saved = A.arrays(name+"/baseline_"+group+".npz")
        a.check(name+"/"+group+"/baseline_keys", set(saved)==STATE_KEYS|{"X"})
        a.equal(name+"/"+group+"/baseline_X", saved["X"], Xin)
        state = {k:saved[k] for k in STATE_KEYS}
        verify_state(A, name+"/baseline_"+group, layers, old_head, new_head, Xin, state)
        baselines[group] = state
    prior = A.arrays(name+"/solve_inputs.npz")
    d = A.arrays(name+"/solve_arrays.npz")
    meta = read(cp/"solve_metadata.json")
    input_keys = {"X","Y","L0","Ltarget","guard","M","Q","reference_R"}
    a.check(name+"/precall_keys", set(prior)==input_keys)
    for k in input_keys:
        a.equal(name+"/pre_post_solve_input/"+k, prior[k], d[k])
    for k, value in (("X",X),("guard",guard),("M",M),("Q",Q)):
        a.equal(name+"/solve_input/"+k,d[k],value)
    L0 = baselines["train"]["new_logits"]
    a.equal(name+"/L0_from_saved_baseline", d["L0"], L0)
    explicit = np.zeros((4,4)); explicit[3]=[.75,.5,-.25,0.]
    if case["target"]=="one_hot":
        Ltarget = np.eye(2)[:,A.protocol["one_hot_labels"]]
        target = Ltarget-L0
    elif case["target"]=="reachable_change":
        target=M@explicit@X; Ltarget=L0+target
    elif case["target"]=="orthogonal_output_change":
        target=np.outer([1.,-2.],[.5,-.5,.25,-.25,0.,0.,0.,0.]); Ltarget=L0+target
    elif case["target"]=="protected_input_change":
        target=np.outer(M[:,3],[0.,0.,0.,0.,0.,0.,1.,-1.]); Ltarget=L0+target
    elif case["target"]=="unit_absolute":
        Ltarget=np.ones_like(L0); target=Ltarget-L0
    else:
        raise ValueError("Unknown frozen target")
    a.equal(name+"/original_absolute_target",d["Ltarget"],Ltarget)
    a.equal(name+"/original_solver_target",d["Y"],target)
    target_readdition=maximum((Ltarget-L0)-target)
    A.max_errors["target_readdition"]=max(A.max_errors["target_readdition"],target_readdition)
    if case["target"]=="reachable_change":
        a.close(name+"/dyadic_target_norm",np.sum(target*target),315/64,0.,0.)
        a.close(name+"/dyadic_explicit_R_norm",np.sum(explicit*explicit),7/8,0.,0.)
    elif case["target"]=="orthogonal_output_change":
        a.close(name+"/dyadic_target_norm",np.sum(target*target),25/8,0.,0.)
        a.zero(name+"/left_output_obstruction",M[:,3]@target,0.)
    elif case["target"]=="protected_input_change":
        a.close(name+"/dyadic_target_norm",np.sum(target*target),45/8,0.,0.)
        a.zero(name+"/right_input_obstruction",target@X.T@np.diag([1.,1.,1.,0.]),0.)
    final_objective, reference = verify_solver(A,case,d,meta,guard,M,Q,X)
    R = d["R"]
    initial_objective=float(np.sum(target*target))
    target_error=maximum(d["target_residual"])
    g.equal(name+"/reference_R",R,d["reference_R"])
    g.equal(name+"/original_guard",guard@R,0)
    g.equal(name+"/input_protection",R@Q,0)
    g.equal(name+"/normal_equation",d["reduced_normal_residual"],0,tol["normal_atol"])
    g.equal(name+"/feasible_projection",d["two_sided_projection_residual"],0)
    g.equal(name+"/orthogonal_U",d["U"].T@d["U"],np.eye(meta["left_nullity"]))
    g.equal(name+"/orthogonal_V",d["V"].T@d["V"],np.eye(meta["right_nullity"]))
    g.equal(name+"/ambient_reduced_prediction",M@R@X,d["A"]@d["Z"]@d["S"])
    g.check(name+"/objective_not_increased",meta["objective"]<=initial_objective+tol["objective_atol"],
            initial=initial_objective,final=meta["objective"])
    if case["expected_nonzero"]:
        g.check(name+"/nonzero_edit",maximum(R)>tol["nonzero_min"],max_abs_edit=maximum(R))
        g.check(name+"/strict_objective_improvement",initial_objective-meta["objective"]>tol["nonzero_min"],
                decrease=initial_objective-meta["objective"])
    else:
        g.equal(name+"/forced_zero_edit",R,0)
    if case["expected_exact"]:
        g.check(name+"/exact_terminal_target",target_error<=tol["network_atol"],error=target_error)
    else:
        g.check(name+"/nonzero_terminal_residual_retained",target_error>tol["nonzero_min"],error=target_error)
    if case["ridge"]>0:
        g.check(name+"/ridge_norm_bound",fro(R)<=meta["norm_bound"]+tol["matrix_atol"],norm=fro(R),bound=meta["norm_bound"])
        g.check(name+"/no_A_S_truncation",not meta["spectral_truncation_used"])
    else:
        g.check(name+"/declared_TSVD",meta["spectral_truncation_used"])
    full_path, endpoint = [], {}
    for group,Xin in inputs.items():
        base=baselines[group]
        for index,t in enumerate(A.protocol["path_scales"]):
            rel=name+"/"+group+"_path_"+str(index)+".npz"
            saved=A.arrays(rel)
            a.check(rel+"/keys",set(saved)==STATE_KEYS|{"X","edited_D0","predicted_terminal_change","actual_terminal_change"})
            a.equal(rel+"/X",saved["X"],Xin)
            expected_D0=np.asarray(layers[0]["D"],dtype=float)-t*R
            a.equal(rel+"/actual_D0",saved["edited_D0"],expected_D0)
            edited=[{k:np.asarray(v,dtype=float).copy() for k,v in layer.items()} for layer in layers]
            edited[0]["D"]=saved["edited_D0"]
            state={k:saved[k] for k in STATE_KEYS}
            verify_state(A,name+"/"+group+"_path_"+str(index),edited,old_head,new_head,Xin,state)
            change=state["new_logits"]-base["new_logits"]
            prediction=t*M@R@Xin
            a.equal(rel+"/saved_actual_delta",saved["actual_terminal_change"],change)
            a.equal(rel+"/saved_predicted_delta",saved["predicted_terminal_change"],prediction)
            prefix=name+"/"+group+"/t"+str(index)
            g.equal(prefix+"/finite_terminal_identity",change,prediction,tol["network_atol"])
            g.equal(prefix+"/old_head_preserved",state["old_head_logits"],base["old_head_logits"],tol["network_atol"])
            A.max_errors["finite_terminal"]=max(A.max_errors["finite_terminal"],maximum(change-prediction))
            A.max_errors["preserved_old_head"]=max(A.max_errors["preserved_old_head"],maximum(state["old_head_logits"]-base["old_head_logits"]))
            for j in range(3):
                qchange=state[f"layer_{j}_log_z"]-base[f"layer_{j}_log_z"]
                pchange=state[f"layer_{j}_risk_logit"]-base[f"layer_{j}_risk_logit"]
                cchange=state[f"layer_{j}_log_call"]-base[f"layer_{j}_log_call"]
                cref=t*G[j]@R@Xin
                g.equal(prefix+"/q_layer_"+str(j),state[f"layer_{j}_log_z"],base[f"layer_{j}_log_z"],tol["network_atol"])
                g.equal(prefix+"/risk_layer_"+str(j),state[f"layer_{j}_risk_logit"],base[f"layer_{j}_risk_logit"],tol["network_atol"])
                g.equal(prefix+"/call_layer_"+str(j),cchange,cref,tol["network_atol"])
                A.max_errors["preserved_q"]=max(A.max_errors["preserved_q"],maximum(qchange))
                A.max_errors["preserved_risk"]=max(A.max_errors["preserved_risk"],maximum(pchange))
                A.max_errors["call_propagation"]=max(A.max_errors["call_propagation"],maximum(cchange-cref))
                if group=="protected":
                    g.equal(prefix+"/protected_channels_"+str(j),state[f"layer_{j}_channels"],base[f"layer_{j}_channels"],tol["network_atol"])
                    A.max_errors["protected_channels"]=max(A.max_errors["protected_channels"],maximum(state[f"layer_{j}_channels"]-base[f"layer_{j}_channels"]))
            if case["expected_nonzero"] and group in ("train","probe") and t>0:
                g.check(prefix+"/terminal_signal_nonzero",maximum(change)>tol["nonzero_min"],amplitude=maximum(change))
            if group=="train":
                square=float(np.sum((state["new_logits"]-Ltarget)**2))
                actual=square+case["ridge"]*float(np.sum((t*R)**2))
                predicted=float(np.sum((t*M@R@X-target)**2))+case["ridge"]*float(np.sum((t*R)**2))
                g.equal(prefix+"/actual_terminal_objective",actual,predicted,tol["objective_atol"])
                full_path.append(dict(scale=t,actual_square_loss=square,actual_objective=actual,predicted_objective=predicted))
            if t==1:
                endpoint[group]=dict(terminal_change_max=maximum(change),
                    old_head_change_max=maximum(state["old_head_logits"]-base["old_head_logits"]),
                    q_change_max=[maximum(state[f"layer_{j}_log_z"]-base[f"layer_{j}_log_z"]) for j in range(3)],
                    risk_change_max=[maximum(state[f"layer_{j}_risk_logit"]-base[f"layer_{j}_risk_logit"]) for j in range(3)])
    gates=g.rows[start_gate:]
    original_case=dict(case=name,passed=sum(row["pass"] for row in gates),
        failed=sum(not row["pass"] for row in gates),initial_objective=initial_objective,
        final_objective=meta["objective"],target_residual_max=target_error,edit_frobenius=fro(R),
        guard_rank=meta["guard_retained_rank"],left_nullity=meta["left_nullity"],right_nullity=meta["right_nullity"],
        terminal_path=full_path)
    A.compare_json(name+"/case_summary",read(cp/"summary.json"),original_case)
    A.cases.append(dict(**original_case,independent_objective=final_objective,independent_R_error=maximum(R-reference),
        objective_improvement=initial_objective-final_objective,
        relative_objective_improvement=(initial_objective-final_objective)/initial_objective if initial_objective else 0.,
        target_readdition_roundoff=target_readdition,endpoints=endpoint,
        interpretation="Nonzero feasible terminal-loss edit." if case["expected_nonzero"]
        else "Obstruction control, not a nontrivial learning success."))

def verify_rejects(A):
    X=np.asarray(A.fixture["train_inputs"],dtype=float)
    for name,message in REJECTS.items():
        d=A.arrays("reject_inputs_"+name+".npz")
        wanted=dict(X=X,Y=np.ones((1,8)),guard=np.diag([1.,1.,1.,0.]),
                    M=np.array([[0.,0.,0.,1.]]),Q=np.eye(4)[:,3:4])
        ridge,rcond=.25,1e-12
        if name=="negative_ridge": ridge=-1
        if name=="nonorthogonal_Q": wanted["Q"]=2*wanted["Q"]
        if name=="target_column_mismatch": wanted["Y"]=np.ones((1,7))
        if name=="nonfinite_terminal_map": wanted["M"]=np.array([[0.,0.,np.nan,1.]])
        if name=="invalid_rcond": rcond=0
        A.a.check("reject/"+name+"/array_keys",set(d)==set(wanted))
        for k in wanted:
            A.a.equal("reject/"+name+"/actual_input_"+k,d[k],wanted[k])
        A.compare_json("reject/"+name+"/metadata",
            read(A.results/("reject_metadata_"+name+".json")),
            dict(rejection=name,ridge=ridge,rcond=rcond),0.,0.)
        outcome=read(A.results/("reject_outcome_"+name+".json"))
        A.compare_json("reject/"+name+"/actual_exception",outcome,
            dict(rejected=True,type="DomainError",message=message),0.,0.)
        A.g.check("reject/"+name,outcome.get("rejected") is True and outcome.get("type")=="DomainError",
                  detail=outcome.get("message"))
        A.a.check("reject/"+name+"/no_unexpected_exception_file",
                  not (A.results/("unexpected_rejection_"+name+".json")).exists())

def verify_archive(A, archive, before):
    expected_sha = "becb3a79f2b83c1c1a553dabc44896a3eef7490ab9262a2e93d83ff2b74a0966"
    archive_id = identity(archive, archive.parent)
    A.a.check("archive/exact_original_bytes", archive_id["bytes"]==234395 and archive_id["sha256"]==expected_sha,
              observed=archive_id)
    expected={row["file"]:row for row in before}
    rows=[]
    with tarfile.open(archive,"r:gz") as tf:
        members=tf.getmembers()
        A.a.check("archive/161_unique_regular_members",len(members)==161 and
                  len({m.name for m in members})==161 and all(m.isfile() for m in members))
        for member in members:
            data=tf.extractfile(member).read()
            if member.name=="ORIGINAL_MEMBER_IDENTITIES.json":
                write(A.out/"archived_member_identity_index.json",json.loads(data))
                continue
            row=dict(file=member.name,bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
            rows.append(row)
            A.a.check("archive/member/"+member.name,row==expected.get(member.name))
    A.a.check("archive/all_160_original_files_bound",len(rows)==160 and set(expected)=={x["file"] for x in rows})
    write(A.out/"original_archive_review.json",dict(archive=archive_id,members=rows))
    return archive_id

def verify_identity(A):
    frozen=read(A.root/"SOURCE_FREEZE.json")
    manifest_id=identity(A.root/"SOURCE_FREEZE.json",A.root)
    A.a.check("identity/manifest",manifest_id["sha256"]==MANIFEST,
              observed=manifest_id["sha256"],expected=MANIFEST)
    names={x["file"]:x for x in frozen["files"]}
    for name,expected in SOURCE_HASHES.items():
        actual=identity(A.root/name,A.root)
        A.a.check("identity/source/"+name,actual["sha256"]==expected and names[name]["sha256"]==expected,
                  actual=actual,expected_sha256=expected)
    for name,row in names.items():
        actual=identity(A.root/name,A.root)
        A.a.check("identity/manifest_entry/"+name,
                  actual["sha256"]==row["sha256"] and actual["bytes"]==row["bytes"])
    A.a.check("identity/frozen_before_first_run",
              frozen["status"]=="frozen_before_first_scientific_invocation" and frozen["scientific_calls_before_freeze"]==0)
    A.compare_json("identity/protocol_used",read(A.results/"protocol_used.json"),A.protocol,0.,0.)
    A.a.check("identity/case_order",[x["id"] for x in A.protocol["cases"]]==CASE_IDS)
    A.a.check("identity/reject_order",A.protocol["domain_rejections"]==list(REJECTS))
    A.a.equal("identity/path_scales",A.protocol["path_scales"],[0,.5,1])
    if any(not row["passed"] for row in A.a.rows):
        raise RuntimeError("Source/protocol identity check failed before numerical references")

def verify_costs_and_summary(A):
    original=read(A.results/"summary.json")
    saved_checks=read(A.results/"all_checks.json")
    for key,value in COUNTS.items():
        observed=original["counts"].get(key)
        A.g.check("global/"+key,observed==value,actual=observed,expected=value)
    A.a.check("coverage/original_gate_count",len(saved_checks)==886)
    A.a.check("coverage/reconstructed_gate_count",len(A.g.rows)==886)
    A.a.check("coverage/reconstructed_gate_names_unique",len({r["name"] for r in A.g.rows})==len(A.g.rows))
    A.compare_json("producer_gate_reconstruction",saved_checks,A.g.rows)
    A.a.check("original/gate_pass_summary",original["passed"]==sum(x["pass"] for x in saved_checks))
    A.a.check("original/gate_fail_summary",original["failed"]==sum(not x["pass"] for x in saved_checks))
    A.a.check("original/no_unexpected_exceptions",original["exceptions"]==[])
    A.compare_json("original/counts",original["counts"],COUNTS,0.,0.)
    for case in A.cases:
        original_case=read(A.results/case["case"]/"summary.json")
        matches=[x for x in original["cases"] if x["case"]==case["case"]]
        A.a.check("original/"+case["case"]+"/aggregate_occurrence",len(matches)==1)
        if matches:
            A.compare_json("original/"+case["case"]+"/aggregate_summary",matches[0],original_case,0.,0.)
    receipt=read(A.controller/"receipt.json")
    A.a.equal("original/controller_command",receipt["command"][1:],
              ["-B",str(A.root/"qualify_terminal_square.py"),str(A.results)])
    stdout_path=A.controller/"stdout.txt"
    stderr_path=A.controller/"stderr.txt"
    lines=[line for line in stdout_path.read_text().splitlines() if line.strip()]
    A.a.check("original/stdout_single_receipt",len(lines)==1)
    stdout=json.loads(lines[-1])
    A.a.check("original/controller_exit_success",receipt["exit_code"]==0 and not receipt["timed_out"] and receipt["launch_exception"] is None)
    A.a.check("original/stderr_empty",stderr_path.stat().st_size==0)
    A.a.check("original/stdout_size",receipt["stdout_bytes"]==stdout_path.stat().st_size)
    A.a.check("original/stderr_size",receipt["stderr_bytes"]==stderr_path.stat().st_size)
    frozen=read(A.root/"SOURCE_FREEZE.json")
    expected={row["file"]:row["sha256"] for row in frozen["files"]}
    A.compare_json("original/controller_source_before",receipt["source_before"],expected,0.,0.)
    A.compare_json("original/controller_source_after",receipt["source_after"],expected,0.,0.)
    A.a.check("original/controller_identity_claim",receipt["source_identities_unchanged"] and receipt["source_freeze_sha256"]==MANIFEST)
    runtime=read(A.results/"runtime.json")
    A.a.check("original/thread_requests",
              all(v=="1" for v in receipt["requested_thread_environment"].values()) and
              all(v=="1" for v in runtime["thread_environment"].values()))
    A.a.check("original/runtime_consistency",runtime["python"]==receipt["python"])
    A.a.check("original/resource_limits_declared",
              receipt["limits"]==dict(address_space_bytes=1024**3,cpu_seconds=60,wall_timeout_seconds=120))
    A.a.check("original/scope_matches_protocol",original["scope"]==A.protocol["scope"])
    A.compare_json("original/stdout_counts",stdout["counts"],COUNTS,0.,0.)
    A.a.check("original/stdout_gates",stdout["passed"]==original["passed"] and stdout["failed"]==original["failed"] and stdout["exceptions"]==len(original["exceptions"]))
    phases_before=original["phase_seconds_excluding_final_summary"]
    phases_after=stdout["phase_seconds_including_summary"]
    expected_phase_keys={"guard","solver","forward","checks","io","target_and_reference"}
    A.a.check("original/phase_fields",set(phases_before)==set(phases_after)==expected_phase_keys)
    for key in expected_phase_keys:
        before,after=phases_before[key],phases_after[key]
        A.a.check("original/phase_nonnegative/"+key,np.isfinite(before) and np.isfinite(after) and 0<=before<=after)
        if key!="io":
            A.a.close("original/only_final_io_phase_changes/"+key,after,before,0.,0.)
    before_wall=original["wall_seconds_before_summary"]
    inside_wall=stdout["wall_seconds_including_summary"]
    controller_wall=receipt["wall_seconds"]
    A.a.check("original/nested_wall_costs",0<=sum(phases_before.values())<=before_wall<=inside_wall<=controller_wall)
    A.a.check("original/after_phase_bound",sum(phases_after.values())<=inside_wall)
    for key in ("wall_seconds","child_user_seconds","child_system_seconds","child_maxrss_bytes_linux"):
        A.a.check("original/cost_finite/"+key,np.isfinite(receipt[key]) and receipt[key]>=0)
    A.a.check("original/measured_wall_within_limit",controller_wall<receipt["limits"]["wall_timeout_seconds"])
    return dict(runtime=runtime,controller=receipt,stdout=stdout,
                phase_seconds_before_summary=phases_before,
                phase_seconds_after_summary=phases_after,
                wall_seconds_before_summary=before_wall,
                wall_seconds_including_summary=inside_wall,
                unclassified_seconds_including_summary=inside_wall-sum(phases_after.values()),
                cost_scope="Nested measurements. Do not add controller and driver wall. Environment thread requests are not native thread/affinity verification. Phase io excludes JSON serialization performed before timed writes.")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("original",type=Path)
    parser.add_argument("out",type=Path)
    parser.add_argument("--archive",type=Path,required=True)
    args=parser.parse_args()
    started=time.perf_counter()
    args.out.mkdir(parents=True,exist_ok=False)
    A=Audit(args.original,args.out)
    before=A.inventory()
    write(args.out/"original_identity_before.json",before)
    costs=None
    archive_before=None
    try:
        verify_identity(A)
        archive_before=verify_archive(A,args.archive,before)
        if any(not row["passed"] for row in A.a.rows):
            raise RuntimeError("Original archive identity mismatch before numerical references")
        for case in A.protocol["cases"]:
            try:
                verify_case(A,case)
            except Exception as exc:
                record=dict(phase="case",case=case["id"],type=type(exc).__name__,
                            message=str(exc),traceback=traceback.format_exc())
                A.exceptions.append(record)
                A.a.check(case["id"]+"/audit_exception",False,exception=record)
                write(args.out/("failure_"+case["id"]+".json"),record)
        verify_rejects(A)
        costs=verify_costs_and_summary(A)
        all_npz=sorted(str(p.relative_to(A.results)) for p in A.results.rglob("*.npz"))
        for path in all_npz:
            A.arrays(path)
        A.a.check("coverage/all_103_npz_read",len(all_npz)==103 and set(all_npz)==set(A.cache))
        A.a.check("coverage/MP80_states",A.full_references==84,observed=A.full_references)
        A.a.check("coverage/local_MP80_layers",A.local_layers==252,observed=A.local_layers)
        A.a.check("coverage/MP80_cell_evaluations",A.cell_evaluations==12768,observed=A.cell_evaluations)
        A.a.check("coverage/all_seven_cases",len(A.cases)==7 and [c["case"] for c in A.cases]==CASE_IDS)
    except Exception as exc:
        record=dict(phase="global",type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc())
        A.exceptions.append(record)
        A.a.check("audit/global_exception",False,exception=record)
        write(args.out/"failure_global.json",record)
    after=A.inventory()
    A.a.check("identity/original_files_unchanged",before==after)
    if archive_before is not None:
        A.a.check("identity/original_archive_unchanged",identity(args.archive,args.archive.parent)==archive_before)
    forbidden={"terminal_square","multilayer_edit","log_chart","qualify_terminal_square"}
    A.a.check("independence/no_producer_modules_imported",not(forbidden&set(sys.modules)))
    write(args.out/"original_identity_after.json",after)
    write(args.out/"original_array_identities.json",{p:array_ids(d) for p,d in sorted(A.cache.items())})
    write(args.out/"all_checks.json",A.a.rows)
    write(args.out/"reconstructed_producer_gates.json",A.g.rows)
    write(args.out/"all_exceptions.json",A.exceptions)
    if costs is not None:
        write(args.out/"original_cost_review.json",costs)
    result=dict(schema="hcsn.terminal-square.independent-raw-audit.v1",
        source_commit=COMMIT,original_source_manifest_sha256=MANIFEST,
        passed=sum(c["passed"] for c in A.a.rows),failed=sum(not c["passed"] for c in A.a.rows),
        exceptions=A.exceptions,
        reconstructed_producer_gates=len(A.g.rows),
        reconstructed_producer_failures=sum(not g["pass"] for g in A.g.rows),
        original_npz_read=len(A.cache),original_files_bound=len(before),
        original_inputs_unchanged=before==after,
        counts=dict(mp80_full_network_references=A.full_references,mp80_local_layers=A.local_layers,
                    mp80_cell_evaluations=A.cell_evaluations,
                    producer_imports=0,new_SVD=0,new_edit_solves=0,new_primal_training=0),
        max_errors=A.max_errors,cases=A.cases,original_costs=costs,
        environment=dict(python=platform.python_version(),numpy=np.__version__,mpmath=mp.__version__,
            thread_environment={k:os.environ.get(k) for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS")}),
        elapsed_before_summary_seconds=time.perf_counter()-started,
        scope="Original saved terminal MSE panel, full MP80 elementary forward and saved-factor audit. No new optimization, generalization, CE optimum, BP replacement, or speed comparison.")
    write(args.out/"summary.json",result)
    print(json.dumps(dict(passed=result["passed"],failed=result["failed"],exceptions=len(A.exceptions),
        reconstructed_gates=len(A.g.rows),elapsed_after_summary_seconds=time.perf_counter()-started),allow_nan=False))
    return 0 if result["failed"]==0 and not A.exceptions and result["reconstructed_producer_failures"]==0 else 1

if __name__=="__main__":
    raise SystemExit(main())




