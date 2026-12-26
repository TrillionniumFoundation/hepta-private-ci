"""Read-only, fixed-BP4 ideal 48-cube bounds for all 30 raw-score pairs.

Preparation does not authorize execution. Run once only under the reviewed
ordinary v14 private-input Colab child. No model/head/Actor forward or fitting.
"""
from fractions import Fraction as F
from pathlib import Path
import gzip
import hashlib
import importlib.util
import json
import math
import os
import platform
import resource
import struct
import sys
import time
import traceback

KEY = "wsp601614-bp4-global-cube-pair30-colab-20261220-v1"
SCHEMA = "hepta.bp4-global-cube-pair30-protocol.v1"
START = time.monotonic()
CPU = time.process_time()
BITS = 96
BISECTIONS = 32
MAX_TANH = 8192
MAX_ROOTS = 144
MAX_GROUPS = 48
MAX_FRACTION_BITS = 4096
KNOWN_B_L1 = F(8165863721, 1073741824)
COUNTS = {
    "actual_H_rows": 0, "actual_head_forward": 0, "Actor": 0, "represent": 0,
    "DP": 0, "backward": 0, "optimizer": 0, "parameter_candidates": 0,
    "parameter_search": 0, "parameter_write": 0, "policy_selection": 0,
    "new_label": 0, "new_world": 0, "H_input_rows": 0,
    "decoded_head_f32_words": 0, "ordered_pairs_completed": 0,
    "linear_semantic_pairs": 0, "terminal_semantic_pairs": 0,
    "mixed_semantic_pairs": 0, "ratio_sorts": 0, "ratio_groups_used": 0,
    "rational_tanh_unique_calls": 0, "stationary_magnitude_queries": 0,
    "stationary_bisection_steps": 0, "stationary_candidates_retained": 0,
    "stationary_candidates_outside_piece": 0,
    "exact_sqrt_enclosures": 0, "mixed_endpoint_upper_evaluations": 0,
}
WRITTEN = 0
OUTPUTS = []
PAIRS = []
PAIR_CERTS = []
T_CACHE = {}
ROOT_CACHE = {}
ROOT_RECORDS = []
GROUP_CACHE = {}

class BudgetExceeded(RuntimeError):
    pass

def need(ok, message):
    if not ok:
        raise ValueError(message)

def budget():
    if time.process_time() - CPU > 39 or time.monotonic() - START > 49:
        raise BudgetExceeded("internal CPU39/wall49 mathematical budget")
    if COUNTS["rational_tanh_unique_calls"] > MAX_TANH:
        raise BudgetExceeded("frozen rational tanh call cap")

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def json_default(obj):
    if isinstance(obj, F):
        need(max(abs(obj.numerator).bit_length(), obj.denominator.bit_length())
             <= MAX_FRACTION_BITS, "certificate Fraction bit cap")
        return str(obj)
    raise TypeError(type(obj).__name__)

def encode(obj):
    return (json.dumps(obj, default=json_default, ensure_ascii=False,
                       sort_keys=True, separators=(",", ":"), allow_nan=False)
            + "\n").encode()

def save(name, obj, check_budget=True):
    global WRITTEN
    if check_budget:
        budget()
    raw = encode(obj)
    uncompressed = len(raw)
    if name.endswith(".gz"):
        raw = gzip.compress(raw, compresslevel=6, mtime=0)
    need(len(raw) <= 4*1024**2, "per-file output 4MiB")
    need(WRITTEN + len(raw) <= 8*1024**2, "total output 8MiB")
    with (OUT/name).open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    WRITTEN += len(raw)
    pin = {"name": name, "bytes": len(raw), "sha256": sha(raw),
           "uncompressed_json_bytes": uncompressed}
    OUTPUTS.append(pin)
    return pin

def no_duplicates(pairs):
    out = {}
    for k, v in pairs:
        need(k not in out, "duplicate JSON object key")
        out[k] = v
    return out

def parse_json(raw):
    return json.loads(raw, object_pairs_hook=no_duplicates)

