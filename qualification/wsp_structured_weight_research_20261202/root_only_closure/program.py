"""Root-only M134 closure ablation: one Q147 proposal and complete RN/DP.

The original16 roots must attain their fixed-B oracle exactly. Other states
are measured against KEEP and 0cc, but their nondecrease is NOT an acceptance
condition. This arm has no safety-adoption authority and never reads fresh128.
"""
import argparse
import copy
from fractions import Fraction as F
import gzip
import hashlib
import io
import json
import math
import os
from pathlib import Path
import resource
import signal
import struct
import sys
import time
import types
import zipfile

ANCHOR = "cce6d9e9a1b9a2f17c2fbe3668fedccdaba6de3499d32bb3bd737c656efd9c1b"
CURRENT = "0ccddbd2fdd970af92edff537dd2fa638122703f6059f85e6da8f1bab0a05b8e"
MARGIN, GUARD = F(1, 2**30), F(1, 2**36)
TERMINAL = (0, 4, 5)


def need(ok, why):
    if not ok:
        raise ValueError(why)


def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sha(b):
    return hashlib.sha256(b).hexdigest()


def pin(path):
    raw = Path(path).read_bytes()
    return {"path": str(path), "bytes": len(raw), "sha256": sha(raw)}


def read(spec):
    raw = Path(spec["path"]).read_bytes()
    need(len(raw) == spec["bytes"] and sha(raw) == spec["sha256"], "whole input pin: " + spec["path"])
    return raw


def save(path, value, binary=False):
    raw = value if binary else canonical(value) + b"\n"
    with Path(path).open("xb") as out:
        out.write(raw)
        out.flush()
        os.fsync(out.fileno())
    return {"path": str(path), "bytes": len(raw), "sha256": sha(raw)}


def packed(x):
    return {"numerator_hex": format(x.numerator, "x"), "denominator_hex": format(x.denominator, "x")}


def unpacked(x):
    return F(int(x["numerator_hex"], 16), int(x["denominator_hex"], 16))


def exact(x):
    need(type(x) in (float, int) and math.isfinite(x), "finite scalar")
    return F.from_float(float(x))


def word(x):
    return struct.unpack("<Q", struct.pack("<d", float(x)))[0]


def typed(x):
    if type(x) is float:
        return ["f64", format(word(x), "016x")]
    if type(x) is list:
        return ["list", [typed(v) for v in x]]
    if type(x) is dict:
        return ["dict", [[k, typed(x[k])] for k in sorted(x)]]
    need(x is None or type(x) in (str, int, bool), "closed typed JSON tree")
    return [type(x).__name__, x]


def protected(model):
    m = copy.deepcopy(model)
    for a in range(3):
        m["network"]["w2"][a] = None
        m["network"]["b2"][a] = None
    return typed(m)


def head(model):
    net = model["network"]
    need(len(net["w2"]) == len(net["b2"]) == 4 and all(len(row) == 48 for row in net["w2"]), "four H49 affine rows")
    return [float(v) for a in range(4) for v in net["w2"][a]+[net["b2"][a]]]


def load_module(name, spec):
    raw = read(spec)
    module = types.ModuleType(name)
    module.__file__ = spec["path"]
    sys.modules[name] = module
    exec(compile(raw, spec["path"], "exec"), module.__dict__)
    return module


def method_sha(p):
    return sha(canonical({k: v for k, v in p.items() if k != "production_receipt"}))


class Budget:
    def __init__(self, limits):
        self.limits, self.cpu, self.wall = limits, time.process_time(), time.monotonic()

    def check(self):
        need(time.process_time()-self.cpu < self.limits["cpu_seconds"] and
             time.monotonic()-self.wall < self.limits["wall_seconds"], "fixed stage budget exhausted")

    def spent(self):
        return {"CPU_seconds": time.process_time()-self.cpu, "wall_seconds": time.monotonic()-self.wall,
                "maxrss_KiB": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}


