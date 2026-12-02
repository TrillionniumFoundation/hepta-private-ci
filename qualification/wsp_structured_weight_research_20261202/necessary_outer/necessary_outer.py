"""Necessary Q147 halfspaces for two distinct fixed-graph optimum claims.

This consumes stored original H/B and a stored exact oracle. It verifies oracle
equations but never solves a policy DP or invokes a neural forward. Numerical
dual proposals acquire meaning only through the exact final Cauchy certificate.
"""
import argparse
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
import time
import zipfile


def need(ok, why):
    if not ok:
        raise ValueError(why)


def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sha(b):
    return hashlib.sha256(b).hexdigest()


def pin(path):
    b = Path(path).read_bytes()
    return {"path": str(path), "bytes": len(b), "sha256": sha(b)}


def read(spec):
    b = Path(spec["path"]).read_bytes()
    need(len(b) == spec["bytes"] and sha(b) == spec["sha256"], "whole input pin: " + spec["path"])
    return b


def save(path, x, binary=False):
    b = x if binary else canonical(x) + b"\n"
    with Path(path).open("xb") as f:
        f.write(b)
        f.flush()
        os.fsync(f.fileno())
    return {"path": str(path), "bytes": len(b), "sha256": sha(b)}


def exact(x):
    need(type(x) in (int, float) and math.isfinite(x), "finite original scalar")
    return F.from_float(float(x))


def packed(x):
    return {"numerator_hex": format(x.numerator, "x"), "denominator_hex": format(x.denominator, "x")}


def oracle_number(x):
    return F(int(x["numerator"]), int(x["denominator"]))


class Budget:
    def __init__(self, p):
        self.p, self.start, self.cpu = p, time.monotonic(), time.process_time()

    def spent(self):
        return {"CPU_seconds": time.process_time() - self.cpu,
                "wall_seconds": time.monotonic() - self.start,
                "maxrss_KiB": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}

    def check(self):
        s = self.spent()
        need(s["CPU_seconds"] < self.p["cpu_seconds"] and s["wall_seconds"] < self.p["wall_seconds"],
             "fixed budget exhausted; no automatic restart")