def read_pin(spec):
    name = spec["name"]
    need(Path(name).name == name and name not in (".", ".."),
         "flat private input name")
    p = INPUT/name
    need(p.is_file() and not p.is_symlink(), "regular pinned input")
    raw = p.read_bytes()
    need(len(raw) == spec["bytes"] and sha(raw) == spec["sha256"],
         "input pin " + name)
    return raw

def decode_f32(word):
    negative = -1 if word >> 31 else 1
    exponent = (word >> 23) & 255
    mantissa = word & ((1 << 23)-1)
    need(exponent != 255, "finite fixed F32 coefficient")
    if exponent == 0:
        return F(negative * mantissa, 1 << 149)
    significand = negative * ((1 << 23) + mantissa)
    power = exponent - 150
    return F(significand << power) if power >= 0 else F(significand, 1 << -power)

def decode_head(raw):
    need(len(raw) == 17592, "whole BP4 extent")
    n = struct.unpack("<Q", raw[:8])[0]
    need(n == 288, "fixed BP4 header extent")
    header = parse_json(raw[8:8+n])
    layouts = {
        "network.w1": ([48, 85], [0, 16320]),
        "network.b1": ([48], [16320, 16512]),
        "network.w2": ([4, 48], [16512, 17280]),
        "network.b2": ([4], [17280, 17296]),
    }
    need(set(header) == set(layouts), "complete pinned tensor names")
    for name, (shape, offsets) in layouts.items():
        item = header[name]
        need(set(item) == {"dtype", "shape", "data_offsets"} and
             item["dtype"] == "F32" and item["shape"] == shape and
             item["data_offsets"] == offsets, "fixed tensor layout " + name)
    payload = raw[8+n:]
    need(len(payload) == 17296, "complete BP4 payload")
    words = struct.unpack("<196I", payload[16512:17296])
    values = [decode_f32(w) for w in words]
    COUNTS["decoded_head_f32_words"] += len(values)
    W = [tuple(values[j*48:(j+1)*48]) for j in range(4)]
    bias = tuple(values[192:])
    return W, bias, [f"{w:08x}" for w in words]

def t_interval(z):
    z = F(z)
    need(abs(z) <= B_L1 < 8, "fixed BP4 ideal no-clip logit bound")
    if z not in T_CACHE:
        budget()
        if COUNTS["rational_tanh_unique_calls"] >= MAX_TANH:
            raise BudgetExceeded("frozen unique tanh interval cap")
        interval = TANH(z)
        need(interval["z0"] == z, "tanh argument identity")
        tl, th = interval["t_lo"], interval["t_hi"]
        need(isinstance(tl, F) and isinstance(th, F) and -1 <= tl <= th <= 1,
             "rational terminal enclosure")
        T_CACHE[z] = (tl, th)
        COUNTS["rational_tanh_unique_calls"] += 1
    return T_CACHE[z]

def q_interval(nonnegative_argument):
    a = F(nonnegative_argument)
    need(a >= 0, "nonnegative sech-squared argument")
    tl, th = t_interval(a)
    need(0 <= tl <= th <= 1, "nonnegative tanh interval")
    return 1-th*th, 1-tl*tl

def sqrt_interval(x):
    COUNTS["exact_sqrt_enclosures"] += 1
    x = F(x)
    need(0 <= x <= 1, "unit rational square-root domain")
    scale = 1 << BITS
    integer_floor = (x.numerator << (2*BITS)) // x.denominator
    a = math.isqrt(integer_floor)
    lo = F(a, scale)
    hi = lo if lo*lo == x else F(a+1, scale)
    need(lo*lo <= x <= hi*hi, "integer square-root inclusion")
    return lo, hi