def action_value(w, s, a, values, work):
    work["exact_action_equations"] += 1
    if a in TERMINAL:
        return exact(w["g"]["terminal"][s][a])
    links = w["edges"][s][a-1]
    work["exact_action_edge_terms"] += len(links)
    return sum((prob*(values[c]-fee) for prob, c, fee in links), F())


def admit_and_build(p, budget, work):
    geometry = load_module("root_floor_fixed_geometry", p["geometry_source"])
    reader = load_module("root_floor_fixed_integer_RN", p["qualified_reader"])
    read(p["source49"])
    with zipfile.ZipFile(io.BytesIO(read(p["model_archive"]))) as z:
        anchor_raw = z.read("ORIGINAL_KEEP.MODEL.json")
    current_raw = read(p["current_model"])
    recovered = read(p["recovery_candidate"])
    need(sha(anchor_raw) == ANCHOR and sha(current_raw) == CURRENT and current_raw == recovered+b"\n", "whole anchor/current lineage")
    owner = json.loads(read(p["current_owner_result"]))
    owner_plan = json.loads(read(p["current_owner_protocol"]))
    values_raw = read(p["current_values"])
    need(owner["candidate"]["sha256"] == sha(recovered) and owner["values"]["sha256"] == sha(values_raw), "current candidate and all-vector receipt")
    need(owner["source"]["sha256"] == sha(read(p["current_owner_source"])) and
         owner["protocol"]["sha256"] == p["current_owner_protocol"]["sha256"], "actual current RN/value producer")
    need(owner_plan["reader"]["sha256"] == p["qualified_reader"]["sha256"] and
         owner["work"]["candidate_rn"]["full_rows_completed"] == 26064, "reused complete current Q RN receipt")
    anchor, current = json.loads(anchor_raw), json.loads(current_raw)
    need(anchor["fit"] == current["fit"] == 11 and protected(anchor) == protected(current), "same fit11 protected model")
    ah, ch = head(anchor), head(current)
    need([word(v) for v in ah[147:]] == [word(v) for v in ch[147:]], "B49 protected complete words")
    q0, qc = [exact(v) for v in ah[:147]], [exact(v) for v in ch[:147]]
    radius = sum((v*v for v in q0), F())/4
    current_radius = sum(((v-u)**2 for u, v in zip(q0, qc)), F())
    need(0 < radius < 1 and current_radius <= radius and radius == unpacked(owner["exact_radius_squared"]), "original immutable anchor sphere")
    worlds = geometry.load_worlds(p, q0, work, budget)
    previous = json.loads(values_raw)["worlds"]
    closure_receipt = json.loads(gzip.decompress(read(p["mandatory_closure_receipt"])))
    need(closure_receipt["scope"] == "ROOT_NECESSARY" and len(previous) == 16, "previous complete mandatory closure")
    rows, memberships, dedup, proof_worlds, closure_sets = [], [], {}, [], []
    for wi, (w, v) in enumerate(zip(worlds, previous)):
        budget.check()
        need(v["id"] == w["id"] and len(v["candidate_actions"]) == len(v["candidate_q_words"]) == w["n"], "current world partition")
        ca = v["candidate_actions"]
        cv, cg, cf = [[unpacked(x) for x in v[k]] for k in ("candidate_values", "candidate_gross", "candidate_fees")]
        ka = v["keep_actions"]
        kv, kg, kf = [[unpacked(x) for x in v[k]] for k in ("keep_values", "keep_gross", "keep_fees")]
        need(len(ka) == len(kv) == len(kg) == len(kf) == w["n"], "complete original KEEP references")
        need(len(cv) == len(cg) == len(cf) == w["n"], "current complete V/G/C")
        states, ties, reached = geometry.root_closure(w)
        closure_sets.append({"world": w["id"], "forced_states": states, "tie_boundary": ties, "closure_states": reached})
        M = set(states)
        need(not ties and M == set(reached) and w["g"]["initial"] in M, "all roots in closed unique-optimal region")
        floor = [w["u"][s] if s in M else cv[s] for s in range(w["n"])]
        witness = [w["best"][s][0] if s in M else ca[s] for s in range(w["n"])]
        safe = []
        for s in range(w["n"]):
            if s % 128 == 0:
                budget.check()
            mask = sum(int(x) << a for a, x in enumerate(w["g"]["masks"][s]))
            scores = [word(x) for x in w["scores"][s]]
            need(reader.first_index_argmax(scores, mask) == ka[s] and ka[s] in w["covers"][s], "original KEEP action binding")
            need(kv[s] == kg[s]-kf[s] and action_value(w, s, ka[s], kv, work) == kv[s], "all original KEEP Bellman/G-C equations")
            need(len(v["candidate_q_words"][s]) == 3, "old three-row readout trace")
            scores[1:4] = [reader.word_from_hex(x) for x in v["candidate_q_words"][s]]
            need(reader.first_index_argmax(scores, mask) == ca[s] and ca[s] in w["covers"][s], "actual stored current action binding")
            work["current_argmax_reused_rows"] += 1
            need(cv[s] == cg[s]-cf[s] and action_value(w, s, ca[s], cv, work) == cv[s], "all current exact Bellman/G-C equations")
            need(cv[s] <= floor[s] <= w["u"][s], "current-to-oracle floor ordering")
            if s in M and witness[s] in (1, 2, 3):
                need(all(c in M for pr, c, fee in w["edges"][s][witness[s]-1] if pr > 0), "every positive witness edge closes inside M")
            values = {a: action_value(w, s, a, floor, work) for a in w["covers"][s]}
            choices = [a for a in w["covers"][s] if values[a] >= floor[s]]
            need(witness[s] in choices, "every prescribed witness exactly meets L before any solver")
            if s in M:
                need(choices == [witness[s]] and values[witness[s]] == w["u"][s], "M has its unique oracle-safe action")
            safe.append(choices)
            work["witness_floor_equations_verified"] += 1
            if s not in M:
                continue  # Deliberate root-only ablation: no outside-M score constraint.
            a = witness[s]
            am, ae = geometry.form(w, s, a, q0)
            for b in w["covers"][s]:
                if b in choices:
                    continue
                bm, be = geometry.form(w, s, b, q0)
                co = [F()] * 147
                h = geometry.h_exact(w, s)
                if a in (1, 2, 3):
                    co[(a-1)*49:a*49] = h
                if b in (1, 2, 3):
                    co[(b-1)*49:b*49] = [-x for x in h]
                co, rhs = tuple(co), bm-am+ae+be+MARGIN
                key = co, rhs
                if key not in dedup:
                    dedup[key] = len(rows)
                    rows.append({"a": co, "inner": rhs})
                memberships.append({"world": w["id"], "state": s, "witness": a, "unsafe": b,
                    "row": dedup[key], "in_mandatory_region": s in M})
        w.update(M=states, current_actions=ca, current_values=cv, current_gross=cg, current_fees=cf,
                 floor=floor, witness=witness, safe=safe,
                 keep_actions=ka, keep_values=kv, keep_gross=kg, keep_fees=kf)
        proof_worlds.append({"world": w["id"], "mandatory": states, "root": w["g"]["initial"],
            "root_in_M": True, "positive_edges_closed": True,
            "floor": [packed(x) for x in floor], "witness": witness, "safe": safe,
            "root_current_value": packed(cv[w["g"]["initial"]]), "root_target_U": packed(w["u"][w["g"]["initial"]])})
    need(closure_sets == closure_receipt["forced_state_sets"] and sum(len(w["M"]) for w in worlds) == 134,
         "same previously certified complete M134, no state reselection")
    constraints = {"variable": "stored_q_minus_original_cce6_q", "original_radius_squared": packed(radius),
        "margin": packed(MARGIN), "solver_guard": packed(GUARD),
        "rows": [{"a": [packed(x) for x in r["a"]], "inner": packed(r["inner"])} for r in rows],
        "memberships": memberships}
    need(len(memberships) == 190 and all(m["in_mandatory_region"] for m in memberships), "same complete 190 M action comparisons")
    witness_proof = {"scope": "original16_root_only_M134_no_required_external_floor", "worlds": proof_worlds,
        "outside_M_floor_is_reference_only": True, "all_state_nondecrease_is_required": False,
        "closure_sets": closure_sets, "all_witnesses_exactly_floor_safe": True,
        "all_roots_in_M": True, "no_optimal_tie_boundary": True}
    work["unique_INNER_rows"], work["INNER_memberships"] = len(rows), len(memberships)
    return {"geometry": geometry, "reader": reader, "anchor": anchor, "current": current,
            "q0": q0, "radius": radius, "worlds": worlds, "rows": rows,
            "constraints": constraints, "witness_proof": witness_proof}