def load_worlds(p, q0, work, budget):
    export = json.loads(read(p["export"]))
    specs = {x["member"]: x for x in export["files"]}
    oracle = json.loads(read(p["oracle"]))
    receipt = json.loads(read(p["oracle_result"]))
    need(receipt["private_oracle"] == {k: p["oracle"][k] for k in ("bytes", "sha256")},
         "stored oracle receipt binding")
    worlds = []
    for wi, name in enumerate(p["archive_order"]):
        rec = specs["original/" + name]
        zpath = Path(p["original_directory"]) / name
        zr = read({"path": str(zpath), "bytes": rec["bytes"], "sha256": rec["sha256"]})
        with zipfile.ZipFile(io.BytesIO(zr)) as z:
            need(len(z.namelist()) == len(set(z.namelist())), "unique original ZIP members")
            files = {n: z.read(n) for n in z.namelist()}
        members = json.loads(files["MEMBER_SHA256.json"])
        need(set(files) == set(members) | {"MEMBER_SHA256.json"}, "complete original member map")
        for n, spec in members.items():
            need({"bytes": len(files[n]), "sha256": sha(files[n])} == spec, "exact original member")
        binding = json.loads(files["BINDINGS.json"])
        need(binding["metadata"]["ORIGINAL/KEEP"]["model_file"]["sha256"] == p["model_sha256"],
             "same cce6 fit11 trunk and B")
        g, o = json.loads(files["GRAPH.json"]), oracle[wi]
        world_id, n = name[3:-4], len(g["states"])
        need(o["world"] == world_id and len(o["fixed_B"]) == n == len(o["fixed_B_argmax"]), "oracle world partition")
        need(sorted(g["order"]) == list(range(n)), "original DAG order")
        rank = {s: i for i, s in enumerate(g["order"])}
        hraw, sraw = files["ORIGINAL_H.f64le"], files["ORIGINAL_KEEP_scores.f64le"]
        need(len(hraw) == 392*n and len(sraw) == 48*n, "all H49 and score6 words")
        h = [struct.unpack_from("<49d", hraw, 392*s) for s in range(n)]
        scores = [struct.unpack_from("<6d", sraw, 48*s) for s in range(n)]
        need(all(row[-1] == 1.0 and all(math.isfinite(x) and abs(x) <= 1 for x in row) for row in h),
             "original bounded H49 domain")
        need(all(math.isfinite(x) for row in scores for x in row), "all finite fixed score words")
        masks, edges, terminal, covers = g["masks"], [], [], []
        keep = struct.unpack("<" + "q"*n, files["ORIGINAL_KEEP_actions.i64le"])
        u = [oracle_number(x) for x in o["fixed_B"]]
        for s in range(n):
            need(len(masks[s]) == 6 and all(type(x) is bool for x in masks[s]) and
                 all(masks[s][a] for a in (0, 4, 5)), "actual legality and fixed terminal availability")
            fixed = min((0, 4, 5), key=lambda a: (-scores[s][a], a))
            covers.append(sorted([fixed] + [a for a in (1, 2, 3) if masks[s][a]]))
            legal = [a for a in range(6) if masks[s][a]]
            need(min(legal, key=lambda a: (-scores[s][a], a)) == keep[s], "bound original first-index policy")
            er = [[(exact(pr), c, exact(fee)) for pr, c, fee in ar] for ar in g["edges"][s]]
            need(len(er) == 3 and all(pr >= 0 and fee >= 0 and type(c) is int and
                 0 <= c < n and rank[s] < rank[c] for ar in er for pr, c, fee in ar), "fixed nonnegative finite DAG")
            edges.append(er)
            terminal.append([exact(x) for x in g["terminal"][s]])
        for s in range(n):
            if s % 128 == 0:
                budget.check()
            values = {}
            for a in covers[s]:
                if a in (0, 4, 5):
                    values[a] = terminal[s][a]
                else:
                    values[a] = sum((pr*(u[c] - fee) for pr, c, fee in edges[s][a-1]), F())
                    work["stored_oracle_edge_terms_checked"] += len(edges[s][a-1])
            need(u[s] == max(values.values()), "stored oracle exact Bellman maximum")
            best = {a for a, v in values.items() if v == u[s]}
            need(len(o["fixed_B_argmax"][s]) == len(best) and set(o["fixed_B_argmax"][s]) == best,
                 "complete exact argmax set; no chosen tie witness")
            work["stored_oracle_state_equations_checked"] += 1
        worlds.append({"id": world_id, "n": n, "g": g, "h": h, "hraw": hraw,
                       "scores": scores, "covers": covers, "edges": edges, "u": u,
                       "best": o["fixed_B_argmax"], "hf": {}, "forms": {}})
    need(len(worlds) == 16 and sum(w["n"] for w in worlds) == 8688, "original 16 dev graphs only")
    return worlds


def root_closure(w):
    pending, seen, forced, ties = [w["g"]["initial"]], set(), [], []
    while pending:
        s = pending.pop()
        if s in seen:
            continue
        seen.add(s)
        best = w["best"][s]
        if len(best) != 1:
            ties.append(s)
            continue
        a = best[0]
        forced.append(s)
        if a in (1, 2, 3):
            pending.extend(c for pr, c, fee in w["edges"][s][a-1] if pr > 0)
    return sorted(forced), sorted(ties), sorted(seen)


def h_exact(w, s):
    if s not in w["hf"]:
        w["hf"][s] = tuple(exact(x) for x in w["h"][s])
    return w["hf"][s]


def form(w, s, a, q0):
    key = (s, a)
    if key not in w["forms"]:
        if a in (0, 4, 5):
            value = exact(w["scores"][s][a]), F()
        else:
            hf = h_exact(w, s)
            q = q0[(a-1)*49:a*49]
            mu = sum((x*y for x, y in zip(hf, q)), F())
            bound = sum((abs(x)*(abs(y)+1) for x, y in zip(hf, q)), F())
            factor = (1 + F(1, 2**53))**11
            value = mu, (factor-1)*bound + 49*F(1, 2**1074)*factor
        w["forms"][key] = value
    return w["forms"][key]