def stationary_magnitude(k):
    need(0 < k < 1, "nonflat finite stationary ratio")
    if k in ROOT_CACHE:
        return ROOT_CACHE[k]
    budget()
    if len(ROOT_CACHE) >= MAX_ROOTS:
        raise BudgetExceeded("frozen unique stationary ratio cap")
    COUNTS["stationary_magnitude_queries"] += 1
    root_id = "root_" + str(len(ROOT_RECORDS)).zfill(3)
    ql, qh = q_interval(B_L1)
    record = {"id": root_id, "k": k, "absolute_logit_domain": [F(0), B_L1],
              "q_at_domain_upper": [ql, qh], "trace": [],
              "global_root_existence_claimed": False}
    if ql > k:
        record.update({"status": "NO_ROOT_IN_ABSOLUTE_LOGIT_DOMAIN",
                       "lo": None, "hi": None})
    else:
        lo, hi = F(0), B_L1
        unresolved = False
        for _ in range(BISECTIONS):
            budget()
            mid = (lo + hi)/2
            ql, qh = q_interval(mid)
            COUNTS["stationary_bisection_steps"] += 1
            if ql > k:
                decision = "root_if_in_domain_is_right"
                lo = mid
            elif qh < k:
                decision = "root_if_in_domain_is_left"
                hi = mid
            else:
                decision = "interval_contains_k_keep_current_bracket"
                unresolved = True
            record["trace"].append({"mid": mid, "q_lo": ql, "q_hi": qh,
                                    "decision": decision})
            if unresolved:
                break
        record.update({"status": "ENCLOSURE_OF_ANY_IN_DOMAIN_ROOT",
                       "lo": lo, "hi": hi,
                       "stopped_on_interval_overlap": unresolved})
    ROOT_RECORDS.append(record)
    ROOT_CACHE[k] = record
    return record

def ratio_groups(q_index, sign):
    need(q_index in (0, 1, 2) and sign in (-1, 1), "fixed Q-row direction")
    if (q_index, 1) not in GROUP_CACHE:
        beta = W[q_index]
        items = [(beta[j]/DELTA[j], j) for j in range(48) if DELTA[j] != 0]
        items.sort(key=lambda v: v[0], reverse=True)
        COUNTS["ratio_sorts"] += 1
        grouped = []
        for ratio, j in items:
            if grouped and grouped[-1][0] == ratio:
                grouped[-1][1].append(j)
            else:
                grouped.append((ratio, [j]))
        positive = tuple((r, tuple(ids)) for r, ids in grouped)
        GROUP_CACHE[(q_index, 1)] = positive
        GROUP_CACHE[(q_index, -1)] = tuple((-r, ids) for r, ids in reversed(positive))
    groups = GROUP_CACHE[(q_index, sign)]
    need(0 < len(groups) <= MAX_GROUPS, "nonempty bounded ratio partition")
    need(all(groups[i][0] > groups[i+1][0] for i in range(len(groups)-1)),
         "strict exact grouped ratio order")
    return groups

def segments(beta, q_index, sign):
    need(tuple(sign*v for v in W[q_index]) == beta,
         "piece coefficients equal declared fixed row")
    groups = ratio_groups(q_index, sign)
    all_ids = [j for _, ids in groups for j in ids]
    need(sorted(all_ids) == [j for j in range(48) if DELTA[j] != 0],
         "ratio partition covers every nonzero projection coordinate once")
    zero_ids = [j for j in range(48) if DELTA[j] == 0]
    zero_const = sum((abs(beta[j]) for j in zero_ids), F(0))
    minus_endpoint = zero_const - sum(
        (beta[j] if DELTA[j] > 0 else -beta[j] for j in all_ids), F(0))
    lo = -D
    previous_value = minus_endpoint
    result = []
    for mu, ids in groups:
        budget()
        cap = sum((abs(DELTA[j]) for j in ids), F(0))
        need(cap > 0 and all(beta[j] == mu*DELTA[j] for j in ids),
             "exact tied slope and positive group capacity")
        hi = lo + 2*cap
        intercept = sum((abs(beta[j]-mu*DELTA[j]) for j in range(48)), F(0))
        need(mu*lo+intercept == previous_value,
             "support line attains continuous knapsack boundary")
        result.append({"lo": lo, "hi": hi, "mu": mu, "intercept": intercept,
                       "group_indices": list(ids), "group_capacity": cap})
        previous_value = mu*hi+intercept
        lo = hi
        COUNTS["ratio_groups_used"] += 1
    plus_endpoint = zero_const + sum(
        (beta[j] if DELTA[j] > 0 else -beta[j] for j in all_ids), F(0))
    need(lo == D and previous_value == plus_endpoint, "full closed-domain coverage")
    return result

