"""Frozen deterministic mapping qualification; no samples, fitting, filters, or native."""
import sys
sys.dont_write_bytecode = True
import argparse
from fractions import Fraction as F
import hashlib
import importlib.util
import itertools
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import struct
import time
import traceback

Q = 1 << 24
WORDS = (Q // 4, Q // 4 + 1, Q // 2 - 1, Q // 2, Q // 2 + 1, 3 * Q // 4 - 1, 3 * Q // 4)
D5 = 7372800
COUNTS = {
    "models_saved": 7, "new_hazard_weight_checks": 231, "original_rule_rows": 66,
    "original_rule_literal_words": 132, "original_complement_words": 66,
    "universal_weight_endpoint_checks": 66, "D5_histories": 32,
    "D5_component_identities": 64, "hidden_paths_enumerated": 1024,
    "history_prefix_mappings": 63, "T5_positive_functional_comparisons": 1120,
    "prefix_evidence_comparisons": 441, "conditional_edge_comparisons": 434,
    "universal_bound_rows": 65, "specific_T5_bound_rows": 7,
    "domain_rejections": 42, "RNE_tie_cases": 4, "native_calls": 0,
    "filter_steps": 0, "new_observations": 0, "fitting_calls": 0,
}
START = time.monotonic()
CPU_START = time.process_time()


def need(ok, reason):
    if not ok:
        raise AssertionError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unique(pairs):
    out = {}
    for k, v in pairs:
        need(k not in out, "duplicate JSON key")
        out[k] = v
    return out


def parse(raw):
    def bad(_):
        raise ValueError("nonfinite JSON")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=bad)


