"""One explicitly new RECOVERY implementation of the already frozen dev branch.

The old full16 source and candidate were lost with the transient container.
This file must never be attributed to that old run.  A recovered candidate is
the old artifact only if its complete byte SHA256 matches the recorded pin.
No entropy, hyperparameter selection, branch reselection or automatic retry.
"""
import argparse
import copy
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import platform
import resource
import struct
import sys
import time
import zipfile
from fractions import Fraction as F


def need(value, text):
    if not value:
        raise ValueError(text)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(path):
    raw = Path(path).read_bytes()
    return {"path": str(path), "bytes": len(raw), "sha256": sha(raw)}


def dump(path, data):
    raw = canonical(data)
    with Path(path).open("xb") as out:
        out.write(raw)
        out.flush()
        os.fsync(out.fileno())
    return {"path": str(path), "bytes": len(raw), "sha256": sha(raw)}


def f64(value):
    need(type(value) in (int, float) and math.isfinite(value), "finite numeric input")
    return F.from_float(float(value))


def frac(value):
    return {"numerator_hex": format(value.numerator, "x"),
            "denominator_hex": format(value.denominator, "x")}


def unfrac(value):
    return F(int(value["numerator_hex"], 16), int(value["denominator_hex"], 16))


def word(value):
    return struct.unpack("<Q", struct.pack("<d", float(value)))[0]


def number(value):
    return struct.unpack("<d", struct.pack("<Q", value))[0]


def typed(value):
    if type(value) is float:
        return ["f64", format(word(value), "016x")]
    if type(value) is list:
        return ["list", [typed(v) for v in value]]
    if type(value) is dict:
        return ["dict", [[k, typed(value[k])] for k in sorted(value)]]
    need(value is None or type(value) in (int, str, bool), "closed typed model tree")
    return [type(value).__name__, value]


def protected(value):
    result = copy.deepcopy(value)
    for j in range(3):
        result["network"]["w2"][j] = None
        result["network"]["b2"][j] = None
    return sha(canonical(typed(result)))


def heads(model):
    net = model["network"]
    need(len(net["w2"]) == len(net["b2"]) == 4, "four original heads")
    result = []
    for j in range(4):
        need(len(net["w2"][j]) == 48, "48 hidden coordinates")
        result.extend(float(x) for x in net["w2"][j])
        result.append(float(net["b2"][j]))
    return result