def endpoint_upper(alpha, intercept, mu, c, z):
    COUNTS["mixed_endpoint_upper_evaluations"] += 1
    tl, th = t_interval(GAMMA+z)
    return alpha+intercept+mu*z+max(c*tl, c*th)

def mixed_bound(alpha, beta, c, q_index, sign):
    pieces = segments(beta, q_index, sign)
    piece_certificates = []
    bounds = []
    for piece in pieces:
        budget()
        lo, hi = piece["lo"], piece["hi"]
        mu, intercept = piece["mu"], piece["intercept"]
        endpoints = [
            {"z": lo, "upper": endpoint_upper(alpha, intercept, mu, c, lo)},
            {"z": hi, "upper": endpoint_upper(alpha, intercept, mu, c, hi)},
        ]
        candidate_bounds = [v["upper"] for v in endpoints]
        roots = []
        k = -2*mu/c
        if k == 1:
            z = -GAMMA
            inside = lo <= z <= hi
            entry = {"kind": "horizontal_stationary_inflection",
                     "z": z, "inside_piece": inside}
            if inside:
                upper = alpha+intercept+mu*z
                entry["upper"] = upper
                candidate_bounds.append(upper)
                COUNTS["stationary_candidates_retained"] += 1
            else:
                COUNTS["stationary_candidates_outside_piece"] += 1
            roots.append(entry)
        elif 0 < k < 1:
            root = stationary_magnitude(k)
            if root["status"] == "NO_ROOT_IN_ABSOLUTE_LOGIT_DOMAIN":
                roots.append({"root_id": root["id"],
                              "kind": "certified_outside_all_feasible_logits"})
                COUNTS["stationary_candidates_outside_piece"] += 2
            else:
                sl, sh = sqrt_interval(1-k)
                for branch in (-1, 1):
                    if branch == 1:
                        zl, zh = -GAMMA+root["lo"], -GAMMA+root["hi"]
                        tl, th = sl, sh
                    else:
                        zl, zh = -GAMMA-root["hi"], -GAMMA-root["lo"]
                        tl, th = -sh, -sl
                    clipped_lo, clipped_hi = max(lo, zl), min(hi, zh)
                    entry = {
                        "root_id": root["id"], "branch": branch,
                        "z_enclosure_before_piece_intersection": [zl, zh],
                        "terminal_at_stationarity_enclosure": [tl, th],
                        "inside_piece_possible": clipped_lo <= clipped_hi,
                        "global_or_in_piece_root_existence_claimed": False,
                    }
                    if clipped_lo <= clipped_hi:
                        upper = alpha+intercept+max(mu*clipped_lo, mu*clipped_hi)
                        upper += max(c*tl, c*th)
                        entry.update({"z_intersection": [clipped_lo, clipped_hi],
                                      "upper": upper})
                        candidate_bounds.append(upper)
                        COUNTS["stationary_candidates_retained"] += 1
                    else:
                        COUNTS["stationary_candidates_outside_piece"] += 1
                    roots.append(entry)
        else:
            roots.append({"kind": "no_finite_central_stationary_point",
                          "reason": "k_not_in_(0,1]"})
        upper = max(candidate_bounds)
        piece_certificates.append({
            **piece, "k": k, "endpoint_upper_bounds": endpoints,
            "stationary_candidate_upper_bounds": roots, "upper": upper,
            "dual_identity": "L(z)=mu*z+sum_j abs(beta_j-mu*delta_j)",
        })
        bounds.append(upper)
    return max(bounds), piece_certificates

def pair_coefficients(a, b):
    zero = (F(0),)*48
    va, ba = (W[a-1], BIAS[a-1]) if 1 <= a <= 3 else (zero, F(0))
    vb, bb = (W[b-1], BIAS[b-1]) if 1 <= b <= 3 else (zero, F(0))
    terminal_sign = (0, 0, 0, 0, -1, 1)
    return ba-bb, tuple(x-y for x, y in zip(va, vb)), terminal_sign[a]-terminal_sign[b]

