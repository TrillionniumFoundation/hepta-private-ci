"""Read-only independent audit; no producer import, call, or linear solve."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import time
import traceback
import numpy as np
import mpmath as mp

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def json_read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))

def put(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")

def m(value):
    return mp.mpf(float(value))

def fa(values):
    return np.asarray(values, dtype=float)

def mp_nested(value):
    if isinstance(value, (list, tuple)):
        return [mp_nested(v) for v in value]
    return mp.nstr(value, 85)

class Audit:
    def __init__(self, original, output, protocol):
        self.original, self.output, self.protocol = original, output, protocol
        self.results = original / "results_original_v1"
        self.gates, self.extra, self.cache, self.references = {}, [], {}, {}
        self.counts = {k: 0 for k in ("forward", "reverse", "step", "checked",
                                     "features", "coefficients", "generator", "linear_solve")}

    def read(self, name):
        if name in self.cache:
            return self.cache[name]
        metadata = json_read(self.results / (name + ".json"))
        path = self.results / (name + ".npz")
        arrays = {}
        if path.exists():
            with np.load(path, allow_pickle=False) as archive:
                arrays = {k: archive[k].copy() for k in archive.files}
        consumed = set()
        def decode(v):
            if isinstance(v, dict) and "npz_key" in v:
                a = arrays[v["npz_key"]]
                if list(a.shape) != v["shape"] or a.dtype.str != v["dtype"]:
                    raise ValueError("Array metadata mismatch: " + name)
                consumed.add(v["npz_key"])
                return a
            if isinstance(v, dict):
                return {k: decode(x) for k, x in v.items()}
            if isinstance(v, list):
                return [decode(x) for x in v]
            return v
        result = decode(metadata)
        if consumed != set(arrays):
            raise ValueError("Unreferenced arrays: " + name)
        self.cache[name] = result
        return result

    def check(self, name, passed, original=False, **detail):
        row = {"check": name, "passed": bool(passed), **detail}
        if original:
            if name in self.gates:
                raise ValueError("Duplicate original gate: " + name)
            self.gates[name] = row
        else:
            self.extra.append(row)

    def close(self, name, actual, expected, atol, rtol=0., original=False):
        a, e = fa(actual), fa(expected)
        valid = a.shape == e.shape and np.isfinite(a).all() and np.isfinite(e).all()
        error = np.abs(a-e) if valid else np.array([float("inf")])
        limits = atol + rtol*np.abs(e) if valid else np.ones(1)
        self.check(name, valid and np.all(error <= limits), original,
                   elements=int(a.size), shape=list(a.shape), atol=atol, rtol=rtol,
                   max_absolute_error=float(error.max()) if valid and error.size else None,
                   max_error_fraction=float((error/limits).max()) if valid and error.size else None)

    def mpclose(self, name, actual, expected, atol, rtol=0.):
        a = np.asarray(actual)
        e = np.asarray(expected, dtype=object)
        valid = a.shape == e.shape and np.isfinite(a).all()
        valid = valid and all(mp.isfinite(v) for v in e.flat)
        maximum, fraction, location = mp.mpf(0), mp.mpf(0), None
        if valid:
            for index in np.ndindex(a.shape):
                delta = abs(m(a[index])-e[index])
                limit = m(atol) + m(rtol)*abs(e[index])
                if delta > maximum:
                    maximum, location = delta, list(index)
                fraction = max(fraction, delta/limit)
        self.check(name, valid and fraction <= 1, elements=int(a.size), shape=list(a.shape),
                   reference="mpmath 80 dps; exact binary64 input lift",
                   atol=atol, rtol=rtol, max_absolute_error=float(maximum) if valid else None,
                   max_error_fraction=float(fraction) if valid else None, argmax=location)

    def call(self, name, kind):
        self.counts[kind] += 1
        source = self.read(name + "_input")
        target = self.read(name + "_output")
        ok = not (self.results / (name + "_failure.json")).exists()
        self.check(name + "_outcome", ok, True,
                   evidence="Saved input/output pair decoded; no failure shard. Contents checked separately.")
        return source, target

def reference_features(p):
    h, decay, gain = m(p["spacing"]), m(p["feature_decay"]), m(p["feature_gain"])
    grid = [h*(i+1) for i in range(p["nodes"])]
    z = [decay*s for s in grid]
    return {"grid": grid, "call": [gain/decay*(mp.exp(-x)+x-1) for x in z],
            "risk": [(1+x)*mp.exp(-x) for x in z]}

def reference_rates(p, value, features):
    h = m(p["spacing"])
    diffusion = m(p["diffusion"])**2/(2*h*h)
    width = m(p["maximum_speed"])-m(p["minimum_speed"])
    rows = {k: [] for k in ("down", "up", "speed", "logistic", "down_weight_jacobian", "down_input_derivative")}
    for i, (C, P) in enumerate(zip(features["call"], features["risk"])):
        z = m(value)+m(p["weight_risk"])*P-m(p["weight_call"])*C
        ell = 1/(1+mp.exp(-z))
        de = mp.exp(-abs(z))
        derivative = width*de/(1+de)**2
        speed = m(p["minimum_speed"])+width*ell
        rows["down"].append(diffusion*(2 if i == p["nodes"]-1 else 1)+speed/h)
        rows["up"].append(mp.mpf(0) if i == p["nodes"]-1 else diffusion)
        rows["speed"].append(speed)
        rows["logistic"].append(ell)
        rows["down_weight_jacobian"].append([-derivative*C/h, derivative*P/h])
        rows["down_input_derivative"].append(derivative/h)
    return rows

def transition(p, down, up):
    # Separate column destinations, independently of producer stencil code.
    M, R, dt = p["nodes"], p["queue_length"], m(p["step"])
    matrix = [[mp.mpf(0) for _ in range(M+R)] for _ in range(M+R)]
    for i in range(M):
        matrix[i][i] = 1-dt*(down[i]+up[i])
        matrix[i-1 if i else M+R-1][i] += dt*down[i]
        if i+1 < M:
            matrix[i+1][i] += dt*up[i]
    for i, value in enumerate(p["reset_distribution"]):
        matrix[i][M] = m(value)
    for k in range(1, R):
        matrix[M+k-1][M+k] = 1
    return matrix

def apply_matrix(matrix, vector):
    return [mp.fsum(c*x for c, x in zip(row, vector)) for row in matrix]

def loss_reference(trace, parameters):
    residual = mp.fsum(m(a)*m(x) for a, x in zip(parameters["terminal_active"], trace["active"][-1]))
    residual += mp.fsum(m(a)*m(x) for a, x in zip(parameters["terminal_queue"], trace["queue"][-1]))
    residual -= m(parameters["terminal_target"])
    event = mp.fsum(m(a)*m(x) for a, x in zip(parameters["event_weights"], trace["events"]))
    return {"terminal_residual": residual, "terminal_loss": residual**2/2,
            "event_loss": event, "loss": residual**2/2+event}

def audit_forward(audit, name):
    source, trace = audit.call(name, "forward")
    p, n = source["config"], len(source["inputs"])
    M, R, dt = p["nodes"], p["queue_length"], m(p["step"])
    audit.check(name+"/input_identity", np.array_equal(source["inputs"], trace["inputs"]))
    audit.check(name+"/config_identity", all(np.array_equal(fa(value), fa(trace["config"][key]))
                                           for key, value in p.items()))
    audit.check(name+"/initial_identity", np.array_equal(trace["active"][0], source["initial_active"])
                and np.array_equal(trace["queue"][0], source["initial_queue"]))
    audit.check(name+"/trajectory_shapes", trace["active"].shape == (n+1, M)
                and trace["queue"].shape == (n+1, R))
    exit_bound = m(p["diffusion"])**2/m(p["spacing"])**2+m(p["maximum_speed"])/m(p["spacing"])
    for key, value in (("diffusion_coefficient", m(p["diffusion"])**2/2), ("uniform_exit_bound", exit_bound),
                       ("cfl_load", dt*exit_bound)):
        audit.mpclose(name+"/derived_"+key, trace["config"][key], value, 3e-13, 3e-13)
    features = reference_features(p)
    for key in features:
        audit.mpclose(name+"/features/"+key, trace["features"][key], features[key], 3e-14, 3e-13)
    refs, predicted, events, releases = [], [], [], []
    minimum_coefficient = mp.mpf(1)
    for k in range(n):
        rates = reference_rates(p, source["inputs"][k], features)
        refs.append(rates)
        matrix = transition(p, rates["down"], rates["up"])
        minimum_coefficient = min(minimum_coefficient, min(min(row) for row in matrix))
        saved = [m(v) for v in np.concatenate((trace["active"][k], trace["queue"][k]))]
        predicted.append(apply_matrix(matrix, saved))
        events.append(dt*rates["down"][0]*m(trace["active"][k, 0]))
        releases.append(m(trace["queue"][k, 0]))
    for key in refs[0]:
        audit.mpclose(name+"/rates/"+key, trace[key], [row[key] for row in refs], 3e-13, 3e-13)
    observed = np.concatenate((trace["active"][1:], trace["queue"][1:]), axis=1)
    audit.mpclose(name+"/local_transport", observed, predicted, 2e-14, 2e-13)
    audit.mpclose(name+"/event_equation", trace["events"], events, 2e-14, 2e-13)
    audit.mpclose(name+"/release_equation", trace["releases"], releases, 1e-15)
    masses = [mp.fsum(m(v) for v in np.concatenate((x, q)))
              for x, q in zip(trace["active"], trace["queue"])]
    audit.mpclose(name+"/stored_mass", trace["mass"], masses, 2e-14)
    audit.mpclose(name+"/stored_mass_change", trace["mass_change"], [v-masses[0] for v in masses], 2e-14)
    audit.mpclose(name+"/state_times", trace["state_times"], [dt*k for k in range(n+1)], 1e-15)
    audit.mpclose(name+"/event_times", trace["event_times"], [dt*(k+1) for k in range(n)], 1e-15)
    audit.check(name+"/nonnegative", np.min(trace["active"]) >= 0 and np.min(trace["queue"]) >= 0
                and minimum_coefficient >= 0)
    audit.close(name+"/conserved_mass", trace["mass_change"], np.zeros(n+1), 5e-13)
    if name.endswith("/base"):
        audit.references[name] = refs
    return trace

def audit_step(audit, name):
    source, target = audit.call(name, "step")
    p = source["config"]
    rates = source["rates"]
    down, up = [list(map(m, rates[key])) for key in ("down", "up")]
    matrix = transition(p, down, up)
    observed = np.concatenate(target[:2])
    original = [m(v) for v in np.concatenate((source["active"], source["queue"]))]
    audit.mpclose(name+"/matrix_transport", observed, apply_matrix(matrix, original), 3e-12)
    audit.mpclose(name+"/event_equation", target[2], m(p["step"])*down[0]*m(source["active"][0]), 3e-14)
    audit.mpclose(name+"/release_equation", target[3], m(source["queue"][0]), 1e-15)
    audit.check(name+"/valid_transport_columns", all(min(row) >= 0 for row in matrix)
                and all(abs(mp.fsum(row[j] for row in matrix)-1) < mp.mpf("1e-70") for j in range(len(matrix))))
    return source, target

def audit_reverse(audit, name, trace, rates):
    source, saved = audit.call(name, "reverse")
    audit.check(name+"/trace_source_identity", source["trace_source"] == name.rsplit("/", 1)[0]+"/base_output")
    p, n = trace["config"], len(trace["inputs"])
    M, R, dt = p["nodes"], p["queue_length"], m(p["step"])
    adjoint = [None]*(n+1)
    adjoint[-1] = [m(v) for v in np.concatenate((source["terminal_active_adjoint"], source["terminal_queue_adjoint"]))]
    downbar, inputbar = [None]*n, [None]*n
    weight_terms = []
    for k in reversed(range(n)):
        matrix = transition(p, rates[k]["down"], rates[k]["up"])
        event_bar = m(source["event_adjoint"][k])
        following = adjoint[k+1]
        current = [mp.fsum(matrix[j][i]*following[j] for j in range(M+R)) for i in range(M+R)]
        current[0] += event_bar*dt*rates[k]["down"][0]
        adjoint[k] = current
        # Differentiate a single column destination transfer independently.
        sensitivities = []
        for i in range(M):
            destination = i-1 if i else M+R-1
            value = following[destination]-following[i]+(event_bar if i == 0 else 0)
            sensitivities.append(dt*m(trace["active"][k, i])*value)
        downbar[k] = sensitivities
        inputbar[k] = mp.fsum(s*d for s, d in zip(sensitivities, rates[k]["down_input_derivative"]))
        weight_terms.append([mp.fsum(s*rates[k]["down_weight_jacobian"][i][j]
                                    for i, s in enumerate(sensitivities)) for j in range(2)])
    expected = {"active_adjoint": [row[:M] for row in adjoint],
                "queue_adjoint": [row[M:] for row in adjoint],
                "down_rate_adjoint": downbar, "input_gradient": inputbar,
                "weight_gradient": [mp.fsum(row[j] for row in weight_terms) for j in range(2)],
                "initial_active_gradient": adjoint[0][:M], "initial_queue_gradient": adjoint[0][M:]}
    for key, value in expected.items():
        audit.mpclose(name+"/independent_"+key, saved[key], value, 2e-12, 2e-12)
    put(audit.output/(name+"_mp80_reference.json"), {key: mp_nested(v) for key, v in expected.items()})
    return saved

def dynamic_review(audit, case):
    name = case["id"]
    cfg = audit.protocol["original_protocol"]
    trace = audit_forward(audit, name+"/base")
    p, n = trace["config"], case["steps"]
    params = audit.read(name+"/loss_parameters")
    base_source = audit.read(name+"/base_input")
    base_expected = dict(cfg["base"]); base_expected["queue_length"] = case["queue_length"]
    audit.check(name+"/frozen_base_config", base_source["config"] == base_expected)
    audit.close(name+"/frozen_initial_active", base_source["initial_active"], case["initial_active"], 1e-15)
    audit.close(name+"/frozen_initial_queue", base_source["initial_queue"],
                np.full(case["queue_length"], case["queue_total"]/case["queue_length"]), 1e-15)
    input_ref = [(m(.35)*mp.sin(2*mp.pi*k/37)+m(.1)*mp.cos(2*mp.pi*k/13)
                  if name == "varying_input_long_queue" else -m(.2)+m(.3)*mp.cos(2*mp.pi*k/29))
                 for k in range(n)]
    audit.mpclose(name+"/frozen_input_formula", base_source["inputs"], input_ref, 3e-15)
    audit.close(name+"/terminal_active_weights", params["terminal_active"], np.linspace(-.3,.7,p["nodes"]), 1e-15)
    audit.close(name+"/terminal_queue_weights", params["terminal_queue"], np.linspace(.1,.5,p["queue_length"]), 1e-15)
    event_ref = [m(.3)+m(.2)*mp.sin(2*mp.pi*k/23) for k in range(n)]
    audit.mpclose(name+"/frozen_event_weights", params["event_weights"], event_ref, 3e-15)
    audit.check(name+"/terminal_target", params["terminal_target"] == cfg["loss"]["terminal_target"])
    reference_loss = loss_reference(trace, params)
    saved_loss = audit.read(name+"/loss")
    for key, value in reference_loss.items():
        audit.mpclose(name+"/objective/"+key, saved_loss[key], value, 2e-14, 2e-13)
    adjoint = audit_reverse(audit, name+"/adjoint", trace, audit.references[name+"/base"])
    inputs = audit.read(name+"/adjoint_input")
    audit.mpclose(name+"/terminal_active_loss_source", inputs["terminal_active_adjoint"],
                  [reference_loss["terminal_residual"]*m(v) for v in params["terminal_active"]], 2e-14)
    audit.mpclose(name+"/terminal_queue_loss_source", inputs["terminal_queue_adjoint"],
                  [reference_loss["terminal_residual"]*m(v) for v in params["terminal_queue"]], 2e-14)
    audit.check(name+"/event_loss_source", np.array_equal(inputs["event_adjoint"], params["event_weights"]))
    tol = cfg["tolerances"]
    audit.close(name+"_mass", trace["mass_change"], np.zeros(n+1), tol["mass_absolute"], original=True)
    audit.check(name+"_nonnegative", np.min(trace["active"]) >= 0 and np.min(trace["queue"]) >= 0, True)
    audit.check(name+"_nonzero_events", float(trace["events"].sum()) > 1e-3, True)
    audit.check(name+"_nonzero_releases", float(trace["releases"].sum()) > 1e-3, True)
    audit.check(name+"_nontrivial_weight_gradients", np.all(np.abs(adjoint["weight_gradient"]) > 1e-8), True)
    audit.close(name+"_event_times", trace["event_times"], p["step"]*np.arange(1,n+1), 1e-15, original=True)
    mass = audit_reverse(audit, name+"/mass_adjoint", trace, audit.references[name+"/base"])
    mass_input = audit.read(name+"/mass_adjoint_input")
    audit.check(name+"/mass_loss_sources", np.array_equal(mass_input["terminal_active_adjoint"], np.ones(p["nodes"]))
                and np.array_equal(mass_input["terminal_queue_adjoint"], np.ones(p["queue_length"]))
                and np.array_equal(mass_input["event_adjoint"], np.zeros(n)))
    for key in ("active_adjoint", "queue_adjoint"):
        audit.close(name+"_mass_"+key, mass[key], np.ones_like(mass[key]), tol["adjoint_mass_absolute"], original=True)
    for key in ("weight_gradient", "input_gradient"):
        audit.close(name+"_mass_"+key, mass[key], np.zeros_like(mass[key]), tol["adjoint_mass_absolute"], original=True)
    directions = audit.read(name+"/directions")
    k = np.arange(n, dtype=float)
    expected_input = np.cos(2*np.pi*k/19)/np.sqrt(n)
    expected_active = np.zeros(p["nodes"]); expected_active[0] += .1; expected_active[-1] -= .1
    expected_queue = np.zeros(p["queue_length"]); expected_queue[0] += .05; expected_queue[-1] -= .05
    for key, value in (("input", expected_input), ("active", expected_active), ("queue", expected_queue)):
        audit.close(name+"/direction_"+key, directions[key], value, 1e-15)
    targets = [adjoint["weight_gradient"][0], adjoint["weight_gradient"][1],
               adjoint["input_gradient"]@directions["input"],
               adjoint["initial_active_gradient"]@directions["active"]+
               adjoint["initial_queue_gradient"]@directions["queue"]]
    audit.close(name+"/directional_target_identity", directions["adjoint_directional_derivatives"], targets, 2e-14)
    base_input = audit.read(name+"/base_input")
    for si, h in enumerate(cfg["finite_differences"]["steps"]):
        for di, direction in enumerate(cfg["finite_differences"]["directions"]):
            originals, references, records = {}, {}, {}
            for sign, label in ((-1, "minus"), (1, "plus")):
                prefix = name+f"/fd_{si}_{di}_{label}"
                fd_trace = audit_forward(audit, prefix)
                original = audit.read(prefix+"_input")
                records[label] = original
                original_loss = audit.read(prefix+"_loss")
                independent_loss = loss_reference(fd_trace, params)
                originals[label] = original_loss["loss"]
                references[label] = independent_loss["loss"]
                for key, value in independent_loss.items():
                    audit.mpclose(prefix+"/objective_"+key, original_loss[key], value, 2e-14, 2e-13)
                expected_p = dict(base_input["config"])
                ii, aa, qq = [base_input[key].copy() for key in ("inputs", "initial_active", "initial_queue")]
                if di < 2:
                    expected_p[direction] += sign*h
                elif di == 2:
                    ii += sign*h*directions["input"]
                else:
                    aa += sign*h*directions["active"]; qq += sign*h*directions["queue"]
                audit.check(prefix+"/frozen_perturbation", all(np.array_equal(fa(v), fa(original["config"][key]))
                    for key, v in expected_p.items()) and np.array_equal(ii, original["inputs"])
                    and np.array_equal(aa, original["initial_active"]) and np.array_equal(qq, original["initial_queue"]))
            denominator = (records["plus"]["config"][direction]-records["minus"]["config"][direction]) if di < 2 else 2*h
            estimate = (originals["plus"]-originals["minus"])/denominator
            stored = audit.read(name+f"/fd_{si}_{di}_comparison")
            audit.check(name+f"/fd_{si}_{di}_stored_identity", stored["denominator"] == denominator
                        and stored["fd"] == estimate and stored["adjoint"] == targets[di])
            settings = cfg["finite_differences"]
            audit.close(name+f"_fd_{si}_{di}", estimate, targets[di], settings["atol"], settings["rtol"], original=True)
            independent_fd = (references["plus"]-references["minus"])/m(denominator)
            audit.mpclose(name+f"/fd_{si}_{di}_mp_objective", targets[di], independent_fd,
                          settings["atol"], settings["rtol"])

def queue_review(audit):
    cfg = audit.protocol["original_protocol"]
    for R in cfg["queue_timing"]["queue_lengths"]:
        name = "queue_timing_"+str(R)
        trace = audit_forward(audit, name+"/full_flow")
        p = trace["config"]
        audit.close(name+"_no_early_active", trace["active"][:R], np.zeros_like(trace["active"][:R]), 1e-15, original=True)
        audit.close(name+"_release_state", trace["active"][R], p["reset_distribution"], 1e-15, original=True)
        audit.close(name+"_release_queue", trace["queue"][R], np.zeros(R), 1e-15, original=True)
        audit.close(name+"_no_event_in_release_step", trace["events"][:R], np.zeros(R), 1e-15, original=True)
        releases = np.zeros(R+1); releases[R-1] = 1.
        audit.close(name+"_releases", trace["releases"], releases, 1e-15, original=True)
        audit.close(name+"_release_timestamp", trace["state_times"][R], R*p["step"], 1e-15, original=True)
        source, target = audit_step(audit, name+"/seed")
        audit.close(name+"_seed_event", target[2], 1., 1e-15, original=True)
        audit.close(name+"_seed_release", target[3], 0., 1e-15, original=True)
        observed = []
        for k in range(R):
            next_input, following = audit_step(audit, name+f"/isolated_{k}")
            audit.check(name+f"/isolated_{k}/chain_identity", np.array_equal(next_input["active"], target[0])
                        and np.array_equal(next_input["queue"], target[1]))
            observed.append(following[3])
            audit.close(name+f"_isolated_event_{k}", following[2], 0., 1e-15, original=True)
            target = following
        expected = np.zeros(R); expected[-1] = 1.
        audit.close(name+"_seed_to_release", observed, expected, 1e-15, original=True)
        audit.close(name+"_isolated_final_active", target[0], p["reset_distribution"], 1e-15, original=True)
        timestamps = audit.read(name+"/timestamp_semantics")
        audit.check(name+"/timestamp_semantics", timestamps["seed_event_time"] == p["step"]
                    and timestamps["release_time"] == (R+1)*p["step"]
                    and timestamps["elapsed_refractory"] == R*p["step"]
                    and timestamps["isolated_subkernel_is_original_model"] is False)

def constant_review(audit, N):
    name = "constant_grid_"+str(N)
    cfg, tol = audit.protocol["original_protocol"], audit.protocol["original_protocol"]["tolerances"]
    original, p = audit.call(name+"/checked", "checked")
    audit.check(name+"/frozen_grid_parameters", p["nodes"] == N and p["spacing"] == 1/N
                and p["step"] == 1/(4*N*N) and p["queue_length"] == N*N//4
                and p["weight_call"] == p["weight_risk"] == 0
                and np.count_nonzero(p["reset_distribution"]) == 1
                and p["reset_distribution"][N//2-1] == 1)
    audit.check(name+"/checked_input_identity", all(np.array_equal(fa(v), fa(p[key]))
                                                for key, v in original["config"].items()))
    _, fv = audit.call(name+"/features", "features")
    features = reference_features(p)
    for key in features:
        audit.mpclose(name+"/features/"+key, fv[key], features[key], 3e-14, 3e-13)
    _, rates = audit.call(name+"/rates", "coefficients")
    reference = reference_rates(p, 0., features)
    for key in reference:
        audit.mpclose(name+"/rates/"+key, rates[key], reference[key], 3e-13, 3e-13)
    _, Q = audit.call(name+"/generator", "generator")
    expected_Q = [[mp.mpf(0) for _ in range(N)] for _ in range(N)]
    for j in range(N):
        expected_Q[j][j] = -(reference["down"][j]+reference["up"][j])
        if j:
            expected_Q[j-1][j] = reference["down"][j]
        if j+1 < N:
            expected_Q[j+1][j] = reference["up"][j]
    audit.mpclose(name+"/generator_formula", Q, expected_Q, 3e-13, 3e-13)
    audit.close(name+"_constant_speed", rates["speed"], np.full(N, .5), 1e-15, original=True)
    h, dt, D, v = m(p["spacing"]), m(p["step"]), m(p["diffusion"])**2/2, mp.mpf("0.5")
    up, down, top = D/h**2, D/h**2+v/h, 2*D/h**2+v/h
    ratio = up/down
    # Finite geometric polynomials for each hitting-time increment. No solve.
    increments = [ratio**(N-i)/top + mp.fsum(ratio**k for k in range(N-i))/down
                  for i in range(1, N+1)]
    finite_mean = [mp.fsum(increments[:i]) for i in range(1, N+1)]
    continuum = [i*h/v-D/v**2*(mp.exp(v*(i*h-1)/D)-mp.exp(-v/D)) for i in range(1,N+1)]
    closed = audit.read(name+"/closed_references")
    audit.mpclose(name+"/stored_closed_mean", closed["finite_chain_mean"], finite_mean, 2e-11, 2e-11)
    audit.mpclose(name+"/stored_continuum_reference", closed["reflected_continuum_mean"], continuum, 2e-14, 2e-13)
    mean_input, mean = audit.call(name+"/mean_solve", "linear_solve")
    occ_input, occupation = audit.call(name+"/occupation_solve", "linear_solve")
    reset = fa(p["reset_distribution"])
    audit.check(name+"/linear_system_identity", np.array_equal(mean_input["matrix"], -Q.T)
                and np.array_equal(occ_input["matrix"], -Q)
                and np.array_equal(mean_input["rhs"], np.ones(N))
                and np.array_equal(occ_input["rhs"], reset))
    audit.mpclose(name+"/independent_mean_polynomial", mean, finite_mean, 2e-11, 2e-11)
    for title, matrix, vector, rhs in (("mean", mean_input["matrix"], mean, mean_input["rhs"]),
                                       ("occupation", occ_input["matrix"], occupation, occ_input["rhs"])):
        product = [mp.fsum(m(c)*m(x) for c, x in zip(row, vector)) for row in matrix]
        audit.mpclose(name+"/mp80_"+title+"_residual", rhs, product, 2e-11)
    audit.close(name+"_mean_closed_form", mean, closed["finite_chain_mean"], tol["mean_solve_absolute"], tol["mean_solve_relative"], True)
    audit.close(name+"_mean_residual", -Q.T@mean, np.ones(N), tol["mean_solve_absolute"], original=True)
    audit.close(name+"_occupation_residual", -Q@occupation, reset, tol["mean_solve_absolute"], original=True)
    mean_reset = float(reset@mean)
    audit.close(name+"_mean_duality", occupation.sum(), mean_reset, tol["mean_solve_absolute"], original=True)
    audit.check(name+"_mean_upper_bound", mean_reset <= .5/p["minimum_speed"]+tol["mean_solve_absolute"], True)
    R = p["queue_length"]
    refractory = R*p["step"]
    rate = 1/(refractory+mean_reset)
    active, queue = rate*occupation, np.full(R, p["step"]*rate)
    step_input, following = audit_step(audit, name+"/stationary_step")
    audit.close(name+"/stationary_input_active", step_input["active"], active, 2e-14)
    audit.close(name+"/stationary_input_queue", step_input["queue"], queue, 2e-14)
    audit.close(name+"_stationary_active", following[0], active, tol["stationary_absolute"], original=True)
    audit.close(name+"_stationary_queue", following[1], queue, tol["stationary_absolute"], original=True)
    audit.close(name+"_stationary_event_rate", following[2]/p["step"], rate, tol["stationary_absolute"], original=True)
    audit.close(name+"_stationary_mass", active.sum()+queue.sum(), 1., tol["stationary_absolute"], original=True)
    augmented = audit.read(name+"/augmented_transition")
    T = augmented["matrix"]
    audit.mpclose(name+"/augmented_transition_formula", T, transition(p, reference["down"], reference["up"]), 2e-14)
    audit.close(name+"/active_step_identity", augmented["active_step"], np.eye(N)+p["step"]*Q, 2e-14)
    audit.check(name+"_transition_nonnegative", np.min(T) >= 0, True)
    audit.close(name+"_transition_column_mass", T.sum(axis=0), np.ones(N+R), tol["transition_absolute"], original=True)
    audit.close(name+"_transition_stencil_agreement", T@np.concatenate((active,queue)), np.concatenate(following[:2]), tol["stationary_absolute"], original=True)
    grid = np.arange(1, N+1)*p["spacing"]
    top_observed = float((Q.T@((1-grid)**2))[-1])
    audit.close(name+"_top_reflection_consistency", top_observed, float(2*D+v*h), tol["top_consistency_absolute"], original=True)
    put(audit.output/(name+"_mp80_reference.json"), {"finite_mean": mp_nested(finite_mean),
         "reflected_continuum_mean": mp_nested(continuum), "hitting_time_increments": mp_nested(increments),
         "method": "Explicit finite geometric sums; zero matrix solves."})
    row = {"nodes": N, "finite_mean_at_reset": mean_reset, "stationary_rate": rate,
           "continuum_mean_at_reset": float(continuum[N//2-1]),
           "mean_error": abs(mean_reset-float(continuum[N//2-1])), "top_generator": top_observed,
           "top_continuum_generator": float(2*D), "refractory": refractory,
           "continuum_rate": 1/(refractory+float(continuum[N//2-1]))}
    audit.references[name+"/reported_row"] = row
    return row

def negative_review(audit):
    for kind in audit.protocol["original_protocol"]["negative_controls"]:
        name = "negative/"+kind
        source = audit.read(name+"_input")
        failure = audit.read(name+"_failure")
        audit.counts["forward"] += 1
        if kind == "nonfinite_grid_size":
            invalid = source["changed_field"] == "nodes" and np.isnan(source["replacement_value"][0])
        elif kind == "nonfinite_input":
            invalid = not np.isfinite(source["inputs"]).all()
        elif kind == "negative_initial_active":
            invalid = np.any(source["active"] < 0)
        elif kind == "reset_mass_not_one":
            invalid = abs(sum(source["config"]["reset_distribution"])-1) > 1e-12
        elif kind == "cfl_violation":
            p = source["config"]
            load = m(p["step"])*(m(p["diffusion"])**2/m(p["spacing"])**2+m(p["maximum_speed"])/m(p["spacing"]))
            invalid = load > 1
        else:
            raise ValueError("Unknown frozen negative control")
        no_output = not (audit.results/(name+"_output.json")).exists()
        audit.check(name+"_outcome", invalid and failure["exception_type"] == "DomainError" and no_output, True,
                    evidence="Original invalid bytes and recorded DomainError; zero rejection replays.")

def input_identities(original, members_path, archive_path, protocol):
    if sha(members_path) != protocol["members_sha256"] or sha(archive_path) != protocol["archive_sha256"]:
        raise ValueError("Frozen original inventory/archive identity differs")
    members = json_read(members_path)
    rows = []
    for row in members["files"]:
        relative = Path(row["file"])
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("Invalid inventory path")
        path = original/relative
        value = {"file": row["file"], "bytes": path.stat().st_size, "sha256": sha(path)}
        if value != row:
            raise ValueError("Original file identity differs: "+row["file"])
        rows.append(value)
    if len(rows) != protocol["original_file_count"]:
        raise ValueError("Original member count differs")
    return rows

def run(args):
    started = time.perf_counter()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    protocol = json_read(Path(__file__).with_name("review_protocol.json"))
    audit = Audit(args.original.resolve(), output, protocol)
    before, after, failures, phases = None, None, [], []
    put(output/"started.json", {"python": platform.python_version(), "numpy": np.__version__,
         "mpmath": mp.__version__, "mp_dps": 80, "producer_calls": 0, "linear_solves": 0,
         "review_freeze_sha256": args.freeze_sha256, "scope": "Original saved bytes only."})
    def phase(name, function):
        phase_start = time.perf_counter()
        try:
            function()
        except Exception as error:
            failures.append({"phase": name, "type": type(error).__name__, "reason": str(error),
                             "traceback": traceback.format_exc()})
        phases.append({"name": name, "seconds": time.perf_counter()-phase_start})
        put(output/("checkpoint_"+name+".json"), {"original_gates": list(audit.gates.values()),
            "independent_checks": audit.extra, "exceptions": failures, "counts": audit.counts})
    try:
        before = input_identities(audit.original, args.members, args.archive, protocol)
        put(output/"original_identity_before.json", before)
        if sha(audit.original/"protocol.json") != protocol["original_protocol_sha256"]:
            raise ValueError("Original protocol hash differs")
        if json_read(audit.original/"protocol.json") != protocol["original_protocol"]:
            raise ValueError("Review protocol embeds different original protocol")
        with mp.workdps(80):
            npz_paths = [row["file"] for row in before if row["file"].endswith(".npz")]
            for path in npz_paths:
                relative = Path(path).relative_to("results_original_v1")
                audit.read(str(relative.with_suffix("")))
            audit.check("all_npz_metadata_decoded", len(npz_paths) == protocol["original_npz_count"], count=len(npz_paths))
            for case in protocol["original_protocol"]["dynamic_cases"]:
                phase(case["id"], lambda case=case: dynamic_review(audit, case))
            phase("queue", lambda: queue_review(audit))
            for nodes in protocol["original_protocol"]["constant_rate_panel"]["nodes"]:
                phase("constant_"+str(nodes), lambda nodes=nodes: constant_review(audit, nodes))
            phase("negative", lambda: negative_review(audit))
    except Exception as error:
        failures.append({"phase": "initialization", "type": type(error).__name__, "reason": str(error),
                         "traceback": traceback.format_exc()})
    try:
        after = input_identities(audit.original, args.members, args.archive, protocol)
        put(output/"original_identity_after.json", after)
    except Exception as error:
        failures.append({"phase": "identity_after", "type": type(error).__name__, "reason": str(error)})
    try:
        original = audit.read("summary")
        source_manifest = json_read(audit.original/"SOURCE_FREEZE.json")
        source_before, source_after = audit.read("source_identity_before"), audit.read("source_identity_after")
        audit.check("frozen_sources_unchanged", source_before == source_after == source_manifest["files"]
                    and before == after and before is not None, True)
        for key, expected in protocol["expected_explicit_call_counts"].items():
            audit.check("explicit_count_"+key, audit.counts[key] == expected, True,
                        observed=audit.counts[key], expected=expected)
        case_names = [case["id"] for case in protocol["original_protocol"]["dynamic_cases"]]
        audit.check("dynamic_cases_complete", all(name+"/fd_1_3_plus_outcome" in audit.gates
                    and not any(f["phase"] == name for f in failures) for name in case_names), True)
        constants = audit.read("constant_rate_panel_summary")
        audit.check("constant_grids_complete", [row["nodes"] for row in constants["rows"]] == [8,16,32]
                    and not any(f["phase"].startswith("constant_") for f in failures), True)
        original_names = [row["check"] for row in original["checks"]]
        previous = None
        for row in constants["rows"]:
            reference = audit.references["constant_grid_"+str(row["nodes"])+"/reported_row"]
            for key, value in reference.items():
                audit.close("constant_summary_"+str(row["nodes"])+"/"+key, row[key], value, 3e-12)
            if previous is not None:
                order = float(np.log(previous["mean_error"]/reference["mean_error"])/np.log(2))
                audit.close("constant_summary_"+str(row["nodes"])+"/observed_order_arithmetic",
                            row["observed_mean_order"], order, 3e-11)
            previous = reference
        audit.check("no_convergence_order_gate", constants["convergence_order_gate"] is None)
        audit.check("original_gate_name_coverage", len(original_names) == 185
                    and len(set(original_names)) == 185 and set(original_names) == set(audit.gates),
                    missing=sorted(set(original_names)-set(audit.gates)), extra=sorted(set(audit.gates)-set(original_names)))
        mismatches = [row["check"] for row in original["checks"]
                      if row["check"] in audit.gates and row["passed"] != audit.gates[row["check"]]["passed"]]
        audit.check("original_gate_status_agreement", not mismatches, mismatches=mismatches)
        receipt = json_read(audit.original/"execution_original_v1/receipt.json")
        audit.check("original_receipt_identity", receipt["source_commit"] == protocol["source_commit"]
                    == original["source_commit"] and receipt["exit_code"] == 0
                    and receipt["timed_out"] is False and receipt["launch_exception"] is None)
        audit.check("original_summary_counts", original["checks_total"] == 185
                    and original["checks_failed"] == 0 and original["exceptions"] == []
                    and original["explicit_call_counts"] == audit.counts)
        files = audit.read("artifact_manifest")["files"]
        bad = [row["file"] for row in files if sha(audit.results/row["file"]) != row["sha256"]
               or (audit.results/row["file"]).stat().st_size != row["bytes"]]
        audit.check("producer_artifact_manifest_matches", not bad, mismatches=bad)
    except Exception as error:
        failures.append({"phase": "summary_reconstruction", "type": type(error).__name__, "reason": str(error),
                         "traceback": traceback.format_exc()})
    combined = list(audit.gates.values())+audit.extra
    failed = [row for row in combined if not row["passed"]]
    report = {"schema": "hcsn.population.independent-raw-audit.v1", "passed": not failed and not failures,
              "source_commit": protocol["source_commit"], "original_archive_sha256": protocol["archive_sha256"],
              "original_files_checked_before_after": len(before) if before else 0,
              "original_identities_unchanged": before is not None and before == after,
              "original_gates_reconstructed": len(audit.gates), "independent_checks": len(audit.extra),
              "checks_total": len(combined), "checks_failed": len(failed), "failed_checks": failed,
              "exceptions": failures, "counts_from_original_artifact_pairs": audit.counts,
              "checks": combined, "producer_calls": 0, "producer_imports": 0, "new_linear_solves": 0,
              "mp_dps": 80, "phase_seconds": phases, "wall_before_summary_seconds": time.perf_counter()-started,
              "scope": "Fixed original panel only; local transport residuals and independently unrolled matrix adjoints on saved states. Not a new forward simulation or continuum proof.",
              "known_static_range_limits": protocol["known_static_range_limits"]}
    put(output/"RAW_REVIEW.json", report)
    print(json.dumps({key: report[key] for key in ("passed", "checks_total", "checks_failed", "original_gates_reconstructed", "original_identities_unchanged", "exceptions")}, allow_nan=False))
    return 0 if report["passed"] else 1

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original", type=Path, required=True)
    parser.add_argument("--members", type=Path, required=True)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--freeze-sha256", required=True)
    args = parser.parse_args()
    freeze_path = Path(__file__).with_name("REVIEW_FREEZE.json")
    if sha(freeze_path) != args.freeze_sha256:
        raise SystemExit("Review freeze identity mismatch; zero review")
    for entry in json_read(freeze_path)["files"]:
        if Path(entry["file"]).name != entry["file"] or sha(freeze_path.with_name(entry["file"])) != entry["sha256"]:
            raise SystemExit("Review source mismatch; zero review")
    raise SystemExit(run(args))
