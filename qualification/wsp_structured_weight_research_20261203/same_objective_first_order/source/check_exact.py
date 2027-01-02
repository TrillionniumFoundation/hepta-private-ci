"""Independent exact diagnostics for all fixed first-order checkpoints.

This module never admits an edit or computes policy values. It verifies the
original row identities, exact norm bounds, the RN transpose and stored ISA
addition, every P/P+ slack and a nonnegative-dual norm certificate. A primal
norm is an upper bound only when the stored candidate satisfies that polytope.
"""
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import sys

N = 147
STEPS = (16, 256, 4096, 16384)
ALGORITHMS = ("dual_pgd", "dual_fista", "dual_cyclic_coordinate")


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load_json(raw):
    def unique(pairs):
        out = {}
        for key, value in pairs:
            need(key not in out, "duplicate JSON member")
            out[key] = value
        return out
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def ordinary(path):
    st = path.lstat()
    need(path.is_file() and not path.is_symlink() and st.st_nlink == 1, "regular unique file")
    raw = path.read_bytes()
    after = path.lstat()
    need((st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns) ==
         (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)
         and len(raw) == st.st_size, "stable complete read")
    return raw


def pin_read(path, pin):
    raw = ordinary(path)
    need(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "complete pinned identity")
    return raw


def word_list(raw, count, R):
    need(len(raw) == count * 8, "complete word extent")
    words = list(struct.unpack("<" + "Q" * count, raw))
    for w in words:
        R._word(w)
    return words


def wire(raw, R):
    need(len(raw) >= 16 and raw[:8] == b"HNPLAN01", "original wire magic")
    n, m = struct.unpack("<II", raw[8:16])
    need(n == N and 1 <= m <= 2048 and len(raw) == 16 + m * 148 * 8, "original wire extent")
    rows = []
    for start in range(16, len(raw), 148 * 8):
        words = word_list(raw[start:start + 148 * 8], 148, R)
        rows.append((words[0], words[1:]))
    return rows


def dyad(value, exponent):
    need(type(value) is int and type(exponent) is int, "integer dyadic")
    if value == 0:
        return {"coefficient_hex": "0", "exponent": 0}
    shift = (abs(value) & -abs(value)).bit_length() - 1
    coefficient = value >> shift
    return {"coefficient_hex": format(coefficient, "x"), "exponent": exponent + shift}


def display(value, exponent):
    # Display only. All signs, intervals and equalities below use integers.
    if value == 0:
        return 0.0
    shift = max(0, abs(value).bit_length() - 53)
    return float(value >> shift) * (2.0 ** (exponent + shift))


def exact_rows(rows, R):
    return [(R.integer_1074(b), [R.integer_1074(x) for x in row]) for b, row in rows]


def polytope(slacks, multipliers, dual_vector, squared_norm, stationarity):
    # C,b,lambda,delta use integer units 2^-1074. Slack uses 2^-2148;
    # dual_vector=C^T lambda uses 2^-2148; all squared terms use 2^-4296.
    rhs_dot = sum(lam * rhs for lam, (rhs, _) in zip(multipliers, slacks["rows"]))
    dual = (2 * rhs_dot << 2148) - sum(g * g for g in dual_vector)
    lower = max(0, dual)
    gap = squared_norm - dual
    complementarity = 2 * sum(lam * s for lam, s in zip(multipliers, slacks["values"])) << 1074
    need(gap == stationarity + complementarity, "exact primal/dual gap identity")
    feasible = all(s >= 0 for s in slacks["values"])
    if feasible:
        need(squared_norm >= lower, "valid feasible primal/dual interval")
    return {
        "rows": len(slacks["values"]),
        "stored_primal_feasible": feasible,
        "negative_row_indices": [i for i, s in enumerate(slacks["values"]) if s < 0],
        "exact_minimum_slack": dyad(min(slacks["values"]), -2148),
        "unclamped_dual": dyad(dual, -4296),
        "valid_minimum_squared_norm_lower_bound": dyad(lower, -4296),
        "primal_upper_bound": dyad(squared_norm, -4296) if feasible else None,
        "valid_primal_upper_minus_lower": dyad(squared_norm - lower, -4296) if feasible else None,
        "distance_squared_to_unique_real_polytope_minimizer_upper": dyad(squared_norm - lower, -4296) if feasible else None,
        "dual_gap_identity": {"norm_minus_unclamped_dual": dyad(gap, -4296),
                              "stationarity_squared": dyad(stationarity, -4296),
                              "twice_complementarity": dyad(complementarity, -4296)},
        "all_exact_slacks": [dyad(s, -2148) for s in slacks["values"]],
        "display_only": {"minimum_slack": display(min(slacks["values"]), -2148),
                         "lower": display(lower, -4296),
                         "upper_minus_lower": display(squared_norm - lower, -4296) if feasible else None},
    }