def produce(p, data, out, budget, work):
    need("production_receipt" not in p, "one producer before any receipt binding")
    import numpy as np
    import scipy
    from scipy.optimize import minimize
    need(np.__version__ == "2.3.5" and scipy.__version__ == "1.17.0", "fixed numerical proposal libraries")
    rows = data["rows"]
    cpin = save(out/"CONSTRAINTS_PRIVATE.json.gz", gzip.compress(canonical(data["constraints"]), mtime=0), True)
    fpin = save(out/"M134_CLOSURE_REFERENCE_PRIVATE.json.gz", gzip.compress(canonical(data["witness_proof"]), mtime=0), True)
    need(not any(not any(r["a"]) and r["inner"] > 0 for r in rows), "contradictory zero row; no alternative witness or retry")
    def up(v):
        x = float(v)
        return math.nextafter(x, math.inf) if exact(x) < v else x
    A = np.asarray([[float(x) for x in r["a"]] for r in rows], dtype=np.float64)
    b = np.asarray([up(r["inner"]+GUARD) for r in rows], dtype=np.float64)
    need(np.isfinite(A).all() and np.isfinite(b).all(), "finite proposal system")
    need(all(exact(float(x)) == y for ar, r in zip(A, rows) for x, y in zip(ar, r["a"])), "exact coefficient casting")
    apin = save(out/"A.f64le", A.astype("<f8").tobytes(), True)
    bpin = save(out/"B_SOLVER.f64le", b.astype("<f8").tobytes(), True)
    print(json.dumps({"phase": "ALL8688_WITNESSES_AND_M134_VERIFIED_BEFORE_ONE_SOLVER", "rows": len(rows),
                      "memberships": len(data["constraints"]["memberships"]), "cost": budget.spent()}), flush=True)
    def objective(x):
        budget.check(); work["objective_calls"] += 1
        return 0.5*float(x @ x)
    def jac(x):
        budget.check(); work["objective_jacobian_calls"] += 1
        return x
    def constraint(x):
        budget.check(); work["constraint_calls"] += 1
        return A @ x-b
    def constraint_jac(x):
        budget.check(); work["constraint_jacobian_calls"] += 1
        return A
    def callback(x):
        budget.check(); work["solver_callbacks"] += 1
    work["solver_calls"] += 1
    r = minimize(objective, np.zeros(147, dtype=np.float64), jac=jac,
        constraints=[{"type": "ineq", "fun": constraint, "jac": constraint_jac}],
        method="SLSQP", callback=callback, options={"maxiter": 64, "ftol": 1e-12, "disp": False})
    x, lam = np.asarray(r.x, dtype=np.float64), np.asarray(getattr(r, "multipliers", []), dtype=np.float64)
    save(out/"SOLVER_X.f64le", x.astype("<f8").tobytes(), True)
    save(out/"SOLVER_LAMBDA.f64le", lam.astype("<f8").tobytes(), True)
    finite = bool(np.isfinite(x).all() and np.isfinite(lam).all())
    sp = save(out/"SOLVER_PROPOSAL_PRIVATE.json", {"success": bool(r.success), "status": int(r.status),
        "message": str(r.message), "iterations": int(r.nit), "finite": finite,
        "x": [float(v) for v in x] if finite else None, "lambda": [float(v) for v in lam] if finite else None})
    budget.check()
    need(r.success and finite and len(x) == 147, "one fixed solver failed; no retargeting, retry or validation")
    q = [float(float(base)+float(change)) for base, change in zip(data["q0"], x)]
    need(all(math.isfinite(v) for v in q), "finite stored candidate")
    candidate = copy.deepcopy(data["current"])
    for a in range(3):
        candidate["network"]["w2"][a] = q[a*49:a*49+48]
        candidate["network"]["b2"][a] = q[a*49+48]
    cp = save(out/"CANDIDATE_PRIVATE.MODEL.json", candidate)
    need([word(v) for v in head(json.loads(read(cp)))[:147]] == [word(v) for v in q], "stored proposal all147 word readback")
    return {"status": "ONE_FIXED_QP_PROPOSAL_REQUIRES_EXACT_VALIDATION", "method_sha256": method_sha(p),
        "candidate": cp, "constraints": cpin, "floor_proof": fpin, "A": apin, "b_solver": bpin,
        "solver_proposal": sp, "objective_center": ANCHOR, "reference_parent": CURRENT,
        "neural_optimizer_training": False,
        "software": {"python": sys.version, "numpy": np.__version__, "scipy": scipy.__version__,
                     "numpy_extension": pin(np._core._multiarray_umath.__file__)}}