def canonical(obj):
    return (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def read_regular(path, cap):
    need(not path.is_symlink(), "no symlink file")
    for parent in path.parents:
        need(not parent.is_symlink(), "no symlink ancestor")
    with path.open("rb") as f:
        info = os.fstat(f.fileno())
        need(stat.S_ISREG(info.st_mode) and info.st_size <= cap, "bounded ordinary file")
        raw = f.read(cap + 1)
    need(len(raw) <= cap, "read byte cap")
    return raw


def write_new(path, raw):
    need(type(raw) is bytes and len(raw) <= 8 << 20, "bounded output")
    with path.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    need(read_regular(path, 8 << 20) == raw, "written bytes readback")


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def time_guard():
    need(time.monotonic() - START < 90, "wall budget")
    need(time.process_time() - CPU_START < 60, "CPU budget")


def timeout(_sig, _frame):
    raise TimeoutError("original 90 second wall budget")


def guard(root, protocol):
    actual = {}
    for name, expected in protocol["files"].items():
        rel = Path(name)
        need(not rel.is_absolute() and all(x not in ("", ".", "..") for x in rel.parts),
             "relative frozen path")
        raw = read_regular(root / rel, 2 << 20)
        got = dict(bytes=len(raw), sha256=sha(raw))
        need(got == expected, "frozen bytes " + name)
        actual[name] = got
    return actual


def load_source(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def exact_word(bits):
    e, m = (bits >> 52) & 2047, bits & ((1 << 52) - 1)
    need(bits >> 63 == 0 and 1 <= e <= 2046, "positive normal word")
    return F((1 << 52) + m) * F(2) ** (e - 1075)


def independent_rne(q):
    # CPython Fraction.__float__, independent of the candidate quotient loop.
    return struct.unpack("<Q", struct.pack("<d", float(q)))[0]


def integral_tail(s, f, upper):
    # Positive binomial-tail integral, not the original alternating expansion.
    n = s + f + 1
    beta = F(math.factorial(s) * math.factorial(f), math.factorial(n))
    tail = sum(math.comb(n, j) for j in (range(s + 1) if upper else range(s + 1, n + 1)))
    return beta * F(tail, 1 << n)


def p_integral(c, failures):
    return 2 * integral_tail(c, failures, True)


def h_components(flips, stays):
    plain = integral_tail(flips, stays, False)
    shifted = integral_tail(flips + 1, stays, False)
    return 4 * plain - 8 * shifted, 8 * shifted


def support_counts(support):
    need(type(support["D5"]) is int and support["D5"] == D5, "original D5")
    need(len(support["histories"]) == 32, "all original words")
    tables, records = [], []
    paths = 0
    for index, row in enumerate(support["histories"]):
        history = tuple(1 if index & (1 << (4 - k)) else -1 for k in range(5))
        need(row["history"] == list(history) and row["paths"] == 32, "original lexicographic word")
        counts = {}
        A = B = F()
        for hidden in itertools.product((-1, 1), repeat=5):
            paths += 1
            flips = sum(hidden[k] != hidden[k - 1] for k in range(1, 5))
            correct = sum(a == b for a, b in zip(history, hidden))
            key = (flips, correct, hidden[-1])
            counts[key] = counts.get(key, 0) + 1
            ha, hb = h_components(flips, 4 - flips)
            emission = p_integral(correct, 5 - correct)
            A += emission * ha / 2
            B += emission * hb / 2
        need(A == F(row["units"][0], D5) and B == F(row["units"][1], D5),
             "all original component probabilities")
        tables.append(counts)
        records.append(dict(index=index, history=list(history), A_units=row["units"][0],
                            B_units=row["units"][1], hidden_paths=32))
    need(paths == 1024 and sum(F(x["A_units"], D5) for x in records) == 1 and
         sum(F(x["B_units"], D5) for x in records) == 1, "full component laws")
    return tables, records


def continuous(table, lam, pp=0, hp=0, positive_only=False):
    total = F()
    for (f, c, sign), count in table.items():
        if positive_only and sign != 1:
            continue
        a, b = h_components(f + hp, 4 - f)
        total += F(count, 2) * p_integral(c + pp, 5 - c) * ((1 - lam) * a + lam * b)
    return total


def grid(table, p_moments, h_moments, W, pp=0, hp=0, positive_only=False):
    return sum((F(n, 2) * p_moments[c, pp] * h_moments[f, hp]
                for (f, c, sign), n in table.items() if not positive_only or sign == 1), F()) / W


def prefix_probabilities(word_probabilities):
    return {(t, j): sum(word_probabilities[j << (5 - t):(j + 1) << (5 - t)], F())
            for t in range(6) for j in range(1 << t)}


def rejected(name, function, output):
    try:
        function()
    except (ValueError, TypeError, OverflowError) as exc:
        output.append(dict(name=name, exception_type=type(exc).__name__))
    else:
        raise AssertionError("accepted invalid fixture " + name)


def qpair(q):
    return [format(q.numerator, "x"), format(q.denominator, "x")]


def run_checks(R, P, base, p_raw, h_raw, support, out):
    words = tuple(struct.unpack_from("<33Q", base, k) for k in (128, 392, 656, 920, 1184, 1448))
    values = tuple(tuple(exact_word(w) for w in row) for row in words)
    p, pc, h, hc, wp, wh = values
    p_rows, h_rows = P.load_rule(p_raw, 0), P.load_rule(h_raw, 1)
    rule_checks = []
    for axis, rows, nodes, weights in ((0, p_rows, words[0], words[4]),
                                       (1, h_rows, words[2], words[5])):
        for i, row in enumerate(rows):
            need(nodes[i] == row[6] and weights[i] == row[7], "literal rule/model binding")
            rule_checks.append(dict(axis=axis, ordinal=i, node_bits=nodes[i], weight_bits=weights[i]))
    complement_checks = []
    for axis, xs, stored in ((0, p, words[1]), (1, h, words[3])):
        for i, x in enumerate(xs):
            want = independent_rne(1 - x)
            need(stored[i] == want, "actual complement RN word")
            difference = exact_word(stored[i]) - (1 - x)
            need(abs(difference) <= P.U * (1 - x), "complement relative rounding")
            complement_checks.append(dict(axis=axis, ordinal=i, bits=stored[i],
                                           exact_difference=qpair(difference)))
    range_checks = []
    for i in range(33):
        need(F(1, 2) < p[i] < 1 - F(1, 2048) and F(1, 2048) < h[i] < F(1, 2),
             "normality node domain")
        need(F(1, 512) < wp[i] < F(1, 16), "normality emission weights")
        for lam in (F(1, 4), F(3, 4)):
            target = wh[i] * (2 * (1 - lam) * (1 - 2 * h[i]) + 4 * lam * h[i])
            rw = independent_rne(target)
            need(F(1, 1024) < exact_word(rw) < F(1, 8), "all-lambda endpoint weight range")
            range_checks.append(dict(ordinal=i, lambda_value=qpair(lam), rounded_word=rw))
    ties = [F(1) + F(1, 1 << 53), F(1) + F(3, 1 << 53),
            F(1) - F(1, 1 << 54), F(1) - F(3, 1 << 54)]
    for value in ties:
        need(R.round_positive_normal(value) == independent_rne(value), "RNE midpoint parity")
    tables, original_words = support_counts(support)
    mappings = []
    for t in range(6):
        for j in range(1 << t):
            history = tuple(1 if j & (1 << (t - 1 - k)) else -1 for k in range(t))
            want = int(format(j, "0" + str(t) + "b")[::-1], 2) if t else 0
            actual = R.native_history_code(history)
            need(actual == want, "D5 MSB to native LSB history")
            mappings.append(dict(cursor=t, lexicographic_word=j, native_history_word=actual))
    p_bounds = P.axis_bounds(p_rows)
    universal_h = P.axis_bounds(h_rows, universal_h=True)
    universal = []
    for t in range(65):
        time_guard()
        universal.append(P.projection_record(p_bounds, universal_h, t))
        for key, limit in (("posterior", 43), ("cumulative", 44), ("before_forecast", 43)):
            lo, hi = P.machine_factors(t)[key]
            need(F(1, 2) < lo <= 1 <= hi < 2 and max(1 - lo, hi - 1) < F(1, 1 << limit),
                 "conditional source-RNE threshold")
    p_moments = {(c, pp): sum((w * x ** (c + pp) * (1 - x) ** (5 - c)
                              for x, w in zip(p, wp)), F())
                 for c in range(6) for pp in (0, 1)}
    models, word_checks, prefix_checks, edge_checks, specific = [], [], [], [], []
    for word in WORDS:
        time_guard()
        lam = F(word, Q)
        raw, descriptor = R.build_model(base, word)
        R.verify_model(raw, descriptor, base=base, word=word)
        need(raw[:32] == base[:32] and raw[64:1448] == base[64:1448], "fixed five arrays/header")
        new_words = struct.unpack_from("<33Q", raw, 1448)
        actual_h = tuple(exact_word(w) for w in new_words)
        for i in range(33):
            exact_target = wh[i] * (2 * (1 - lam) * (1 - 2 * h[i]) + 4 * lam * h[i])
            need(new_words[i] == independent_rne(exact_target), "independent new weight RNE")
        if word == Q // 2:
            need(raw[128:] == base[128:] and raw[32:64] != base[32:64],
                 "uniform body, explicitly new recipe identity")
        name = "model_lambda_q24_" + str(word) + ".bin"
        write_new(out / name, raw)
        write_new(out / (name + ".json"), canonical(descriptor))
        need(R.verify_model(read_regular(out / name, 1712), descriptor, base=base, word=word),
             "complete model readback")
        models.append(descriptor)
        W = sum(wp, F()) * sum(actual_h, F())
        h_bounds = P.axis_bounds(h_rows, lam=lam, actual_weights=actual_h)
        need(universal_h["wl"] <= h_bounds["wl"] and h_bounds["wu"] <= universal_h["wu"],
             "specific weight enclosure inside universal enclosure")
        specific.append(P.projection_record(p_bounds, h_bounds, 5, actual_weight_sum=W))
        h_moments = {(f, hp): sum((w * x ** (f + hp) * (1 - x) ** (4 - f)
                                  for x, w in zip(h, actual_h)), F())
                     for f in range(5) for hp in (0, 1)}
        exact_probs, grid_probs = [], []
        for index, table in enumerate(tables):
            exact_p = continuous(table, lam)
            grid_p = grid(table, p_moments, h_moments, W)
            want = ((1 - lam) * support["histories"][index]["units"][0] +
                    lam * support["histories"][index]["units"][1]) / D5
            need(exact_p == want and exact_p > 0 and grid_p > 0, "D5 affine full-word law")
            exact_probs.append(exact_p)
            grid_probs.append(grid_p)
            pl, pu = P.path_factors(p_bounds, h_bounds, 5)
            need(pl / W <= grid_p / exact_p <= pu / W, "full-word projection interval")
            row = dict(lambda_word=word, history_index=index, exact_probability=qpair(exact_p),
                       exact_grid_probability=qpair(grid_p), probability_ratio=qpair(grid_p / exact_p),
                       positive_functionals={})
            for key, pp, hp, positive in (("latent_plus", 0, 0, True), ("mean_p", 1, 0, False),
                                          ("mean_h", 0, 1, False), ("cross_p_h", 1, 1, False)):
                exact_value = continuous(table, lam, pp, hp, positive) / exact_p
                grid_value = grid(table, p_moments, h_moments, W, pp, hp, positive) / grid_p
                lo, hi, _ = P.conditional_factors(p_bounds, h_bounds, 5, p_power=pp, h_power=hp)
                need(exact_value > 0 and lo <= grid_value / exact_value <= hi,
                     "positive conditional projection interval")
                row["positive_functionals"][key] = dict(exact=qpair(exact_value),
                    exact_grid=qpair(grid_value), ratio=qpair(grid_value / exact_value))
            word_checks.append(row)
        need(sum(exact_probs, F()) == 1 and sum(grid_probs, F()) == 1, "both complete word laws normalize")
        ep, gp = prefix_probabilities(exact_probs), prefix_probabilities(grid_probs)
        for (t, j), exact_value in ep.items():
            grid_value = gp[t, j]
            lo, hi = (F(1), F(1)) if t == 0 else tuple(x / W for x in P.path_factors(p_bounds, h_bounds, t))
            need(lo <= grid_value / exact_value <= hi, "prefix evidence bound")
            prefix_checks.append(dict(lambda_word=word, cursor=t, prefix=j,
                                      exact=qpair(exact_value), exact_grid=qpair(grid_value)))
            if t < 5:
                for bit in (0, 1):
                    exact_next, grid_next = ep[t + 1, 2 * j + bit] / exact_value, gp[t + 1, 2 * j + bit] / grid_value
                    a, b, _ = P.conditional_factors(p_bounds, h_bounds, t, future=1)
                    need(a <= grid_next / exact_next <= b, "causal next-observation bound")
                    edge_checks.append(dict(lambda_word=word, cursor=t, prefix=j, observation=bit,
                                            exact=qpair(exact_next), exact_grid=qpair(grid_next)))

    rejections = []
    for i, value in enumerate((-1, 0, Q // 4 - 1, 3 * Q // 4 + 1, Q, Q + 1, True, F(1, 2), 0.5, None)):
        rejected("lambda_domain_" + str(i), lambda v=value: R.build_model(base, v), rejections)
    altered = bytearray(base)
    altered[32] ^= 1
    for i, bad in enumerate((b"", base[:-1], base + b"\0", bytes(altered))):
        rejected("full_base_identity_" + str(i), lambda b=bad: R.build_model(b, WORDS[-1]), rejections)
    for offset in (0, 8, 16, 24, 32, 64, 96, 128, 392, 656, 920, 1184, 1448, 1711):
        altered = bytearray(raw)
        altered[offset] ^= 1
        rejected("full_payload_byte_" + str(offset),
                 lambda b=bytes(altered): R.verify_model(b, descriptor, base=base, word=WORDS[-1]),
                 rejections)
    for key, value in (("lambda_q24_word", WORDS[-1] - 1), ("full_model_sha256", "0" * 64),
                       ("owner_authority_granted", True), ("requested_initial_cursor", 1)):
        wrong = dict(descriptor)
        wrong[key] = value
        rejected("descriptor_" + key,
                 lambda d=wrong: R.verify_model(raw, d, base=base, word=WORDS[-1]), rejections)
    for key, value in (("new_task_seed_only", 1), ("owner_authority_granted", 0),
                       ("lambda_q24_word", float(WORDS[-1]))):
        wrong = dict(descriptor)
        wrong[key] = value
        rejected("descriptor_exact_type_" + key,
                 lambda d=wrong: R.verify_model(raw, d, base=base, word=WORDS[-1]), rejections)
    for key in ("p_power", "h_power", "future"):
        rejected("degree65_" + key, lambda k=key: P.degree_guard(64, **{k: 2}), rejections)
    for i, history in enumerate(((-1,) * 65, (0,), (True,), (-1, 1.0))):
        rejected("history_domain_" + str(i), lambda h=history: R.native_history_code(h), rejections)
    counts = dict(models_saved=len(models), new_hazard_weight_checks=33 * len(models),
                  original_rule_rows=len(rule_checks), original_rule_literal_words=2 * len(rule_checks),
                  original_complement_words=len(complement_checks),
                  universal_weight_endpoint_checks=len(range_checks), D5_histories=len(original_words),
                  D5_component_identities=2 * len(original_words),
                  hidden_paths_enumerated=sum(x["hidden_paths"] for x in original_words),
                  history_prefix_mappings=len(mappings),
                  T5_positive_functional_comparisons=5 * len(word_checks),
                  prefix_evidence_comparisons=len(prefix_checks),
                  conditional_edge_comparisons=len(edge_checks), universal_bound_rows=len(universal),
                  specific_T5_bound_rows=len(specific), domain_rejections=len(rejections),
                  RNE_tie_cases=len(ties), native_calls=0, filter_steps=0,
                  new_observations=0, fitting_calls=0)
    need(counts == COUNTS, "all frozen counts")
    return dict(
        schema="hepta.d5-gaussian-law-map.qualification-result.r0",
        status="passed", counts=counts, lambda_q24_words=list(WORDS),
        original_component_law=original_words, history_bit_mappings=mappings,
        rule_literal_checks=rule_checks, complement_rounding=complement_checks,
        universal_lambda_weight_endpoints=range_checks, models=models,
        universal_positive_bounds=universal, specific_T5_bounds=specific,
        T5_positive_functionals=word_checks, prefix_evidences=prefix_checks,
        conditional_observation_edges=edge_checks, rejections=rejections,
        additional_exact_source_RNE_threshold_comparisons=3 * len(universal),
        scope=dict(
            candidate_model_construction=True,
            original_rule_auditor_reexecuted=False,
            exact_full_T5_law_and_prefixes=True,
            uniform_sequence_projection_is_analytic_conditional_certificate=True,
            native_float_recurrence_executed=False,
            compiler_correctness_proved=False,
            old_worker_qualification_inherited=False,
            parameter_space_total_variation_claim=False,
            observation_history_authentication=False,
            owner_adoption=False,
            new_task_authority=False,
            parameter_or_state_migration=False,
            real_task_gain_claim=False,
        ),
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True)
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    root, protocol_path, out = Path(args.root), Path(args.protocol), Path(args.output)
    need(root.is_absolute() and root.resolve() == root and
         out.parent == root and out.name == "attempt_r0" and not out.exists(),
         "new isolated output and canonical root")
    out.mkdir(mode=0o700)
    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(90)
    resource.setrlimit(resource.RLIMIT_CPU, (60, 65))
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    before = None
    try:
        need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
             "required -I -S -B entry")
        raw_protocol = read_regular(protocol_path, 1 << 20)
        protocol = parse(raw_protocol)
        need(protocol["schema"] == "hepta.d5-gaussian-law-map.protocol.r0" and
             protocol["expected_counts"] == COUNTS and protocol["lambda_q24_words"] == list(WORDS),
             "frozen exact protocol")
        before = guard(root, protocol)
        R = load_source(root / "source/model_recipe.py", "frozen_d5_model_recipe_r0")
        P = load_source(root / "source/law_projection.py", "frozen_d5_law_projection_r0")
        inputs = root / "inputs"
        result = run_checks(R, P, read_regular(inputs / "base_model.bin", 1712),
                            read_regular(inputs / "RULE_uniform_upper_n33.json", 1048576),
                            read_regular(inputs / "RULE_uniform_lower_n33.json", 1048576),
                            parse(read_regular(inputs / "SUPPORT.json", 65536)), out)
        result["protocol_sha256"] = sha(raw_protocol)
        result["frozen_files"] = before
        result["elapsed_before_result_seconds"] = time.monotonic() - START
        result["CPU_before_result_seconds"] = time.process_time() - CPU_START
        result["max_RSS_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        write_new(out / "RESULT.json", canonical(result))
        after = guard(root, protocol)
        need(after == before and read_regular(protocol_path, 1 << 20) == raw_protocol,
             "all frozen inputs unchanged")
        records = []
        for path in sorted(out.iterdir()):
            data = read_regular(path, 8 << 20)
            records.append(dict(path=path.name, bytes=len(data), sha256=sha(data)))
        need(sum(x["bytes"] for x in records) <= 16 << 20, "total output cap")
        write_new(out / "CLOSED.json", canonical(dict(
            schema="hepta.d5-gaussian-law-map.closed.r0", files=records,
            source_after=after, source_before=before, protocol_sha256=sha(raw_protocol),
            candidate_filter_calls=0, native_calls=0)))
        sync_dir(out)
        sync_dir(root)
        need(guard(root, protocol) == before, "final input guard")
        time_guard()
        signal.alarm(0)
        print(json.dumps(dict(status="passed", counts=result["counts"],
                              RESULT_sha256=sha(read_regular(out / "RESULT.json", 8 << 20)))))
    except BaseException as exc:
        failure = dict(schema="hepta.d5-gaussian-law-map.failure.r0",
                       exception=type(exc).__name__, message=str(exc),
                       traceback=traceback.format_exc(), source_before=before,
                       elapsed_seconds=time.monotonic() - START,
                       CPU_seconds=time.process_time() - CPU_START,
                       CLOSED_is_not_authoritative_without_outer_zero=True)
        if not (out / "FAILURE.json").exists():
            write_new(out / "FAILURE.json", canonical(failure))
            sync_dir(out)
        raise


if __name__ == "__main__":
    main()



