"""Independent read-only certification of the already-saved learning R3 run.

No study/oracle import, RNG, fitting/search, model replay, native call or adoption.
A saved grid maximum is certified by exact neighboring likelihoods and concavity.
Operational arguments and environment records remain private.
"""
import time
START_WALL = time.monotonic()
START_CPU = time.process_time()
import argparse
import bisect
import collections
import decimal
import encodings.cp437
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import struct
import sys
import traceback
import zipfile
from fractions import Fraction as F

D = 7372800
Q = 1 << 24
BASE = Q // 2
LO, HI = Q // 4, 3 * Q // 4
M = 1920
ARCHIVE_BYTES = 13845682
ARCHIVE_SHA = "8cacf5468c6c2302e65a4a642ed8c987ae6fb3e6c609381e4cc84e6ffff62c4d"
PYTHON_SHA = "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"
FAMILIES = (("quarter", 1), ("half", 2), ("three_quarters", 3))
SPLITS = (("train", 256), ("validation", 16384), ("test", 4096))
POLICIES = ("baseline", "training_mle", "shrink", "gated", "known_truth_diagnostic")
METRICS = ("complete_nll", "last_symbol_nll", "last_symbol_accuracy", "last_symbol_brier")
SOURCE_PINS = {
    "inputs/study.py": (14162, "01929a3cb1e20390a3dcd53219cc34d3598fd20fad7828b6b16e183ca6049ff5"),
    "inputs/oracle_mixture_fit.py": (3636, "bc65618e57a0290e5aa9da5d4019ee4abb87277811b15723e9ab11dfc16f37a3"),
    "inputs/oracle_path_evidence.py": (1294, "481e631079c76a65be30ffae8f5dc1d5cfeef6befac432d56bd4c39cf0689242"),
    "inputs/PROTOCOL_R0.json": (2222, "1d5705460375ae5031e27465c83a436dbc99103318e4a05d61e78993d8772971"),
    "evidence/SUPPORT.json": (5754, "7bb9ae394d795a41d85b44a138749e1d6fb8bc7e6f1feaec2e376698d8349316"),
    "evidence/RESULT.json": (20725, "49f563d157b497b926fd1681ee71ea5d2218b44d6e7c39b5e9d57b87e415d4b9"),
    "evidence/TRAINING_FROZEN.json": (619381, "d63b404a88aa85c6058cfa86d75545356c755743cbddc83aeedb8703509b1688"),
    "evidence/VALIDATION_FROZEN.json": (123660, "ea2f07df22e6b363499ef98273a3dde283ef0d75ad848ed26b02f73c0fb554af"),
    "evidence/TEST_AND_POPULATION_DIAGNOSTICS.json": (517462, "65705d52b40c37b12560ae31fde1953d0be61efe550264d576e441f834fab0e4"),
}
EXPECTED_ORIGINAL_COUNTS = {
    "accepted_categorical_draw_u32_bytes": 7962624,
    "complete_episodes": 1990656, "families": 3, "fit_calls": 96,
    "gate_decisions": 96, "independent_PRNG_replicas_per_family": 32,
    "native_calls": 0, "owner_adoptions": 0, "reference_hidden_paths": 1024,
    "reference_support_histories": 32, "test_episodes": 393216,
    "training_episodes": 24576, "validation_episodes": 1572864,
}
CHECKS = collections.Counter()
COUNTS = collections.Counter()
MAX_ERRORS = collections.defaultdict(decimal.Decimal)
PARTIAL = {"phase": "imports_complete"}
OUT = None
decimal.getcontext().prec = 70
Dec = decimal.Decimal
TOLS = {"score": Dec("2e-12"), "summary": Dec("2e-15"), "log_product": Dec("2e-9")}

def require(ok, label):
    CHECKS[label.split(":", 1)[0]] += 1
    if not ok:
        raise ValueError(label)

def same(a, b, label):
    require(a == b, label)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def meta(data):
    return {"bytes": len(data), "sha256": digest(data)}