def validate(p, data, out, budget, work):
    proposal = json.loads(read(p["production_receipt"]))
    need(proposal["status"] == "ONE_FIXED_QP_PROPOSAL_REQUIRES_EXACT_VALIDATION" and
         proposal["method_sha256"] == method_sha(p), "same complete one-shot producer method")
    need(gzip.decompress(read(proposal["constraints"])) == canonical(data["constraints"]), "all rebuilt exact constraints match producer")
    need(gzip.decompress(read(proposal["floor_proof"])) == canonical(data["witness_proof"]), "all rebuilt M134/witness/floor proof matches")
    raw = read(proposal["candidate"])
    model = json.loads(raw)
    q, original_all = head(model), head(data["anchor"])
    need(protected(model) == protected(data["anchor"]) == protected(data["current"]) and
         [word(x) for x in q[147:]] == [word(x) for x in original_all[147:]], "complete typed/B49 protection")
    delta = [exact(v)-base for v, base in zip(q[:147], data["q0"])]
    d2 = sum((v*v for v in delta), F())
    slacks = []
    for i, row in enumerate(data["rows"]):
        if i % 128 == 0:
            budget.check()
        slacks.append(sum((a*x for a, x in zip(row["a"], delta) if a and x), F())-row["inner"])
    work["exact_stored_INNER_checks"] = len(slacks)
    gates = {"exact_original_distance_squared": packed(d2), "original_radius_squared": packed(data["radius"]),
        "radius_squared_ratio": float(d2/data["radius"]), "inside_original_ball": d2 <= data["radius"],
        "negative_INNER_rows": sum(x < 0 for x in slacks), "minimum_INNER_slack": packed(min(slacks)),
        "protected_tree_and_B49": True,
        "changed_Q_words_vs_anchor": sum(word(a) != word(b) for a, b in zip(q[:147], original_all[:147])),
        "changed_Q_words_vs_current": sum(word(a) != word(b) for a, b in zip(q[:147], head(data["current"])[:147]))}
    save(out/"STORED_GATES.json", gates)
    stored_proposal = json.loads(read(proposal["solver_proposal"]))
    lambdas = stored_proposal["lambda"]
    dual = {"status": "UNAVAILABLE_NONNEGATIVE_COMPLETE_MULTIPLIERS_REQUIRED"}
    if len(lambdas) == len(data["rows"]) and all(math.isfinite(v) and v >= 0 for v in lambdas):
        g, beta = [F()]*147, F()
        for i, (row, val) in enumerate(zip(data["rows"], lambdas)):
            if i % 128 == 0:
                budget.check()
            lam = exact(val)
            if not lam:
                continue
            beta += row["inner"]*lam
            for j, coef in enumerate(row["a"]):
                if coef:
                    g[j] += coef*lam
        D = beta-sum((v*v for v in g), F())/2
        if gates["negative_INNER_rows"] == 0:
            need(d2/2 >= D, "exact weak duality for feasible original-centered INNER point")
        dual = {"status": "EXACT_WEAK_DUAL_CHECKED", "P": packed(d2/2), "D": packed(D),
                "gap": packed(d2/2-D) if gates["negative_INNER_rows"] == 0 else None,
                "candidate_P_minus_D_is_gap": gates["negative_INNER_rows"] == 0,
                "conservative_INNER_ball_intersection_excluded": D > data["radius"]/2,
                "scope": "one conservative INNER minimum-original-norm branch only; failure cannot exclude all actual safe parameters or root optimum"}
    save(out/"INNER_WEAK_DUAL.json", dual)
    need(gates["inside_original_ball"] and gates["negative_INNER_rows"] == 0, "exact original ball/INNER failure; no RN or DP retry")
    reader, qwords = data["reader"], [word(v) for v in q[:147]]
    summaries = []
    with (out/"RN_PROGRESS_PRIVATE.bin").open("xb") as stream:
        for w in data["worlds"]:
            actions, scores_kept = [], []
            for s in range(w["n"]):
                if s % 128 == 0:
                    stream.flush(); budget.check()
                scores = [word(x) for x in w["scores"][s]]
                hwords = [word(x) for x in w["h"][s]]
                newwords = []
                for a in range(3):
                    v = reader.full_row_score(qwords[a*49:(a+1)*49], hwords, work["candidate_Q_RN"])
                    scores[a+1] = v
                    newwords.append(v)
                mask = sum(int(x) << a for a, x in enumerate(w["g"]["masks"][s]))
                a = reader.first_index_argmax(scores, mask)
                actions.append(a); scores_kept.append([format(v, "016x") for v in newwords])
                stream.write(struct.pack("<4Q", *newwords, a))
                need(a in w["covers"][s], "actual RN action belongs to fixed-B cover")
                if s in w["M"]:
                    need(a in w["safe"][s], "M actual RN policy selects its unique oracle-safe action")
                    need(a == w["best"][s][0], "actual unique optimal action throughout M")
                work["candidate_argmax_state_rows"] += 1
            value, gross, fees = [[F()]*w["n"] for _ in range(3)]
            for i, s in enumerate(reversed(w["g"]["order"])):
                if i % 128 == 0:
                    budget.check()
                a = actions[s]
                if a in TERMINAL:
                    value[s] = gross[s] = exact(w["g"]["terminal"][s][a])
                else:
                    for prob, c, fee in w["edges"][s][a-1]:
                        value[s] += prob*(value[c]-fee)
                        gross[s] += prob*gross[c]
                        fees[s] += prob*(fees[c]+fee)
                        work["new_policy_DP_edge_terms"] += 1
                need(value[s] == gross[s]-fees[s], "actual exact net=gross-fees")
                work["new_policy_DP_state_equations"] += 1
            work["new_policy_DP_solves"] += 1
            failures = [s for s in range(w["n"]) if value[s] > w["u"][s] or
                        (s in w["M"] and value[s] < w["floor"][s])]
            not_optimal = [s for s in w["M"] if value[s] != w["u"][s]]
            root = w["g"]["initial"]
            gain = [x-y for x, y in zip(value, w["current_values"])]
            keep_gain = [x-y for x, y in zip(value, w["keep_values"])]
            negative_current = [s for s, v in enumerate(gain) if v < 0]
            negative_keep = [s for s, v in enumerate(keep_gain) if v < 0]
            result = {"world": w["id"], "states": w["n"], "root": root,
                "root_value": packed(value[root]), "root_U": packed(w["u"][root]),
                "root_equals_U_exactly": value[root] == w["u"][root],
                "root_gain_vs_current": packed(gain[root]), "root_gain_vs_current_f64": float(gain[root]),
                "root_gross": packed(gross[root]), "root_fees": packed(fees[root]),
                "floor_or_upper_failures": failures, "M_not_exactly_U": not_optimal,
                "negative_states_vs_current": sum(v < 0 for v in gain), "positive_states_vs_current": sum(v > 0 for v in gain),
                "action_changes_vs_current": sum(a != b for a, b in zip(actions, w["current_actions"])),
                "root_gain_vs_KEEP": packed(keep_gain[root]), "root_gain_vs_KEEP_f64": float(keep_gain[root]),
                "negative_states_vs_KEEP": len(negative_keep),
                "positive_states_vs_KEEP": sum(v > 0 for v in keep_gain),
                "negative_state_ids_vs_current": negative_current, "negative_state_ids_vs_KEEP": negative_keep,
                "minimum_state_gain_vs_current": packed(min(gain)), "minimum_state_gain_vs_KEEP": packed(min(keep_gain)),
                "outside_M_negative_vs_current": sum(s not in w["M"] for s in negative_current),
                "outside_M_negative_vs_KEEP": sum(s not in w["M"] for s in negative_keep),
                "outside_M_safety_required": False,
                "action_changes_vs_KEEP": sum(a != b for a, b in zip(actions, w["keep_actions"]))}
            save(out/(w["id"]+".VALUES_PRIVATE.json.gz"), gzip.compress(canonical({
                "candidate_q_words": scores_kept, "candidate_actions": actions,
                "value": [packed(x) for x in value], "gross": [packed(x) for x in gross],
                "fees": [packed(x) for x in fees], "floor": [packed(x) for x in w["floor"]],
                "M": w["M"], "safe": w["safe"], "witness": w["witness"]}), mtime=0), True)
            save(out/(w["id"]+".RESULT.json"), result)
            summaries.append(result)
            print(json.dumps({"world": w["id"], "root_equals_U": result["root_equals_U_exactly"],
                              "root_gain_vs_current": float(gain[root]), "failures": len(failures)}), flush=True)
    passed = len(summaries) == 16 and all(r["root_equals_U_exactly"] and not r["floor_or_upper_failures"]
               and not r["M_not_exactly_U"] for r in summaries)
    return {"status": "PASS_ALL16_ROOT_U_EXACT_NO_OFFPATH_SAFETY_CLAIM" if passed else "REJECTED_EXACT_ROOT_ENDPOINT_NO_MODEL_ADOPTION",
        "method_sha256": method_sha(p), "candidate": proposal["candidate"], "source_anchor": ANCHOR,
        "reference_parent": CURRENT, "stored_gates": gates, "weak_dual": dual, "worlds": summaries,
        "root_global_optimality_domain": "only these fixed16 development DAGs, fixed H/B, original Q147 sphere",
        "fresh128_read": False, "other_GPI_candidate_read": False, "live_adoption": False,
        "all_state_floor_preserved_vs_current": all(r["negative_states_vs_current"] == 0 for r in summaries),
        "all_state_floor_preserved_vs_KEEP": all(r["negative_states_vs_KEEP"] == 0 for r in summaries),
        "all_state_safety_required": False, "automatic_adoption_authority": False}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("produce", "validate"))
    ap.add_argument("--protocol", required=True)
    ap.add_argument("--protocol-sha256", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    raw = Path(args.protocol).read_bytes()
    need(sha(raw) == args.protocol_sha256, "whole frozen stage protocol")
    p = json.loads(raw)
    need(p["schema"] == "hepta-root-closure-only-original16-v1", "fixed method schema")
    need(p["review_status"] == "APPROVED_FIXED_METHOD" and pin(__file__) == p["source"], "reviewed actual source")
    need(p["reference_parent"] == CURRENT and p["model_sha256"] == ANCHOR and p["M_count"] == 134, "fixed independent arm")
    out = Path(args.output)
    need(str(out.absolute()) == p["execution_paths"][args.mode]["child_output"], "one fixed stage output identity")
    out.mkdir(parents=True, exist_ok=False)
    budget = Budget(p["budgets"][args.mode])
    work = {"stored_oracle_state_equations_checked": 0, "stored_oracle_edge_terms_checked": 0,
        "current_argmax_reused_rows": 0, "exact_action_equations": 0, "exact_action_edge_terms": 0,
        "witness_floor_equations_verified": 0, "unique_INNER_rows": 0, "INNER_memberships": 0,
        "solver_calls": 0, "objective_calls": 0, "objective_jacobian_calls": 0, "constraint_calls": 0,
        "constraint_jacobian_calls": 0, "solver_callbacks": 0, "exact_stored_INNER_checks": 0,
        "candidate_Q_RN": {}, "candidate_argmax_state_rows": 0, "new_policy_DP_solves": 0,
        "new_policy_DP_state_equations": 0, "new_policy_DP_edge_terms": 0,
        "new_hidden_forwards": 0, "old_current_RN_recomputations": 0, "neural_backpropagations": 0,
        "neural_optimizer_training_steps": 0, "new_worlds": 0, "live_model_mutations": 0}
    save(out/"CLAIM.json", {"mode": args.mode, "method_sha256": method_sha(p), "protocol_sha256": args.protocol_sha256,
        "source": p["source"], "one_stage_execution_no_resume_or_replacement": True})
    def timeout(signum, frame):
        raise TimeoutError("fixed stage CPU/wall budget; no automatic replay")
    signal.signal(signal.SIGALRM, timeout)
    signal.signal(signal.SIGXCPU, timeout)
    cap = p["budgets"][args.mode]["cpu_seconds"]
    need(type(cap) is int and cap == (10 if args.mode == "produce" else 30), "fixed stage CPU cap")
    resource.setrlimit(resource.RLIMIT_CPU, (cap-1, cap))
    signal.setitimer(signal.ITIMER_REAL, p["budgets"][args.mode]["wall_seconds"])
    try:
        for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
            need(os.environ.get(key) == "1", "single-thread proposal/validation profile")
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        data = admit_and_build(p, budget, work)
        result = produce(p, data, out, budget, work) if args.mode == "produce" else validate(p, data, out, budget, work)
        budget.check()
        result.update(work=work, source=p["source"], protocol_sha256=args.protocol_sha256, cost_before_final_write=budget.spent())
        save(out/"RESULT.json", result)
        budget.check()
        print(json.dumps({"mode": args.mode, "status": result["status"], "cost": budget.spent()}), flush=True)
    except BaseException as error:
        signal.setitimer(signal.ITIMER_REAL, 0)
        save(out/"FAILURE.json", {"status": "FAILED_OR_INCOMPLETE_NO_RETRY_CURRENT_UNCHANGED", "type": type(error).__name__,
            "message": str(error), "mode": args.mode, "work": work, "cost": budget.spent(),
            "any_result_file_is_not_an_acceptance_if_this_failure_exists": True})
        raise
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        save(out/"COMPLETE_COST.json", budget.spent())


if __name__ == "__main__":
    main()