def check(root, output, protocol, R):
    results = []
    counts = {"RN_transpose_products": 0, "RN_transpose_additions": 0,
              "RN_ISA_products": 0, "RN_ISA_additions": 0,
              "exact_dual_vector_products": 0, "exact_P_and_Pplus_products": 0,
              "exact_norm_bound_products": 0, "proposals": 0}
    for world in protocol["worlds"]:
        wd = output / "inputs" / world["name"]
        Praw = pin_read(wd / "P.wire", world["P"])
        Plusraw = pin_read(wd / "Pplus.wire", world["Pplus"])
        P, Plus = wire(Praw, R), wire(Plusraw, R)
        need(len(P) == len(Plus) == world["rows"], "matched complete row counts")
        need(all(a == c and R.numeric_compare(d, b) >= 0 for (b, a), (d, c) in zip(P, Plus)),
             "same C and nondecreasing original P+ RHS")
        exactP, exactPlus = exact_rows(P, R), exact_rows(Plus, R)
        old = word_list(pin_read(wd / "OLD_Q147.f64le", world["old_Q147"]), N, R)
        old_i = [R.integer_1074(w) for w in old]
        old_norm = sum(v * v for v in old_i)
        for algorithm in ALGORITHMS:
            directory = output / "proposals" / world["name"] / algorithm
            run = load_json(ordinary(directory / "RESULT.json"))
            need(run["status"] == "COMPLETE_FIXED_FIRST_ORDER_PROPOSALS_NOT_ACCEPTANCE"
                 and run["iterations"] == 16384 and run["checkpoints"] == 4
                 and run["algorithm"] == algorithm and run["new_NN_DP_QR_calls"] == 0,
                 "complete predetermined optimizer result")
            norm_words = word_list(ordinary(directory / "ROW_NORM_UPPER.f64le"), len(P), R)
            row_upper = [R.integer_1074(w) for w in norm_words]
            for (_, a), upper in zip(exactP, row_upper):
                need(upper >= 0 and (upper << 1074) >= sum(c * c for c in a), "exact row Lipschitz upper")
                counts["exact_norm_bound_products"] += N
            for step in STEPS:
                tag = f"step_{step:05}"
                meta = load_json(ordinary(directory / (tag + ".json")))
                need(meta["algorithm"] == algorithm and meta["iteration"] == step
                     and meta["fixed_step_schedule"] == list(STEPS)
                     and meta["cold_start"] is True and meta["QR_warm_start"] is False
                     and meta["dimensions"] == N and meta["rows"] == len(P), "fixed point metadata")
                frob = R.integer_1074(R.word_from_hex(meta["frobenius_upper_word"]))
                need(frob >= sum(row_upper), "exact complete Frobenius upper")
                point_raw = ordinary(directory / (tag + ".POINT.f64le"))
                lambda_raw = ordinary(directory / (tag + ".LAMBDA.f64le"))
                point, lam_words = word_list(point_raw, N, R), word_list(lambda_raw, len(P), R)
                lam = [R.integer_1074(w) for w in lam_words]
                need(all(v >= 0 for v in lam), "complete nonnegative finite dual witness")
                reconstructed = [0] * N
                g = [0] * N
                for (_, row), (_, exactrow), lw, li in zip(Plus, exactPlus, lam_words, lam):
                    for j in range(N):
                        reconstructed[j] = R.exact_add(reconstructed[j], R.exact_mul(row[j], lw))
                        g[j] += exactrow[j] * li
                counts["RN_transpose_products"] += len(P) * N
                counts["RN_transpose_additions"] += len(P) * N
                counts["exact_dual_vector_products"] += len(P) * N
                need(reconstructed == point, "complete fixed-row-order independent RN transpose")
                stored = [R.exact_add(o, R.exact_mul(R.POS_ONE, d)) for o, d in zip(old, point)]
                delta = [R.integer_1074(s) - o for s, o in zip(stored, old_i)]
                counts["RN_ISA_products"] += N
                counts["RN_ISA_additions"] += N
                norm_2148 = sum(d * d for d in delta)
                squared_norm = norm_2148 << 2148
                stationarity = sum(((d << 1074) - v) ** 2 for d, v in zip(delta, g))
                analyses = {}
                for name, rows in (("P", exactP), ("Pplus", exactPlus)):
                    slacks = [sum(c * d for c, d in zip(a, delta)) - (b << 1074) for b, a in rows]
                    counts["exact_P_and_Pplus_products"] += len(rows) * N
                    analyses[name] = polytope({"rows": rows, "values": slacks}, lam, g, squared_norm, stationarity)
                record = {
                    "world": world["name"], "algorithm": algorithm, "step": step,
                    "point": {"bytes": len(point_raw), "sha256": sha(point_raw)},
                    "lambda": {"bytes": len(lambda_raw), "sha256": sha(lambda_raw)},
                    "point_words": [R.word_hex(w) for w in point],
                    "lambda_words": [R.word_hex(w) for w in lam_words],
                    "independent_RN_stored_Q147_words": [R.word_hex(w) for w in stored],
                    "stored_delta": [dyad(v, -1074) for v in delta],
                    "exact_dual_vector": [dyad(v, -2148) for v in g],
                    "original_R0_pass": 4 * norm_2148 <= old_norm,
                    "original_R0_squared": dyad(old_norm, -2150),
                    "stored_delta_squared_norm": dyad(norm_2148, -2148),
                    "stored_delta_squared_norm_display": display(norm_2148, -2148),
                    "polytopes": analyses, "optimizer_work": meta["work"],
                    "no_policy_value_or_edit_acceptance_claim": True,
                }
                results.append(record)
                counts["proposals"] += 1
    need(len(results) == 24, "all predeclared 24 checkpoints; no chosen best subset")
    return {"schema": "hepta.fixed-pplus.first-order.exact-diagnostics.v1",
            "status": "COMPLETE_24_FIXED_PROPOSAL_DIAGNOSTICS_NOT_MODEL_QUALITY_ACCEPTANCE",
            "counts": counts, "results": results,
            "selected_checkpoints": False, "new_NN_DP_QR_calls": 0,
            "scope": "Two already-consumed, separately optimized graphs; no shared-model or population claim"}


def main():
    need(len(sys.argv) == 4, "checker protocol protocol-sha owner-output")
    pp, output = Path(sys.argv[1]), Path(sys.argv[3])
    raw = ordinary(pp)
    need(sha(raw) == sys.argv[2], "frozen checker protocol")
    protocol = load_json(raw)
    root = pp.parent
    spec_pin = protocol["sources"]["q147_catalogue_reader.py"]
    source = root / "q147_catalogue_reader.py"
    pin_read(source, spec_pin)
    spec = importlib.util.spec_from_file_location("independent_RN", source)
    R = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(R)
    result = check(root, output, protocol, R)
    raw_result = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    path = output / "EXACT_DIAGNOSTICS.private.json"
    with path.open("xb") as f:
        f.write(raw_result)
        f.flush()
        import os
        os.fsync(f.fileno())
    need(ordinary(path) == raw_result, "full exact result readback")
    print(json.dumps({"status": result["status"], "counts": result["counts"],
                      "result": {"bytes": len(raw_result), "sha256": sha(raw_result)}}))


if __name__ == "__main__":
    main()