def one_pair(a, b):
    budget()
    alpha, beta, c = pair_coefficients(a, b)
    if a < 4 and b < 4:
        semantic = "linear"
        COUNTS["linear_semantic_pairs"] += 1
    elif a not in (1, 2, 3) and b not in (1, 2, 3):
        semantic = "terminal"
        COUNTS["terminal_semantic_pairs"] += 1
    else:
        semantic = "mixed"
        COUNTS["mixed_semantic_pairs"] += 1
    cert = {"a": a, "b": b, "semantic": semantic, "alpha": alpha,
            "beta": list(beta), "c": c}
    exact = False
    if c == 0:
        upper = alpha+sum((abs(v) for v in beta), F(0))
        exact = True
        cert.update({"case": "exact_linear_cube_support",
                     "sum_abs_beta": sum((abs(v) for v in beta), F(0))})
    elif D == 0:
        tl, th = t_interval(GAMMA)
        upper = alpha+sum((abs(v) for v in beta), F(0))+max(c*tl, c*th)
        cert.update({"case": "constant_projection",
                     "terminal_argument": GAMMA, "terminal_interval": [tl, th]})
    elif all(v == 0 for v in beta):
        z = D if c > 0 else -D
        tl, th = t_interval(GAMMA+z)
        upper = alpha+max(c*tl, c*th)
        cert.update({"case": "pure_terminal_monotone_endpoint",
                     "z": z, "terminal_argument": GAMMA+z,
                     "terminal_interval": [tl, th]})
    else:
        need(semantic == "mixed" and c in (-1, 1), "six-score mixed pair form")
        q_index, sign = (a-1, 1) if 1 <= a <= 3 else (b-1, -1)
        upper, pieces = mixed_bound(alpha, beta, c, q_index, sign)
        cert.update({"case": "fractional_knapsack_coupled_terminal",
                     "Q_row_index": q_index, "Q_direction": sign, "pieces": pieces})
    cert["upper"] = upper
    PAIR_CERTS.append(cert)
    PAIRS.append({"a": a, "b": b, "semantic": semantic, "upper": upper,
                  "bound_kind": "exact_rational_maximum" if exact
                  else "rigorous_rational_upper_bound",
                  "domain": "all 48 independent hidden coordinates in closed [-1,1]"})
    COUNTS["ordered_pairs_completed"] += 1

def observed_profile():
    observed = {name: list(resource.getrlimit(kind)) for name, kind in [
        ("CPU", resource.RLIMIT_CPU), ("AS", resource.RLIMIT_AS),
        ("FSIZE", resource.RLIMIT_FSIZE), ("NOFILE", resource.RLIMIT_NOFILE)]}
    need(0 < observed["CPU"][0] <= 45 and 0 < observed["CPU"][1] <= 46,
         "ordinary v14 child CPU limits installed")
    need(0 < observed["AS"][0] <= 1024**3 and 0 < observed["AS"][1] <= 1024**3,
         "ordinary v14 child AS limits installed")
    need(0 < observed["FSIZE"][0] <= 4*1024**2 and
         0 < observed["FSIZE"][1] <= 4*1024**2, "ordinary v14 child FSIZE limits")
    need(0 < observed["NOFILE"][0] <= 64 and 0 < observed["NOFILE"][1] <= 64,
         "ordinary v14 child NOFILE limits")
    affinity = sorted(os.sched_getaffinity(0))
    nice = os.getpriority(os.PRIO_PROCESS, 0)
    need(len(affinity) == 1 and nice >= 15, "ordinary v14 affinity and nice")
    return {"limits": observed, "affinity": affinity, "nice": nice}