def build_rows(scope, worlds, q0, np, work, budget):
    rows, vectors, sets = [], [], []
    for wi, w in enumerate(worlds):
        if scope == "ROOT_NECESSARY":
            states, ties, reached = root_closure(w)
        else:
            states = [s for s in range(w["n"]) if len(w["best"][s]) == 1]
            ties, reached = [], []
        sets.append({"world": w["id"], "forced_states": states, "tie_boundary": ties, "closure_states": reached})
        for s in states:
            budget.check()
            a = w["best"][s][0]
            am, ae = form(w, s, a, q0)
            for b in w["covers"][s]:
                if b == a:
                    continue
                bm, be = form(w, s, b, q0)
                vector = np.zeros(147, dtype=np.float64)
                if a in (1, 2, 3):
                    vector[(a-1)*49:a*49] += w["h"][s]
                if b in (1, 2, 3):
                    vector[(b-1)*49:b*49] -= w["h"][s]
                vectors.append(vector)
                rows.append({"world_index": wi, "world": w["id"], "state": s,
                    "preferred": a, "competitor": b, "rhs": bm-am-ae-be,
                    "h_row_sha256": sha(w["hraw"][392*s:392*(s+1)])})
                work["necessary_rows_constructed"] += 1
    A = np.stack(vectors) if vectors else np.empty((0, 147), dtype=np.float64)
    return rows, A, sets


def exact_dual(rows, lambdas, worlds, radius_sq, work):
    g, beta, support, active = [F()] * 147, F(), {}, []
    for i, raw in enumerate(lambdas):
        value = float(raw)
        need(math.isfinite(value) and value >= 0, "stored nonnegative finite dual multiplier")
        if value == 0:
            continue
        l = exact(value)
        row, h = rows[i], h_exact(worlds[rows[i]["world_index"]], rows[i]["state"])
        beta += l*row["rhs"]
        for a, sign in ((row["preferred"], 1), (row["competitor"], -1)):
            if a in (1, 2, 3):
                lo = (a-1)*49
                for j, v in enumerate(h):
                    g[lo+j] += sign*l*v
                    work["exact_certificate_coefficient_terms"] += 1
        support[row["world"]] = support.get(row["world"], 0) + 1
        active.append({"row": i, "lambda": packed(l)})
    g2 = sum((x*x for x in g), F())
    strict = beta > 0 and beta*beta > radius_sq*g2
    lower = beta*beta/(2*g2) if beta > 0 and g2 > 0 else F()
    work["exact_dual_certificates_checked"] += 1
    return {"strict_original_ball_exclusion": strict,
        "linear_system_infeasible_at_any_radius": beta > 0 and g2 == 0,
        "beta": packed(beta), "g_squared": packed(g2), "g": [packed(x) for x in g],
        "radius_squared": packed(radius_sq), "raw_weak_dual": packed(beta-g2/2),
        "ray_optimized_weak_dual": packed(lower) if not (beta > 0 and g2 == 0) else None,
        "required_radius_squared_lower_bound": packed(2*lower),
        "world_support": support, "nonzero_lambdas": active,
        "scope": "exact necessary-OUTER certificate only; no claim of actual policy feasibility from non-exclusion"}