def hash_file(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def canonical(x):
    return (json.dumps(x, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()

def unique_object(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise ValueError("duplicate JSON key")
        d[k] = v
    return d

def reject_constant(x):
    raise ValueError("nonfinite JSON token: " + x)

def strict_json(data):
    x = json.loads(data, object_pairs_hook=unique_object, parse_constant=reject_constant)
    def finite(v):
        if type(v) is float:
            require(math.isfinite(v), "json_finite")
        elif isinstance(v, dict):
            for e in v.values():
                finite(e)
        elif isinstance(v, list):
            for e in v:
                finite(e)
    finite(x)
    return x

def fraction(x):
    require(type(x) is list and len(x) == 2 and all(type(s) is str for s in x), "fraction_shape")
    require(all(0 < len(s) <= 4000 for s in x), "fraction_length")
    n, d = map(int, x)
    require(str(n) == x[0] and str(d) == x[1] and d > 0, "fraction_canonical_text")
    require(max(abs(n).bit_length(), d.bit_length()) <= 16384, "fraction_bits")
    require(math.gcd(n, d) == 1, "fraction_reduced")
    return F(n, d)

def fs(x):
    return [str(x.numerator), str(x.denominator)]

def fdec(x):
    return Dec(x.numerator) / Dec(x.denominator)

def close_float(saved, expected, kind, label):
    require(type(saved) in (int, float) and type(saved) is not bool, "floating_type:" + label)
    require(math.isfinite(saved), "floating_finite:" + label)
    actual = Dec(saved) if type(saved) is int else Dec.from_float(saved)
    error = abs(actual - expected)
    MAX_ERRORS[kind] = max(MAX_ERRORS[kind], error)
    require(error <= TOLS[kind], "floating_close:" + label)
    return {"saved": saved, "independent_decimal": str(expected), "absolute_error": str(error)}

def write_new(name, data):
    p = OUT / name
    require(p.parent == OUT and not p.exists(), "output_create_only")
    require(len(data) <= 8 * 1024 * 1024, "single_output_limit")
    with p.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    same(p.read_bytes(), data, "output_readback")
    return meta(data)

def fsync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def guard():
    require(time.monotonic() - START_WALL < 90, "wall_limit")
    files = [p for p in OUT.iterdir() if p.is_file()]
    require(len(files) <= 16 and sum(p.stat().st_size for p in files) <= 8 * 1024 * 1024, "output_limit")

def input_identity(st):
    return [st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns, stat.S_IMODE(st.st_mode)]

def loaded_files():
    paths = sorted({os.path.realpath(m.__file__) for name, m in tuple(sys.modules.items())
                    if name != "__main__" and getattr(m, "__file__", None) and os.path.isfile(m.__file__)})
    return [{"path": p, "bytes": os.path.getsize(p), "sha256": hash_file(p)} for p in paths]

def counts_array(x, total):
    require(type(x) is list and len(x) == 32, "histogram_shape")
    require(all(type(v) is int and v >= 0 for v in x) and sum(x) == total, "histogram_count")
    return x

def word(x):
    require(type(x) is int and LO <= x <= HI, "grid_word")
    return x

def weights(catalog, j):
    return [(Q - j) * a + j * b for a, b in catalog]

def product_tree(values):
    level = list(values)
    if not level:
        return 1
    while len(level) > 1:
        level = [level[i] * level[i + 1] if i + 1 < len(level) else level[i]
                 for i in range(0, len(level), 2)]
    return level[0]

def likelihood_numerator(catalog, n, j):
    return product_tree(pow(v, count) for v, count in zip(weights(catalog, j), n) if count)

def derivative(catalog, n, j):
    # NLL derivative in lambda. Only stated saved query positions are checked.
    return sum((F(-count * Q * (b - a), (Q - j) * a + j * b)
                for (a, b), count in zip(catalog, n) if count), F())

def integer_identity(x):
    raw = x.to_bytes(max(1, (x.bit_length() + 7) // 8), "little")
    return {"bits": x.bit_length(), **meta(raw)}

def certify_mle(catalog, n, fitted):
    same(set(fitted), {"bits", "candidates", "likelihood", "reason", "sign_queries", "word"}, "fit_keys")
    j = word(fitted["word"])
    same(fitted["bits"], 24, "fit_bits")
    original_likelihood = fraction(fitted["likelihood"])
    at = likelihood_numerator(catalog, n, j)
    common = (Q * D) ** 256
    same(original_likelihood.numerator * common, original_likelihood.denominator * at, "saved_likelihood")
    flat = all(count == 0 or a == b for (a, b), count in zip(catalog, n))
    neighbors = []
    for k in (j - 1, j + 1):
        if LO <= k <= HI:
            other = likelihood_numerator(catalog, n, k)
            require(at >= other, "neighbor_global_certificate")
            if at == other:
                require((abs(j - BASE), j) <= (abs(k - BASE), k), "neighbor_tie_rule")
            neighbors.append({"word": k, "saved_minus_neighbor_sign": (at > other) - (at < other),
                              "neighbor_product": integer_identity(other)})
            COUNTS["neighbor_likelihoods"] += 1
    queries = fitted["sign_queries"]
    require(type(queries) is list and len(queries) <= 25, "query_count")
    saved_values = []
    for row in queries:
        require(type(row) is list and len(row) == 2, "query_shape")
        k = word(row[0])
        value = derivative(catalog, n, k)
        same(fraction(row[1]), value, "saved_derivative_query")
        saved_values.append((k, value))
        COUNTS["saved_derivative_queries"] += 1
    candidates = fitted["candidates"]
    require(type(candidates) is list and 1 <= len(candidates) <= 2, "candidate_certificate_shape")
    for k in candidates:
        word(k)
    require(j in candidates, "saved_word_is_candidate")
    if flat:
        same((j, fitted["reason"], candidates, queries),
             (BASE, "uninformative_keep_incumbent", [BASE], []), "flat_incumbent")
    else:
        require(bool(saved_values) and saved_values[0][0] == LO, "query_lower")
        if fitted["reason"] == "lower_boundary":
            same(candidates, [LO], "lower_candidate")
            require(len(saved_values) == 1 and saved_values[0][1] >= 0, "lower_sign")
        else:
            require(len(saved_values) >= 2 and saved_values[1][0] == HI and saved_values[0][1] < 0,
                    "query_upper")
            if fitted["reason"] == "upper_boundary":
                same(candidates, [HI], "upper_candidate")
                require(len(saved_values) == 2 and saved_values[1][1] <= 0, "upper_sign")
            else:
                same(fitted["reason"], "bracket_and_compare", "bracket_reason")
                require(saved_values[1][1] > 0, "interior_sign")
                left, right = LO, HI
                for k, value in saved_values[2:]:
                    require(right - left > 1 and k == (left + right) // 2, "saved_bracket_certificate")
                    if value < 0:
                        left = k
                    else:
                        right = k
                same(candidates, [left, right], "saved_bracket_candidates")
                same(right - left, 1, "saved_bracket_complete")
    COUNTS["saved_mle_certificates"] += 1
    return {"word": j, "flat": flat, "reason": fitted["reason"],
            "global_certificate": "positive affine likelihood has concave log; saved point dominates its grid neighbors",
            "saved_product": integer_identity(at), "neighbors": neighbors,
            "saved_derivative_queries_checked": len(queries)}

def histogram_from_saved(z, catalog, family, quarter, replica, split, total, row, seeds):
    n = counts_array(row["counts"], total)
    seed = "hepta-a77714-hazard-learning-gate-r0/" + family + "/" + str(replica) + "/" + split
    same(row["seed"], seed, "seed_namespace")
    require(seed not in seeds, "seed_unique")
    seeds.add(seed)
    path = "evidence/draws/" + family + "/" + str(replica) + "/" + split + ".u32le"
    raw = z.read(path)
    same(meta(raw), row["draw_file"], "draw_identity")
    same(len(raw), 4 * total, "draw_length")
    truth = [(4 - quarter) * a + quarter * b for a, b in catalog]
    cumulative, accum = [], 0
    for value in truth:
        accum += value
        cumulative.append(accum)
    same(accum, 4 * D, "truth_normalization")
    observed = [0] * 32
    for (draw,) in struct.iter_unpack("<I", raw):
        if not 0 <= draw < 4 * D:
            raise ValueError("accepted categorical draw outside frozen integer domain")
        # Independent left-search at draw+1, rather than the original right-search.
        slot = bisect.bisect_left(cumulative, draw + 1)
        observed[slot] += 1
    same(observed, n, "raw_histogram")
    COUNTS["histograms"] += 1
    COUNTS["accepted_u32_values"] += total
    COUNTS[split + "_episodes"] += total
    return {"path": path, **meta(raw), "episodes": total, "counts": observed}

def log_large_integer(n):
    require(n > 0, "positive_integer_log")
    shift = max(0, n.bit_length() - 128)
    top = n >> shift
    # Truncating the normalized integer loses <2^-127 relative precision.
    # This is only a tolerant diagnostic, never a gate or MLE decision.
    return Dec(top).ln() + Dec(shift) * Dec(2).ln()

def certify_gate(z, catalog, n, family, replica, fitted_word, c, row):
    same(row["alternate_word"], fitted_word, "gate_alternate")
    same(row["shrink_word"], c, "gate_shrink")
    same(row["M"], M, "gate_threshold")
    require(type(row["accepted"]) is bool and type(row["no_update"]) is bool, "gate_bool")
    if c == BASE:
        numerator = denominator = 1
        accepted = False
    else:
        above, below = [], []
        for a, b, count in zip(weights(catalog, fitted_word), weights(catalog, c), n):
            if count:
                common = math.gcd(a, b)
                above.append(pow(a // common, count))
                below.append(pow(b // common, count))
        numerator, denominator = product_tree(above), product_tree(below)
        accepted = numerator >= M * denominator
    require(max(numerator.bit_length(), denominator.bit_length()) <= 47 * 16384 + 1, "gate_product_bound")
    ids = {}
    for name, value in (("numerator", numerator), ("denominator", denominator)):
        path = "evidence/gate_products/" + family + "/" + str(replica) + "/" + name + ".uint_le"
        raw = z.read(path)
        expected = value.to_bytes(max(1, (value.bit_length() + 7) // 8), "little")
        same(raw, expected, "exact_gate_product_bytes")
        same(meta(raw), row[name + "_file"], "gate_product_metadata")
        same(value.bit_length(), row[name + "_bits"], "gate_product_bits")
        ids[name] = {"path": path, **integer_identity(value)}
        COUNTS["exact_product_files"] += 1
    same(row["accepted"], accepted, "original_gate_decision")
    same(row["no_update"], c == BASE, "original_no_update")
    same(row["selected_word"], c if accepted else BASE, "original_selected_word")
    log_check = close_float(row["log_e_diagnostic"], log_large_integer(numerator) - log_large_integer(denominator),
                            "log_product", family + "/" + str(replica))
    COUNTS["gate_decisions"] += 1
    return {"accepted": accepted, "no_update": c == BASE, "selected_word": c if accepted else BASE,
            "alternate_word": fitted_word, "shrink_word": c, "M": M,
            "products": ids, "log_diagnostic_check": log_check}

SCORE_CACHE = {}
def score_parameters(catalog, j):
    if j not in SCORE_CACHE:
        w = weights(catalog, j)
        full_logs = [(Dec(v).ln() - Dec(Q * D).ln()) for v in w]
        final_logs = [(Dec(w[i]).ln() - Dec(w[i & ~1] + w[i | 1]).ln()) for i in range(32)]
        SCORE_CACHE[j] = w, full_logs, final_logs
    return SCORE_CACHE[j]

def independent_scores(catalog, counts, j):
    w, full_logs, final_logs = score_parameters(catalog, j)
    total = sum(counts)
    accuracy, brier = F(), F()
    for k in range(0, 32, 2):
        minus, plus = w[k], w[k + 1]
        p = F(plus, minus + plus)
        accuracy += counts[k] * int(plus < minus) + counts[k + 1] * int(plus >= minus)
        brier += counts[k] * p * p + counts[k + 1] * (1 - p) * (1 - p)
    return {
        "complete_nll": -sum((Dec(n) * v for n, v in zip(counts, full_logs)), Dec()) / Dec(total),
        "last_symbol_nll": -sum((Dec(n) * v for n, v in zip(counts, final_logs)), Dec()) / Dec(total),
        "last_symbol_accuracy": accuracy / total, "last_symbol_brier": brier / total,
    }

def certify_scores(catalog, counts, j, saved, label):
    same(set(saved), set(METRICS), "score_keys")
    expected = independent_scores(catalog, counts, j)
    report = {}
    for name in METRICS:
        if name.endswith("_nll"):
            report[name] = close_float(saved[name], expected[name], "score", label + "/" + name)
            COUNTS["floating_score_checks"] += 1
        else:
            same(fraction(saved[name]), expected[name], "exact_score:" + label + "/" + name)
            report[name] = {"exact": fs(expected[name])}
            COUNTS["exact_score_checks"] += 1
    COUNTS["policy_score_blocks"] += 1
    return report

def metric_number(x):
    if type(x) is list:
        return fraction(x)
    require(type(x) in (int, float) and type(x) is not bool, "summary_metric_type")
    return F(x)

def stats_decimal(values):
    d = [Dec.from_float(x) for x in values]
    mean = sum(d, Dec()) / Dec(len(d))
    se = (sum(((x - mean) ** 2 for x in d), Dec()) / Dec(len(d) * (len(d) - 1))).sqrt()
    return mean, se

def certify_summaries(evaluations, original):
    same([s["family"] for s in original], [x[0] for x in FAMILIES], "summary_family_order")
    out = []
    for (family, _), saved in zip(FAMILIES, original):
        rows = [r for r in evaluations if r["family"] == family]
        same(len(rows), 32, "summary_replicas")
        same(saved["replicas"], 32, "saved_summary_replicas")
        same(saved["accepted"], sum(r["accepted"] for r in rows), "summary_accepted")
        same(saved["false_direction_acceptances"], sum(r["false_direction_acceptance_diagnostic"] for r in rows),
             "summary_false_direction")
        same(set(saved["comparisons_to_baseline"]), set(POLICIES[1:]), "summary_policy_set")
        details = {}
        for policy in POLICIES[1:]:
            details[policy] = {}
            same(set(saved["comparisons_to_baseline"][policy]), {"test", "population_diagnostic"}, "summary_split_set")
            for split in ("test", "population_diagnostic"):
                details[policy][split] = {}
                actual = saved["comparisons_to_baseline"][policy][split]
                same(set(actual), {m + "_gain" for m in METRICS}, "summary_metric_set")
                for name in METRICS:
                    direction = 1 if name == "last_symbol_accuracy" else -1
                    # Reconstruct each reported binary64 gain from its saved operands.
                    gains = [direction * float(metric_number(r["policies"][policy][split][name])
                                              - metric_number(r["policies"]["baseline"][split][name])) for r in rows]
                    mean, se = stats_decimal(gains)
                    entry = actual[name + "_gain"]
                    same(set(entry), {"n", "mean", "mc_standard_error"}, "summary_stat_keys")
                    same(entry["n"], 32, "summary_n")
                    details[policy][split][name + "_gain"] = {
                        "gains_in_replica_order": gains,
                        "negative": sum(x < 0 for x in gains), "zero": sum(x == 0 for x in gains),
                        "positive": sum(x > 0 for x in gains),
                        "mean_check": close_float(entry["mean"], mean, "summary", family + "/" + policy + "/" + split + "/" + name),
                        "mcse_check": close_float(entry["mc_standard_error"], se, "summary", family + "/" + policy + "/" + split + "/" + name),
                    }
                    COUNTS["summary_comparisons"] += 1
        out.append({"family": family, "replicas": 32, "accepted": saved["accepted"],
                    "false_direction_acceptances": saved["false_direction_acceptances"],
                    "all_comparisons_to_baseline": details})
    return out

def inspect_archive(z):
    infos = z.infolist()
    same(len(infos), 499, "archive_member_count")
    names = [i.filename for i in infos]
    same(len(set(names)), len(names), "archive_unique_names")
    same(sum(i.file_size for i in infos), 15945815, "archive_uncompressed_total")
    for i in infos:
        require(not i.is_dir() and not i.filename.startswith("/") and "\\" not in i.filename
                and all(p not in ("", ".", "..") for p in i.filename.split("/")), "archive_safe_path")
        require(not stat.S_ISLNK(i.external_attr >> 16) and i.file_size <= 2 * 1024 * 1024, "archive_regular_bound")
    index_raw = z.read("CLOSED_MEMBER_INDEX.json")
    same(meta(index_raw), {"bytes": 89674, "sha256": "792c6af4f39d3e080bf7312729ca1e60ce9e0ed51851665e9cdc45d0262d4b50"}, "original_index_identity")
    index = strict_json(index_raw)
    same(index["schema"], "hepta.learning.original-members.r0", "original_index_schema")
    items = index["files"]
    same(len(items), 498, "original_index_count")
    same({r["path"] for r in items}, set(names) - {"CLOSED_MEMBER_INDEX.json"}, "original_index_closed_set")
    same(len({r["path"] for r in items}), len(items), "original_index_unique")
    for row in items:
        raw = z.read(row["path"])  # ZipFile verifies this complete member's CRC.
        same(meta(raw), {"bytes": row["bytes"], "sha256": row["sha256"]}, "original_member_hash")
        COUNTS["original_hashed_members"] += 1
    for name, (length, sha) in SOURCE_PINS.items():
        same(meta(z.read(name)), {"bytes": length, "sha256": sha}, "pinned_original_member")
    return {"members": 499, "hashed_payloads": 498, "all_crc_passed": True, "index": meta(index_raw)}

def audit(z):
    PARTIAL["phase"] = "archive_integrity"
    integrity = inspect_archive(z)
    data = {name: strict_json(z.read("evidence/" + name)) for name in
            ("SUPPORT.json", "RESULT.json", "TRAINING_FROZEN.json", "VALIDATION_FROZEN.json",
             "TEST_AND_POPULATION_DIAGNOSTICS.json")}
    support, original = data["SUPPORT.json"], data["RESULT.json"]
    train, validation, evaluations = (data[n] for n in
        ("TRAINING_FROZEN.json", "VALIDATION_FROZEN.json", "TEST_AND_POPULATION_DIAGNOSTICS.json"))
    protocol = strict_json(z.read("inputs/PROTOCOL_R0.json"))
    same(protocol["schema"], "hepta.hazard-learning-gate.synthetic.r0", "original_protocol_schema")
    same((protocol["replicas"], protocol["train"], protocol["validation"], protocol["test"], protocol["M"],
          protocol["history_length"], protocol["denominator"], protocol["grid_bits"], protocol["incumbent_word"]),
         (32, 256, 16384, 4096, M, 5, D, 24, BASE), "original_protocol_panel")
    same(protocol["families"], [{"name": f, "quarter": q} for f, q in FAMILIES], "original_protocol_families")
    same(original["counts"], EXPECTED_ORIGINAL_COUNTS, "original_counts")
    same(original["status"], "completed_pending_outer", "original_status_preserved")
    expected_sources = {n.rsplit("/", 1)[-1]: {"bytes": length, "sha256": sha}
                        for n, (length, sha) in SOURCE_PINS.items() if n.startswith("inputs/")}
    same(original["source_before"], expected_sources, "original_source_before")
    same(original["source_after"], expected_sources, "original_source_after")
    for key, name in (("support", "SUPPORT.json"), ("training", "TRAINING_FROZEN.json"),
                      ("validation", "VALIDATION_FROZEN.json"), ("evaluations", "TEST_AND_POPULATION_DIAGNOSTICS.json")):
        same(original[key], meta(z.read("evidence/" + name)), "original_result_link")
    same(train["phase"], "before_any_validation", "training_phase_label")
    same(validation["phase"], "before_any_test", "validation_phase_label")
    same(validation["training"], original["training"], "validation_frozen_link")
    same(evaluations["validation"], original["validation"], "test_frozen_link")
    same(support["D5"], D, "support_denominator")
    same(len(support["histories"]), 32, "support_history_count")
    catalog = []
    for i, r in enumerate(support["histories"]):
        same(r["history"], [1 if i & (1 << k) else -1 for k in range(4, -1, -1)], "history_order")
        same(r["paths"], 32, "original_path_count")
        require(type(r["units"]) is list and len(r["units"]) == 2
                and all(type(v) is int and 0 < v <= D for v in r["units"]), "positive_catalog")
        catalog.append(tuple(r["units"]))
    same([sum(r[k] for r in catalog) for k in (0, 1)], [D, D], "catalog_normalized")
    imin = sum((F((b - a) ** 2, D * max(a, b)) for a, b in catalog), F())
    same(fraction(support["information_lower_bound"]), imin, "information_bound")
    equal = [F(sum(r[k] for i, r in enumerate(catalog) if (i >> 4) == ((i >> 3) & 1)), D) for k in (0, 1)]
    same(equal, [F(11, 18), F(5, 9)], "two_observation_marginal")
    same([fraction(x) for x in support["two_observation_equal_probability"]], equal, "saved_two_observation_marginal")
    order = [(f, q, r) for f, q in FAMILIES for r in range(32)]
    for stage in (train, validation, evaluations):
        same(len(stage["records"]), 96, "record_count")
        same([(r["family"], r["replica"]) for r in stage["records"]], [(f, r) for f, _, r in order], "record_order")
    reports, histograms, seeds = [], [], set()
    for (family, quarter, replica), tr, va, ev in zip(order, train["records"], validation["records"], evaluations["records"]):
        PARTIAL.update(phase="certify_saved_replica", family=family, replica=replica)
        for (split, total), record in zip(SPLITS, (tr, va, ev)):
            histograms.append(histogram_from_saved(z, catalog, family, quarter, replica, split, total, record, seeds))
        fit_report = certify_mle(catalog, tr["counts"], tr["fit"])
        j = fit_report["word"]
        c = (j + BASE + 1) // 2 if j < BASE else (j + BASE) // 2
        same(tr["shrink_word"], c, "original_shrink")
        gate_report = certify_gate(z, catalog, va["counts"], family, replica, j, c, va)
        truth = quarter * Q // 4
        same(ev["truth_word_diagnostic"], truth, "original_truth_word")
        require(type(ev["accepted"]) is bool, "evaluation_decision_bool")
        same(ev["accepted"], gate_report["accepted"], "evaluation_decision_link")
        correct_direction = truth <= c < BASE or truth >= c > BASE
        null_true = (c < BASE and truth >= c) or (c > BASE and truth <= c)
        require(type(ev["null_true_diagnostic"]) is bool
                and type(ev["false_direction_acceptance_diagnostic"]) is bool, "direction_bool")
        same(ev["null_true_diagnostic"], null_true, "original_null_flag")
        same(ev["false_direction_acceptance_diagnostic"], va["accepted"] and null_true, "original_false_direction_flag")
        lower = F((BASE - c) ** 2, 2 * Q * Q) * imin if va["accepted"] and correct_direction else F()
        same(fraction(ev["correct_direction_population_gain_lower_bound"]), lower, "original_gain_lower_bound")
        choices = {"baseline": BASE, "training_mle": j, "shrink": c,
                   "gated": gate_report["selected_word"], "known_truth_diagnostic": truth}
        same(set(ev["policies"]), set(POLICIES), "all_policy_names")
        policy_reports = {}
        truth_counts = [(4 - quarter) * a + quarter * b for a, b in catalog]
        for name in POLICIES:
            saved = ev["policies"][name]
            same(set(saved), {"word", "test", "population_diagnostic"}, "policy_fields")
            same(saved["word"], choices[name], "original_policy_word")
            policy_reports[name] = {"word": choices[name]}
            for split, n in (("test", ev["counts"]), ("population_diagnostic", truth_counts)):
                policy_reports[name][split] = certify_scores(catalog, n, choices[name], saved[split],
                                                            family + "/" + str(replica) + "/" + name + "/" + split)
            COUNTS["policies_checked"] += 1
        reports.append({"family": family, "replica": replica, "saved_mle_certificate": fit_report,
                        "gate_certificate": gate_report, "correct_direction_gain_lower_bound": fs(lower),
                        "null_true": null_true, "false_direction_acceptance": va["accepted"] and null_true,
                        "policies": policy_reports})
        guard()
    PARTIAL["phase"] = "summary_certification"
    summaries = certify_summaries(evaluations["records"], original["summaries"])
    for k, expected in {"original_hashed_members": 498, "histograms": 288, "accepted_u32_values": 1990656,
                        "train_episodes": 24576, "validation_episodes": 1572864, "test_episodes": 393216,
                        "saved_mle_certificates": 96, "exact_product_files": 192, "gate_decisions": 96,
                        "policies_checked": 480, "policy_score_blocks": 960, "exact_score_checks": 1920,
                        "floating_score_checks": 1920, "summary_comparisons": 96}.items():
        same(COUNTS[k], expected, "reader_expected_count:" + k)
    return {
        "schema": "hepta.learning-r3.saved-independent-review.r0",
        "status": "passed_pending_final_custody_and_process_exit",
        "original_archive": {"bytes": ARCHIVE_BYTES, "sha256": ARCHIVE_SHA, **integrity},
        "original_status_unchanged": original["status"],
        "original_scientific_counts": original["counts"],
        "readonly_counts": dict(COUNTS), "checks_by_category": dict(CHECKS),
        "independent_log_precision_decimal_digits": 70,
        "diagnostic_absolute_tolerances": {k: str(v) for k, v in TOLS.items()},
        "maximum_diagnostic_errors": {k: str(v) for k, v in MAX_ERRORS.items()},
        "support_scope": "uses the pinned previously-qualified complete support table; no evidence oracle rerun",
        "global_mle_certificate": "log-concavity plus exact adjacent-grid likelihood and stated tie rule; no refitting/search",
        "sampler_scope": "accepted original u32 values mapped to exact CDF; no PRNG replay or independence proof",
        "temporal_scope": "frozen stage labels/hash links checked; archive alone does not prove physical temporal isolation",
        "metric_scope": "all five original policies, all 96 replicas, both held-out test and known-law population diagnostics",
        "new_scientific_samples": 0, "new_fits": 0, "study_or_oracle_imports": 0,
        "new_native_calls": 0, "owner_adoptions": 0,
        "all_negative_outcomes_retained": True,
        "histograms": histograms, "replica_reports": reports, "all_family_summaries": summaries,
    }

def main():
    global OUT
    resource.setrlimit(resource.RLIMIT_CPU, (60, 65))
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))
    def expired(signum, frame):
        raise TimeoutError("reader wall budget exceeded")
    signal.signal(signal.SIGALRM, expired)
    signal.alarm(max(1, math.ceil(90 - (time.monotonic() - START_WALL))))
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--environment", type=Path, required=True)
    args = parser.parse_args()
    original = args.input
    proto_raw = args.protocol.read_bytes()
    same(digest(proto_raw), args.protocol_sha256, "reader_protocol_pin")
    proto = strict_json(proto_raw)
    same(proto["schema"], "hepta.learning-r3.saved-independent-review.protocol.r0", "reader_protocol_schema")
    environment_raw = args.environment.read_bytes()
    same(meta(environment_raw), proto["environment"], "reader_environment_pin")
    environment = strict_json(environment_raw)
    source_path = Path(__file__).resolve()
    source_raw = source_path.read_bytes()
    same(meta(source_raw), proto["reader"], "reader_source_pin")
    same(proto["limits"], {"cpu_soft_seconds": 60, "cpu_hard_seconds": 65, "main_wall_seconds": 90,
                         "outer_seconds": 120, "address_space_bytes": 536870912,
                         "output_bytes": 8388608, "output_files": 16, "automatic_retries": 0}, "reader_limits")
    require(sys.flags.isolated == 1 and sys.flags.no_site == 1 and sys.dont_write_bytecode, "isolated_python")
    require(sys.version_info[:3] == (3, 14, 4) and sys.platform == "linux" and sys.byteorder == "little", "runtime_identity")
    executable = os.path.realpath(sys.executable)
    same(hash_file(executable), PYTHON_SHA, "python_binary_identity")
    require(not args.output.exists(), "fresh_output_directory")
    OUT = args.output
    OUT.mkdir(mode=0o700)
    os.chmod(OUT, 0o700)
    write_new("READER_SOURCE.py", source_raw)
    write_new("PROTOCOL.json", proto_raw)
    write_new("ENVIRONMENT.private.json", environment_raw)
    write_new("INTENT.private.json", canonical({"argv": sys.argv, "scope": "read-only saved data audit; zero scientific calls",
                                               "source": meta(source_raw), "protocol": meta(proto_raw)}))
    before_modules = loaded_files()
    frozen_files = {r["path"]: r for r in environment["loaded_files"]}
    same(len(frozen_files), len(environment["loaded_files"]), "environment_unique_files")
    same(environment["python_sha256"], PYTHON_SHA, "environment_binary_pin")
    for item in environment["loaded_files"]:
        same(os.path.getsize(item["path"]), item["bytes"], "environment_file_length")
        same(hash_file(item["path"]), item["sha256"], "environment_file_sha")
    for item in before_modules:
        same(frozen_files.get(item["path"]), item, "loaded_environment_closed_set")
    runtime = {"version": sys.version, "executable": executable, "executable_sha256": PYTHON_SHA,
               "system": sys.platform, "byteorder": sys.byteorder,
               "loaded_files_before": before_modules}
    write_new("RUNTIME_BEFORE.private.json", canonical(runtime))
    flags = os.O_RDONLY | os.O_NOFOLLOW
    fd = os.open(original, flags)
    try:
        with os.fdopen(fd, "rb", closefd=True) as f:
            st = os.fstat(f.fileno())
            require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and st.st_size == ARCHIVE_BYTES, "original_regular_identity")
            original_before = input_identity(st)
            same(hashlib.file_digest(f, "sha256").hexdigest(), ARCHIVE_SHA, "original_before_sha")
            f.seek(0)
            with zipfile.ZipFile(f) as z:
                result = audit(z)
            same(input_identity(os.fstat(f.fileno())), original_before, "original_metadata_unchanged")
            f.seek(0)
            same(hashlib.file_digest(f, "sha256").hexdigest(), ARCHIVE_SHA, "original_after_sha")
        same(source_path.read_bytes(), source_raw, "reader_source_unchanged")
        same(args.protocol.read_bytes(), proto_raw, "reader_protocol_unchanged")
        same(args.environment.read_bytes(), environment_raw, "reader_environment_unchanged")
        for item in loaded_files():
            same(frozen_files.get(item["path"]), item, "final_loaded_environment_closed_set")
        same(hash_file(executable), PYTHON_SHA, "python_after_sha")
        for item in before_modules:
            same(hash_file(item["path"]), item["sha256"], "loaded_runtime_file_unchanged")
        require("study" not in sys.modules and "oracle_mixture_fit" not in sys.modules
                and "oracle_path_evidence" not in sys.modules, "no_original_module_import")
        result["checks_by_category"] = dict(CHECKS)
        write_new("RESULT.json", canonical(result))
        after = {"original_archive_identity": original_before, "original_sha256_after": ARCHIVE_SHA,
                 "reader_after": meta(source_path.read_bytes()), "protocol_after": meta(args.protocol.read_bytes()),
                 "loaded_files_after": loaded_files()}
        write_new("IDENTITIES_AFTER.private.json", canonical(after))
        usage = resource.getrusage(resource.RUSAGE_SELF)
        write_new("EXECUTION.private.json", canonical({
            "scope": "one read-only saved-output audit; no RNG, model, fit or native execution",
            "wall_seconds_before_archive": time.monotonic() - START_WALL,
            "cpu_window_seconds_before_archive": time.process_time() - START_CPU,
            "cumulative_process_user_seconds": usage.ru_utime, "cumulative_process_system_seconds": usage.ru_stime,
            "max_rss_platform_units": usage.ru_maxrss, "linux_max_rss_units": "KiB",
            "source": meta(source_raw), "protocol": meta(proto_raw)}))
        guard()
        members = [(p.name, p.read_bytes()) for p in sorted(OUT.iterdir()) if p.is_file()]
        manifest = {"schema": "hepta.learning-r3.saved-review.custody.r0",
                    "files": [{"path": n, **meta(b)} for n, b in members]}
        closed = OUT / "CLOSED_REVIEW.zip"
        with closed.open("xb") as f:
            with zipfile.ZipFile(f, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
                for n, b in members:
                    z.writestr(n, b)
                z.writestr("MANIFEST.json", canonical(manifest))
            f.flush()
            os.fsync(f.fileno())
        with zipfile.ZipFile(closed) as z:
            same(z.testzip(), None, "closed_crc")
            same(set(z.namelist()), {n for n, _ in members} | {"MANIFEST.json"}, "closed_member_set")
            for n, b in members:
                same(z.read(n), b, "closed_byte_readback")
        fsync_dir(OUT)
        guard()
        write_new("FINAL_CUSTODY.json", canonical({
            "schema": "hepta.learning-r3.saved-review.final.r0",
            "result": meta((OUT / "RESULT.json").read_bytes()),
            "archive": {"bytes": closed.stat().st_size, "sha256": hash_file(closed)},
            "all_original_bytes_unchanged": True, "all_saved_checks_passed": True,
            "checks_through_closed_readback": dict(CHECKS),
            "wall_seconds_through_closed_readback": time.monotonic() - START_WALL,
            "cpu_window_seconds_through_closed_readback": time.process_time() - START_CPU,
            "acceptance_also_requires": ["original process exit 0", "complete durable logs", "FAILURE.private.json absent"]}))
        fsync_dir(OUT)
        guard()
        signal.alarm(0)
        print(json.dumps({"status": "completed", "readonly_counts": dict(COUNTS),
                          "result": meta((OUT / "RESULT.json").read_bytes()),
                          "final_custody": meta((OUT / "FINAL_CUSTODY.json").read_bytes()),
                          "new_scientific_calls": 0}, sort_keys=True), flush=True)
    except BaseException as exc:
        if OUT is not None and OUT.is_dir():
            failure = {"type": type(exc).__name__, "message": str(exc), "partial": PARTIAL,
                       "checks": dict(CHECKS), "counts": dict(COUNTS),
                       "traceback": traceback.format_exc(), "wall_seconds": time.monotonic() - START_WALL,
                       "new_scientific_calls": 0}
            try:
                data = canonical(failure)
                if len(data) <= 65536 and sum(p.stat().st_size for p in OUT.iterdir() if p.is_file()) + len(data) <= 8388608:
                    with (OUT / "FAILURE.private.json").open("xb") as f:
                        f.write(data); f.flush(); os.fsync(f.fileno())
                    fsync_dir(OUT)
            except BaseException:
                pass
        raise

if __name__ == "__main__":
    main()