def main():
    global INPUT, OUT, W, BIAS, GAMMA, DELTA, D, B_L1, TANH
    need(len(sys.argv) == 2 and len(sys.argv[1]) == 64,
         "one exact frozen protocol SHA argument")
    INPUT = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"]).resolve()
    OUT = Path.cwd().resolve()
    need(INPUT.is_dir() and OUT != INPUT, "private input/output separation")
    proto_path = INPUT/"PROTOCOL_FROZEN.json"
    need(proto_path.is_file() and not proto_path.is_symlink(), "regular frozen protocol")
    raw = proto_path.read_bytes()
    need(sha(raw) == sys.argv[1], "exact frozen protocol identity")
    P = parse_json(raw)
    need(P["schema"] == SCHEMA and P["scientific_key"] == KEY, "fixed key/schema")
    need(set(P["inputs"]) == {"BP4"}, "sole mathematical data input is fixed BP4")
    need(P["inputs"]["BP4"] == {
        "name": "BP4.safetensors", "bytes": 17592,
        "sha256": "1bdaf05d66424bf5659a4f3fe9bad4a185aec1ae4bb38b5bee97bca8fe05b134"
    }, "exact complete checkpoint pin")
    need(set(P["sources"]) == {"worker", "rigorous_tanh", "original_head_reference"},
         "exact source bundle")
    need(P["sources"]["worker"]["name"] == "worker.py" and
         Path(__file__).resolve() == INPUT/"worker.py", "pinned worker entry path")
    need(P["sources"]["rigorous_tanh"] == {
        "name": "rigorous_tanh.py", "bytes": 4222,
        "sha256": "8124fd99f8cb1c1a4116c99ab55b65cf7c37bdb0021b1c05e6d7a0cd99863ea1"
    }, "previously reviewed rational helper unchanged")
    need(P["sources"]["original_head_reference"] == {
        "name": "joint_deploy.py", "bytes": 4445,
        "sha256": "c91ef40c484000e2a2b923425467c03fbbfb4e15a1f54856f6c850f9242c8e26"
    }, "original raw-head definition unchanged")
    need(P["method"]["name"] == "METHOD_ZH.md", "complete frozen method")
    need(P["math_scope"]["hidden_dimension"] == 48 and
         P["math_scope"]["ordered_pairs"] == [[a,b] for a in range(6)
                                             for b in range(6) if a != b] and
         P["math_scope"]["root_bisections"] == BISECTIONS and
         P["math_scope"]["sqrt_output_bits"] == BITS and
         P["math_scope"]["maximum_unique_tanh_calls"] == MAX_TANH,
         "frozen finite mathematical scope")
    profile = observed_profile()
    claim = {
        "scientific_key": KEY, "protocol_sha256": sha(raw), "pid": os.getpid(),
        "python": sys.version, "machine": platform.machine(),
        "resource_profile_observed": profile, "automatic_retry": False,
        "limits_are_single_process_not_cgroup_or_aggregate": True,
        "actual_model_execution_authorized_by_this_file": False,
        "scope": "new exact-rational mathematics only; no actual head forward",
    }
    save("WSP_CUBE30_EXECUTION_CLAIM.json", claim)
    exit_code = 0
    try:
        specs = list(P["inputs"].values()) + list(P["sources"].values()) + [P["method"]]
        need(len(specs) == 5 and len({s["name"] for s in specs}) == 5,
             "exact five inputs plus separate protocol")
        contents = {s["name"]: read_pin(s) for s in specs}
        need(contents["worker.py"] == Path(__file__).read_bytes(),
             "executing pinned source bytes")
        sys.dont_write_bytecode = True
        helper_path = INPUT/"rigorous_tanh.py"
        spec = importlib.util.spec_from_file_location("_frozen_cube30_tanh", helper_path)
        need(spec is not None and spec.loader is not None, "frozen helper loader")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        need(Path(module.__file__).resolve() == helper_path and
             module.OUTPUT_BITS == 96 and module.INTERNAL_BITS == 128 and
             module.HIGHEST_TAYLOR_DEGREE == 32 and module.MAX_ABS_CENTER == 64,
             "frozen helper proof constants")
        TANH = module.tangent_interval
        W, BIAS, head_words = decode_head(contents["BP4.safetensors"])
        GAMMA, DELTA = BIAS[3], W[3]
        D = sum((abs(v) for v in DELTA), F(0))
        B_L1 = abs(GAMMA)+D
        need(B_L1 == KNOWN_B_L1 and B_L1 < 8 < 700,
             "entire BP4 ideal hidden cube does not hit clip")
        for a in range(6):
            for b in range(6):
                if a != b:
                    one_pair(a, b)
        need(COUNTS["ordered_pairs_completed"] == 30 and
             COUNTS["linear_semantic_pairs"] == 12 and
             COUNTS["terminal_semantic_pairs"] == 6 and
             COUNTS["mixed_semantic_pairs"] == 12, "complete 30-pair semantic coverage")
        need(COUNTS["decoded_head_f32_words"] == 196 and
             COUNTS["ratio_sorts"] <= 3 and COUNTS["ratio_groups_used"] <= 576 and
             COUNTS["stationary_magnitude_queries"] <= 144 and
             COUNTS["stationary_bisection_steps"] <= 4608 and
             COUNTS["exact_sqrt_enclosures"] <= 576 and
             COUNTS["mixed_endpoint_upper_evaluations"] <= 1152,
             "finite proof work caps")
        for s in specs:
            read_pin(s)
        need(proto_path.read_bytes() == raw, "protocol unchanged after mathematics")
        certificate = {
            "schema": "hepta.bp4-global-cube-pair30-certificate.v1",
            "scientific_key": KEY, "protocol_sha256": sha(raw),
            "raw_head_F32_words_hex": head_words, "B_bias": GAMMA,
            "B_projection_weights": list(DELTA), "D": D, "B_L1": B_L1,
            "pairs": PAIR_CERTS, "stationary_magnitude_enclosures": ROOT_RECORDS,
            "tanh_enclosures": [{"argument": z, "lo": ends[0], "hi": ends[1]}
                                 for z, ends in T_CACHE.items()],
            "native_HIA_independent_verification_completed": False,
            "common_raw_score_cube_does_not_assert_per_state_action_legality": True,
            "actual_binary64_head_or_exp_error_bound_supplied": False,
        }
        save("WSP_CUBE30_CERTIFICATE.json.gz", certificate)
        answer = {
            "schema": "hepta.bp4-global-cube-pair30-result.v1",
            "status": "COMPLETE_IDEAL_RAW_CUBE_UPPER_BOUNDS_NO_CANDIDATE",
            "pairs": PAIRS, "counts": COUNTS.copy(), "B_L1": B_L1,
            "scope": "fixed BP4 ideal raw head; independent 48 hidden coordinates in closed [-1,1]",
            "simultaneous_comparison_feasibility_proved": False,
            "shared_weight_realizability_proved": False,
            "actual_FP_impossibility_proved": False, "NDU_quality_proved": False,
            "unit_action_policy_or_parameter_selected": False,
            "input_pins_rechecked_after": True, "outputs": OUTPUTS.copy(),
        }
    except BaseException as exc:
        exit_code = 1
        answer = {
            "schema": "hepta.bp4-global-cube-pair30-result.v1",
            "status": "UNKNOWN_BUDGET_NO_RETRY" if isinstance(exc, BudgetExceeded)
                      else "REJECTED_OR_FAILED_NO_RETRY",
            "error": type(exc).__name__ + ": " + str(exc),
            "traceback": traceback.format_exc(), "counts": COUNTS.copy(),
            "completed_partial_pairs": PAIRS, "partial_is_not_complete": True,
            "infeasibility_or_quality_claim_from_failure": False,
            "outputs_completed_before_failure": OUTPUTS.copy(),
        }
    answer.update({
        "scientific_key": KEY, "protocol_sha256": sha(raw),
        "CPU_seconds": time.process_time()-CPU,
        "wall_seconds": time.monotonic()-START,
        "max_rss_KiB_Linux": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "output_bytes_before_result": WRITTEN, "automatic_retry": False,
        "exit_code": exit_code,
    })
    save("WSP_CUBE30_RESULT.json", answer, check_budget=False)
    print(json.dumps({"status": answer["status"], "counts": COUNTS,
                      "outputs": OUTPUTS, "exit_code": exit_code}, sort_keys=True))
    return exit_code

if __name__ == "__main__":
    sys.exit(main())