def run_scope(scope, worlds, q0, radius_sq, np, p, out, work, budget):
    directory = out/scope
    directory.mkdir(exist_ok=False)
    rows, A, sets = build_rows(scope, worlds, q0, np, work, budget)
    need(len(rows) <= p["max_rows"], "predeclared row bound")
    row_pin = save(directory/"ROWS_PRIVATE.json.gz", gzip.compress(canonical({
        "scope": scope, "forced_state_sets": sets,
        "rows": [{**r, "rhs": packed(r["rhs"])} for r in rows],
        "matrix_shape": list(A.shape), "matrix_f64le_sha256": sha(A.astype("<f8").tobytes()),
        "no_inner_margin_or_solver_guard": True}), mtime=0), binary=True)
    if not rows:
        return {"scope": scope, "status": "VACUOUS_NECESSARY_RELAXATION_NO_EXCLUSION", "rows": row_pin}
    single_best, single_i = F(), None
    for i, row in enumerate(rows):
        if i % 128 == 0:
            budget.check()
        if row["rhs"] <= 0:
            continue
        blocks = int(row["preferred"] in (1, 2, 3)) + int(row["competitor"] in (1, 2, 3))
        h = h_exact(worlds[row["world_index"]], row["state"])
        a2 = blocks*sum((v*v for v in h), F())
        need(a2 > 0, "nonzero necessary comparison")
        lower = row["rhs"]**2/a2
        if lower > single_best:
            single_best, single_i = lower, i
    checkpoints = []
    if single_best > radius_sq:
        lam = np.zeros(len(rows), dtype=np.float64)
        lam[single_i] = 1.0
        cert = exact_dual(rows, lam, worlds, radius_sq, work)
        need(cert["strict_original_ball_exclusion"], "single-row proof consistency")
        cp = save(directory/"SINGLE_ROW_CERTIFICATE_PRIVATE.json", cert)
        return {"scope": scope, "status": "CERTIFIED_ORIGINAL_BALL_EXCLUSION", "certificate": cp,
                "rows": row_pin, "optimizer_sweeps": 0}
    lam, x = np.zeros(len(rows), dtype=np.float64), np.zeros(147, dtype=np.float64)
    b = np.asarray([float(r["rhs"]) for r in rows], dtype=np.float64)
    diagonal = np.einsum("ij,ij->i", A, A)
    need(np.isfinite(A).all() and np.isfinite(b).all() and np.isfinite(diagonal).all() and (diagonal > 0).all(),
         "finite numerical proposal system; exact gate remains separate")
    work["dual_optimizer_calls"] += 1
    max_drift = 0.0
    for sweep in range(1, p["sweeps"][-1]+1):
        budget.check()
        for i in range(len(rows)):
            if i % 512 == 0:
                budget.check()
            before = float(lam[i])
            after = max(0.0, before + (float(b[i])-float(np.dot(A[i], x)))/float(diagonal[i]))
            need(math.isfinite(after), "finite numerical dual proposal")
            lam[i] = after
            if after != before:
                x += (after-before)*A[i]
                work["dual_nonzero_axpy"] += 1
            work["dual_coordinate_updates"] += 1
        rebuilt = A.T @ lam
        need(np.isfinite(rebuilt).all(), "finite canonical dual direction")
        max_drift = max(max_drift, float(np.max(np.abs(rebuilt-x))))
        x = rebuilt
        work["dual_canonical_AT_products"] += 1
        if sweep not in p["sweeps"]:
            continue
        with (directory/("PROPOSAL_" + str(sweep) + ".npz")).open("xb") as output:
            np.savez(output, lambda_vector=lam, dual_direction=x)
        cert = exact_dual(rows, lam, worlds, radius_sq, work)
        cp = save(directory/("CERTIFICATE_" + str(sweep) + "_PRIVATE.json"), cert)
        checkpoints.append({"sweep": sweep, "certificate": cp,
            "strict_original_ball_exclusion": cert["strict_original_ball_exclusion"],
            "ray_optimized_weak_dual": cert["ray_optimized_weak_dual"], "world_support": cert["world_support"]})
        budget.check()
        if cert["strict_original_ball_exclusion"]:
            break
    return {"scope": scope,
        "status": "CERTIFIED_ORIGINAL_BALL_EXCLUSION" if checkpoints[-1]["strict_original_ball_exclusion"] else "NO_CERTIFICATE_IN_FIXED_SEARCH_NOT_A_FEASIBILITY_CLAIM",
        "rows": row_pin, "row_count": len(rows), "optimizer_sweeps": sweep,
        "maximum_canonical_direction_drift": max_drift,
        "strongest_single_row_required_radius_squared": packed(single_best),
        "checkpoints": checkpoints}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--protocol", required=True)
    ap.add_argument("--protocol-sha256", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    raw = Path(args.protocol).read_bytes()
    need(sha(raw) == args.protocol_sha256, "frozen full protocol")
    p = json.loads(raw)
    need(pin(__file__) == p["source"], "executed whole source identity")
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=False)
    budget = Budget(p["budget"])
    work = {"stored_oracle_state_equations_checked": 0, "stored_oracle_edge_terms_checked": 0,
        "necessary_rows_constructed": 0, "dual_optimizer_calls": 0, "dual_coordinate_updates": 0,
        "dual_nonzero_axpy": 0, "dual_canonical_AT_products": 0, "exact_dual_certificates_checked": 0,
        "exact_certificate_coefficient_terms": 0, "new_worlds": 0, "neural_forwards": 0,
        "RN_replays": 0, "new_policy_DP_solves": 0, "neural_backpropagations": 0,
        "neural_optimizer_steps": 0, "model_parameter_edits": 0}
    save(out/"CLAIM.json", {"source": p["source"], "protocol_sha256": args.protocol_sha256,
         "one_fixed_search_no_restart": True, "input_scope": "original16_adaptive_dev_only"})
    def alarm(signum, frame):
        raise TimeoutError("fixed owner budget; retain completed prefix")
    signal.signal(signal.SIGALRM, alarm)
    signal.signal(signal.SIGXCPU, alarm)
    need(type(p["budget"]["cpu_seconds"]) is int and p["budget"]["cpu_seconds"] >= 2,
         "integer bounded owner CPU budget")
    resource.setrlimit(resource.RLIMIT_CPU,
                       (p["budget"]["cpu_seconds"]-1, p["budget"]["cpu_seconds"]))
    signal.setitimer(signal.ITIMER_REAL, p["budget"]["wall_seconds"])
    results = []
    try:
        for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
            need(os.environ.get(key) == "1", "single-thread numerical proposal profile")
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        import numpy as np
        need(np.__version__ == p["numpy_version"], "frozen proposal library version")
        need(p["sweeps"] == [1, 4, 16, 64, 256], "predeclared finite search ladder")
        read(p["source49"])
        with zipfile.ZipFile(io.BytesIO(read(p["model_archive"]))) as z:
            mr = z.read("ORIGINAL_KEEP.MODEL.json")
        need(sha(mr) == p["model_sha256"], "original cce6 complete model")
        model = json.loads(mr)
        need(model["fit"] == 11, "fit11 notfit53")
        q0 = [exact(x) for a in range(3) for x in model["network"]["w2"][a] + [model["network"]["b2"][a]]]
        need(len(q0) == 147, "exact original three Q heads")
        r2 = sum((x*x for x in q0), F())/4
        need(0 < r2 < 1, "original radius and uniform no-overflow rounding enclosure")
        worlds = load_worlds(p, q0, work, budget)
        save(out/"PROFILE.json", {"numpy": np.__version__, "numpy_extension": pin(np._core._multiarray_umath.__file__),
            "radius_squared": packed(r2), "oracle_equations": work["stored_oracle_state_equations_checked"]})
        for scope in ("ROOT_NECESSARY", "ALL_STATE_UNIQUE"):
            if results and results[0]["status"] == "CERTIFIED_ORIGINAL_BALL_EXCLUSION":
                results.append({"scope": scope, "status": "EXCLUDED_BY_ROOT_NECESSARY_SUBSET_CERTIFICATE",
                                "no_second_search": True})
                break
            r = run_scope(scope, worlds, q0, r2, np, p, out, work, budget)
            results.append(r)
            save(out/(scope + "_RESULT.json"), r)
            print(json.dumps({"scope": scope, "status": r["status"], "cost": budget.spent()}), flush=True)
        for name in ("export", "oracle", "oracle_result", "model_archive", "source49"):
            read(p[name])
        budget.check()
        save(out/"RESULT.json", {"status": "COMPLETE_FIXED_NECESSARY_OUTER_STUDY", "results": results,
             "work": work, "source": p["source"], "protocol_sha256": args.protocol_sha256,
             "cost_before_final_write": budget.spent(), "fixed_graph_only": True,
             "fresh128_not_read_or_used": True, "fixed_B_not_full_model_upper": True})
    except BaseException as exc:
        signal.setitimer(signal.ITIMER_REAL, 0)
        save(out/"FAILURE.json", {"status": "INCOMPLETE_NO_AUTOMATIC_RESTART", "type": type(exc).__name__,
             "message": str(exc), "completed_scopes": results, "work": work, "cost": budget.spent()})
        raise
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        save(out/"COMPLETE_COST.json", budget.spent())


if __name__ == "__main__":
    main()