def process_cpu():
    r = resource.getrusage(resource.RUSAGE_SELF)
    return r.ru_utime + r.ru_stime


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--protocol", required=True)
    args.add_argument("--protocol-sha256", required=True)
    args.add_argument("--output", required=True)
    args = args.parse_args()
    raw_protocol = Path(args.protocol).read_bytes()
    need(sha(raw_protocol) == args.protocol_sha256, "complete frozen recovery protocol")
    protocol = json.loads(raw_protocol)
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    start_cpu = process_cpu()
    work = {"solver_calls": 0, "objective": 0, "objective_jacobian": 0,
            "constraint": 0, "constraint_jacobian": 0, "callback": 0,
            "neural_backpropagations": 0, "neural_optimizer_steps": 0,
            "new_worlds": 0, "hidden_forwards": 0, "baseline_rn": {},
            "candidate_rn": {}, "exact_bellman_equations": 0,
            "exact_edge_terms": 0}
    dump(out / "CLAIM.json", {"schema": "hepta-full16-recovery-claim-v1",
         "protocol_sha256": args.protocol_sha256,
         "source": pin(__file__), "start_wall_monotonic": started,
         "old_run_cpu_seconds": 18.398197,
         "classification": "RECOVERY_NOT_NEW_DISCOVERY_NEW_IMPLEMENTATION"})

    def phase(name, **extra):
        print(json.dumps({"phase": name, "cpu": process_cpu()-start_cpu,
                          "wall": time.monotonic()-started, **extra}), flush=True)

    loaded = {}

    def read(spec):
        p = Path(spec["path"])
        raw = p.read_bytes()
        need(len(raw) == spec["bytes"] and sha(raw) == spec["sha256"], "input pin: " + str(p))
        loaded[str(p)] = spec
        return raw

    try:
        need(pin(__file__)["sha256"] == protocol["source"]["sha256"], "new recovery source identity")
        need(protocol["branch"]["seed_state"] == 302 and protocol["branch"]["seed_action"] == 1
             and protocol["branch"]["target_root_floor"] == {"numerator": 1, "denominator": 10000},
             "original meaningful witness; no reselection")
        for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
            need(os.environ.get(name) == "1", "single-thread profile: " + name)
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        import numpy as np
        import scipy
        from scipy.optimize import minimize
        need(np.__version__ == protocol["numpy_version"] and scipy.__version__ == protocol["scipy_version"],
             "fixed recovered software versions")
        profile = {"python": sys.version, "platform": platform.platform(),
                   "python_executable": pin(Path(sys.executable).resolve()),
                   "numpy": np.__version__, "scipy": scipy.__version__,
                   "cpu_affinity": sorted(os.sched_getaffinity(0)),
                   "numpy_extension": pin(np._core._multiarray_umath.__file__)}
        dump(out / "PROFILE.json", profile)
        read(protocol["reader"])
        spec = importlib.util.spec_from_file_location("independent_rn", protocol["reader"]["path"])
        rn = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(rn)
        export = json.loads(read(protocol["export_protocol"]))
        prior = json.loads(read(protocol["selected_policy"]))
        original_dir = Path(protocol["original_dir"])
        records = {v["member"]: v for v in export["files"]}
        model_spec = records["original/08_COMPLETE_MODELS.zip"]
        model_path = original_dir / "08_COMPLETE_MODELS.zip"
        raw_zip = read({"path": str(model_path), "bytes": model_spec["bytes"], "sha256": model_spec["sha256"]})
        import io
        with zipfile.ZipFile(io.BytesIO(raw_zip)) as archive:
            model_raw = archive.read("ORIGINAL_KEEP.MODEL.json")
        need(sha(model_raw) == protocol["parent_model_sha256"], "unablated original fit11 cce6")
        model = json.loads(model_raw)
        need(model["fit"] == 11, "fit11, not fit53")
        all_q = heads(model)
        q0 = all_q[:147]
        q0f = [f64(v) for v in q0]
        q0w = [word(v) for v in q0]
        radius_sq = sum((v*v for v in q0f), F()) / 4
        need(radius_sq < 1, "unit coordinate enclosure used by float envelope")
        u, eta = F(1, 2**53), F(1, 2**1074)
        inflation = (1 + u)**11
        margin, guard = F(1, 2**30), F(1, 2**36)
        worlds = []
        offset = 0
        for name in protocol["archive_order"]:
            rec = records["original/" + name]
            raw = read({"path": str(original_dir / name), "bytes": rec["bytes"], "sha256": rec["sha256"]})
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                binding = json.loads(archive.read("BINDINGS.json"))
                graph = json.loads(archive.read("GRAPH.json"))
                n = len(graph["states"])
                world_id = name[3:-4]
                arrays = {}
                for member in ("ORIGINAL_H.f64le", "ORIGINAL_KEEP_scores.f64le", "ORIGINAL_KEEP_actions.i64le"):
                    value = archive.read(member)
                    need(sha(value) == binding["arrays"][member]["sha256"], "complete original array member")
                    arrays[member] = value
            hw = [list(struct.unpack_from("<49Q", arrays["ORIGINAL_H.f64le"], i*392)) for i in range(n)]
            hf = [[f64(number(v)) for v in row] for row in hw]
            need(all(row[-1] == F(1) and all(abs(v) <= 1 for v in row) for row in hf), "bounded original H49")
            sw = [list(struct.unpack_from("<6Q", arrays["ORIGINAL_KEEP_scores.f64le"], i*48)) for i in range(n)]
            ka = list(struct.unpack("<" + "q"*n, arrays["ORIGINAL_KEEP_actions.i64le"]))
            kv = [unfrac(v) for v in prior["keep_values"][offset:offset+n]]
            need(ka == prior["keep_actions"][offset:offset+n], "original full KEEP action binding")
            need(n == prior["world_state_counts"][len(worlds)], "original state partition")
            masks = [sum(int(v) << a for a, v in enumerate(row)) for row in graph["masks"]]
            need(sorted(graph["order"]) == list(range(n)), "complete topological permutation")
            rank = {s: i for i, s in enumerate(graph["order"])}
            edges = [[[ (f64(p), child, f64(fee)) for p, child, fee in action]
                      for action in row] for row in graph["edges"]]
            terminal = [[f64(v) for v in row] for row in graph["terminal"]]
            for s, row in enumerate(edges):
                for action in row:
                    for p, child, fee in action:
                        need(p >= 0 and fee >= 0 and rank[s] < rank[child], "nonnegative fixed DAG")
            world = {"id": world_id, "archive": {"bytes": len(raw), "sha256": sha(raw)},
                     "n": n, "graph": graph, "hw": hw, "hf": hf,
                     "sw": sw, "ka": ka, "kv": kv, "masks": masks,
                     "edges": edges, "terminal": terminal}
            worlds.append(world)
            offset += n
        need(offset == 8688 and len(worlds) == 16, "entire original 16 dev set")
        phase("original_inputs_bound", states=offset)

        def action_value(w, s, a, values):
            work["exact_bellman_equations"] += 1
            if a in (0, 4, 5):
                return w["terminal"][s][a]
            work["exact_edge_terms"] += len(w["edges"][s][a-1])
            return sum((p * (values[c] - fee) for p, c, fee in w["edges"][s][a-1]), F())

        def evaluate(w, policy):
            values, gross, costs = [[F()] * w["n"] for _ in range(3)]
            for s in reversed(w["graph"]["order"]):
                a = policy[s]
                need(w["masks"][s] & (1 << a), "legal full policy")
                values[s] = action_value(w, s, a, values)
                if a in (0, 4, 5):
                    gross[s] = w["terminal"][s][a]
                else:
                    gross[s] = sum((p*gross[c] for p, c, fee in w["edges"][s][a-1]), F())
                    costs[s] = sum((p*(costs[c]+fee) for p, c, fee in w["edges"][s][a-1]), F())
                need(values[s] == gross[s] - costs[s], "exact gross minus fees")
            return values, gross, costs

        target = next(w for w in worlds if w["id"] == "IID_003")
        for w in worlds:
            before, gross, costs = evaluate(w, w["ka"])
            need(before == w["kv"], "all original KEEP Bellman equations")
            w["kg"], w["kc"] = gross, costs
            w["witness"] = w["ka"].copy()
            w["z"] = [F()] * w["n"]
        target["witness"][302] = 1
        seed_values, _, _ = evaluate(target, target["witness"])
        gain = [a-b for a, b in zip(seed_values, target["kv"])]
        root = target["graph"]["initial"]
        need(all(v >= 0 for v in gain), "old abstract single-state witness remains safe")
        need(gain[root] == unfrac(protocol["branch"]["seed_root_gain"]), "old frozen meaningful seed gain")
        tau = F(1, 10000) / gain[root]
        target["z"] = [tau*v for v in gain]
        need(target["z"][root] == F(1, 10000), "old positive root floor")
        phase("original_frozen_z_restored", tau=frac(tau))

        rows, memberships, by_row = [], [], {}
        for w in worlds:
            w["floor"] = [a+b for a, b in zip(w["kv"], w["z"])]
            w["safe"] = []
            w["covers"] = []
            for s in range(w["n"]):
                fixed = max((a for a in (0, 4, 5) if w["masks"][s] & (1 << a)),
                            key=lambda a: (f64(number(w["sw"][s][a])), -a))
                cover = sorted([fixed] + [a for a in (1, 2, 3) if w["masks"][s] & (1 << a)])
                safe = [a for a in cover if action_value(w, s, a, w["floor"]) >= w["floor"][s]]
                witness = w["witness"][s]
                need(witness in safe, "frozen witness must meet full-state floor")
                w["covers"].append(cover)
                w["safe"].append(safe)

                def form(a):
                    co = [F()] * 147
                    if a in (1, 2, 3):
                        begin = (a-1)*49
                        co[begin:begin+49] = w["hf"][s]
                        mu = sum((x*y for x, y in zip(w["hf"][s], q0f[begin:begin+49])), F())
                        bound = sum((abs(h)*(abs(q)+1) for h, q in zip(w["hf"][s], q0f[begin:begin+49])), F())
                        error = (inflation-1)*bound + 49*eta*inflation
                        return co, mu, error
                    return co, f64(number(w["sw"][s][a])), F()

                wa, wm, we = form(witness)
                for bad in cover:
                    if bad in safe:
                        continue
                    ba, bm, be = form(bad)
                    coefficients = tuple(x-y for x, y in zip(wa, ba))
                    inner = bm-wm+we+be+margin
                    outer = bm-wm-we-be
                    key = (coefficients, inner)
                    if key not in by_row:
                        by_row[key] = len(rows)
                        rows.append({"a": coefficients, "inner": inner, "outer": outer})
                    idx = by_row[key]
                    memberships.append({"world": w["id"], "state": s, "witness": witness,
                                        "unsafe": bad, "row": idx})
        need(len(rows) == protocol["expected_unique_constraints"]
             and len(memberships) == protocol["expected_comparisons"], "same frozen branch row counts")
        constraint_file = dump(out / "CONSTRAINTS_PRIVATE.json", {
            "rows": [{"a": [frac(x) for x in r["a"]], "inner": frac(r["inner"]),
                      "outer": frac(r["outer"])} for r in rows],
            "memberships": memberships, "margin": frac(margin), "solver_guard": frac(guard),
            "radius_squared": frac(radius_sq), "row_order": "first occurrence in original archive/state/action order"})
        phase("constraints_frozen_before_one_solver", unique=len(rows), comparisons=len(memberships),
              constraints_sha256=constraint_file["sha256"])

        def up(value):
            x = float(value)
            return float(np.nextafter(x, math.inf)) if f64(x) < value else x

        A = np.asarray([[float(x) for x in r["a"]] for r in rows], dtype=np.float64)
        b = np.asarray([up(r["inner"]+guard) for r in rows], dtype=np.float64)

        def objective(x):
            work["objective"] += 1
            return 0.5*float(np.dot(x, x))

        def jacobian(x):
            work["objective_jacobian"] += 1
            return x

        def constraint(x):
            work["constraint"] += 1
            return A @ x - b

        def constraint_jacobian(x):
            work["constraint_jacobian"] += 1
            return A

        def callback(x):
            work["callback"] += 1

        work["solver_calls"] += 1
        result = minimize(objective, np.zeros(147, dtype=np.float64), jac=jacobian,
                          constraints=[{"type": "ineq", "fun": constraint, "jac": constraint_jacobian}],
                          method="SLSQP", callback=callback,
                          options={"maxiter": 256, "ftol": 1e-12, "disp": False})
        proposal = [float(x) for x in result.x]
        dump(out / "SOLVER_PROPOSAL_PRIVATE.json", {
            "x": proposal, "success": bool(result.success), "status": int(result.status),
            "message": str(result.message), "iterations": int(result.nit),
            "multipliers": [float(x) for x in getattr(result, "multipliers", [])],
            "work_after_solver": work.copy()})
        need(result.success, "single solver failed; no retry or fallback")
        stored_q = [float(x+y) for x, y in zip(q0, proposal)]
        delta = [f64(x)-y for x, y in zip(stored_q, q0f)]
        norm_sq = sum((x*x for x in delta), F())
        slacks = [sum((a*d for a, d in zip(r["a"], delta)), F())-r["inner"] for r in rows]
        need(norm_sq <= radius_sq and min(slacks) >= 0, "stored candidate in exact sphere and all INNER rows")
        candidate = copy.deepcopy(model)
        for j in range(3):
            candidate["network"]["w2"][j] = stored_q[j*49:j*49+48]
            candidate["network"]["b2"][j] = stored_q[j*49+48]
        need(protected(candidate) == protected(model) and heads(candidate)[147:] == all_q[147:],
             "complete non-Q typed tree and B49 unchanged")
        candidate_pin = dump(out / "CANDIDATE_PRIVATE.MODEL.json", candidate)
        old_byte_match = candidate_pin["sha256"] == protocol["old_candidate_sha256"]
        phase("single_solver_candidate_sealed", candidate_sha256=candidate_pin["sha256"],
              matches_old_complete_bytes=old_byte_match, norm_squared_ratio=float(norm_sq/radius_sq),
              min_exact_inner_slack=float(min(slacks)), solver_work=work.copy())

        candidate_words = [word(x) for x in stored_q]
        world_summary, value_private = [], []
        for w in worlds:
            actions, qwords = [], []
            for s in range(w["n"]):
                scores = w["sw"][s].copy()
                out_q = []
                for a in range(3):
                    before_word = rn.full_row_score(q0w[a*49:(a+1)*49], w["hw"][s], work["baseline_rn"])
                    need(before_word == scores[a+1], "baseline Q/source49 RN word parity")
                    after_word = rn.full_row_score(candidate_words[a*49:(a+1)*49], w["hw"][s], work["candidate_rn"])
                    scores[a+1] = after_word
                    out_q.append(format(after_word, "016x"))
                need(rn.first_index_argmax(w["sw"][s], w["masks"][s]) == w["ka"][s], "baseline first-index argmax")
                action = rn.first_index_argmax(scores, w["masks"][s])
                need(action in w["safe"][s], "actual RN candidate action in proved safe set")
                actions.append(action)
                qwords.append(out_q)
            values, gross, costs = evaluate(w, actions)
            need(all(v >= floor for v, floor in zip(values, w["floor"])), "all exact stored-policy floors")
            differences = [a-b for a, b in zip(values, w["kv"])]
            root = w["graph"]["initial"]
            summary = {"id": w["id"], "states": w["n"], "root": root,
                       "root_gain": frac(differences[root]), "root_gain_f64": float(differences[root]),
                       "negative_states": sum(v < 0 for v in differences),
                       "positive_states": sum(v > 0 for v in differences),
                       "action_changes": sum(a != b for a, b in zip(actions, w["ka"])),
                       "root_keep_gross": frac(w["kg"][root]), "root_keep_fees": frac(w["kc"][root]),
                       "root_candidate_gross": frac(gross[root]), "root_candidate_fees": frac(costs[root])}
            if w["id"] == "IID_003":
                s = 302
                summary["state302"] = {"before_action": w["ka"][s], "after_action": actions[s],
                    "before_gross": frac(w["kg"][s]), "before_fees": frac(w["kc"][s]),
                    "after_gross": frac(gross[s]), "after_fees": frac(costs[s]),
                    "gain": frac(differences[s])}
            world_summary.append(summary)
            value_private.append({"id": w["id"], "archive": w["archive"],
                 "candidate_q_words": qwords, "keep_actions": w["ka"], "candidate_actions": actions,
                 "safe_actions": w["safe"], "fixed_b_covers": w["covers"], "witness": w["witness"],
                 "z": [frac(x) for x in w["z"]], "floor": [frac(x) for x in w["floor"]],
                 "keep_values": [frac(x) for x in w["kv"]], "candidate_values": [frac(x) for x in values],
                 "keep_gross": [frac(x) for x in w["kg"]], "keep_fees": [frac(x) for x in w["kc"]],
                 "candidate_gross": [frac(x) for x in gross], "candidate_fees": [frac(x) for x in costs]})
            phase("world_verified", **summary)
        values_pin = dump(out / "VALUES_PRIVATE.json", {"worlds": value_private})
        for path, spec in loaded.items():
            need(pin(path)["sha256"] == spec["sha256"], "postrun immutable input " + path)
        report = {"schema": "hepta-full16-single-recovery-result-v1",
            "status": "BYTE_EXACT_CANDIDATE_RESTORED" if old_byte_match else "NEW_ARTIFACT_SAME_BRANCH_FULL16_PASS_NOT_OLD_BYTES",
            "old_candidate_sha256": protocol["old_candidate_sha256"], "candidate": candidate_pin,
            "source": pin(__file__), "protocol": pin(args.protocol),
            "original_source_recovered": False, "same_frozen_mathematical_branch": True,
            "old_run_cpu_seconds_not_reused": 18.398197,
            "constraints": constraint_file, "values": values_pin,
            "exact_edit_squared": frac(norm_sq), "exact_radius_squared": frac(radius_sq),
            "norm_squared_ratio": float(norm_sq/radius_sq), "minimum_inner_slack": frac(min(slacks)),
            "solver_iterations": int(result.nit), "work": work,
            "changed_q_words": sum(a != b for a, b in zip(q0w, candidate_words)),
            "worlds": world_summary,
            "positive_root_worlds": sum(unfrac(v["root_gain"]) > 0 for v in world_summary),
            "negative_root_worlds": sum(unfrac(v["root_gain"]) < 0 for v in world_summary),
            "positive_states": sum(v["positive_states"] for v in world_summary),
            "negative_states": sum(v["negative_states"] for v in world_summary),
            "action_changes": sum(v["action_changes"] for v in world_summary),
            "dev_only_adaptive_after_prior_counterexamples": True,
            "fresh_validation": False, "neural_training": False,
            "inner_cpu_seconds": process_cpu()-start_cpu,
            "inner_wall_seconds": time.monotonic()-started}
        dump(out / "RESULT.json", report)
        phase("complete", status=report["status"], candidate_sha256=candidate_pin["sha256"],
              negative_states=report["negative_states"], positive_states=report["positive_states"],
              action_changes=report["action_changes"])
    except BaseException as exc:
        dump(out / "FAILURE.json", {"status": "FAILED_RECOVERY_NO_AUTOMATIC_RETRY",
             "type": type(exc).__name__, "message": str(exc), "work": work,
             "cpu": process_cpu()-start_cpu, "wall": time.monotonic()-started})
        raise


if __name__ == "__main__":
    main()
