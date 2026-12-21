#!/usr/bin/env python3
"""One fresh anchored data LP child. No neural, VJP, codec or candidate import.

This file is an unexecuted preparation until ROOT launches the frozen PROCESS.
Exact checks certify the represented matrix only. They do not certify its VJP
origin, any actual media quality, or a feasible neural checkpoint.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import struct
import sys
import time
import traceback
import warnings
from fractions import Fraction as F

SCHEMA = "single-highs-ds-video-top8-kappa-child.v1"
GEOMETRY = {"kind": "sum_largest_absolute", "dimension": 48, "k": 8,
            "old_L1_subset": True, "disjoint_basis_required": True,
            "original_radius_multiplier": 1}
LAWS = ("continuous_q", "fine64_q", "legacy_hamilton16")
FORWARDED = {"threads": 1, "parallel": False, "small_matrix_value": 1e-12}
OPTIONS = {
    "maxiter": 10000, "time_limit": 4.0, "presolve": True,
    "dual_feasibility_tolerance": 1e-10,
    "primal_feasibility_tolerance": 1e-10,
    "simplex_dual_edge_weight_strategy": "steepest-devex",
    "disp": False, **FORWARDED,
}
WRAPPERS = {
    "optimize/_linprog_highs.py": (
        17142, "e3dd49b7bf9809018a3346109d681d32961854a67cb4100f0c509d5fdfb5bc63"),
    "optimize/_highspy/_highs_wrapper.py": (
        11294, "c15a943a0985bf716d84b93719d0b2f572e698373655ab0258614b4b2ab67303"),
}
CAPS = {
    "work_cpu_seconds": 12, "work_wall_seconds": 20,
    "publish_cpu_seconds": 15, "publish_wall_seconds": 25,
    "rlimit_cpu_soft": 15, "rlimit_cpu_hard": 16,
    "address_space_bytes": 1073741824, "source_bytes": 131072,
    "input_json_bytes": 65536, "single_input_bytes": 2097152,
    "input_bytes_two_pass_total": 8388608, "single_output_bytes": 1048576,
    "total_output_bytes": 4194304, "checks": 500000,
    "rational_multiply_terms": 38792, "solver_calls": 1,
}
START_CPU, START_WALL = time.process_time(), time.monotonic()
WORK = {"checks": 0, "input_bytes": 0, "unique_A_words": 0,
        "scientific_quality_rows": 0, "exact_scaled_words": 0,
        "scaled_matrix_entries_scanned": 0, "solver_calls": 0,
        "anchor_primal_products": 0, "raw_primal_products": 0,
        "new_primal_products": 0, "weak_dual_products": 0,
        "sparse_basis_norm_products": 0, "coefficient_norm_products": 0,
        "cleanup_rational_divisions": 0, "cleanup_part_words": 0, "rational_multiply_terms": 0}
STATE, ENTRIES, OUTPUT = {}, [], None
TOTAL_OUTPUT_BYTES = 0
READBACK = []


class Limited(RuntimeError):
    pass


def need(condition, label):
    WORK["checks"] += 1
    if WORK["checks"] > CAPS["checks"]:
        raise Limited("fixed check budget")
    if not condition:
        raise ValueError(label)


def clock_check(publishing=False):
    cpu = time.process_time() - START_CPU
    wall = time.monotonic() - START_WALL
    if cpu > CAPS["publish_cpu_seconds" if publishing else "work_cpu_seconds"]:
        raise Limited("fixed data work CPU time")
    if wall > CAPS["publish_wall_seconds" if publishing else "work_wall_seconds"]:
        raise Limited("fixed data work wall time")


def alarm_handler(signum, frame):
    raise Limited("fixed data process alarm or CPU limit")


def canon(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def digest(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode("ascii")
                                    + b"\0" + raw).hexdigest()}


def reject_constant(value):
    raise ValueError("nonfinite JSON number: " + value)


def parse_json(raw):
    return json.loads(raw, parse_constant=reject_constant)


def rational(value):
    return [str(value.numerator), str(value.denominator)]


def fraction(value):
    need(isinstance(value, list) and len(value) == 2
         and all(isinstance(x, str) for x in value), "rational pair syntax")
    n, d = int(value[0]), int(value[1])
    need(d > 0 and max(abs(n).bit_length(), d.bit_length()) <= 8192, "rational bounds")
    answer = F(n, d)
    need(rational(answer) == value, "canonical reduced rational")
    return answer


def word(value):
    need(math.isfinite(value), "finite binary64 word")
    return struct.pack("<d", value).hex()


def words(values):
    return "".join(word(v) for v in values)


def decode_words(encoded, count):
    need(isinstance(encoded, str) and len(encoded) == count * 16, "complete F64 hex length")
    raw = bytes.fromhex(encoded)
    need(raw.hex() == encoded, "canonical lower-case F64 hex")
    result = list(struct.unpack("<" + str(count) + "d", raw))
    need(all(math.isfinite(v) for v in result), "all F64 words finite")
    return result


def exact_float(value, label):
    represented = float(value)
    need(math.isfinite(represented) and F.from_float(represented) == value, label)
    WORK["exact_scaled_words"] += 1
    return represented


def ceil_dyadic(value):
    need(isinstance(value, float) and math.isfinite(value) and value >= 0, "dyadic input")
    if value == 0.0:
        return 1.0, 0
    mantissa, exponent = math.frexp(value)
    power = exponent - 1 if mantissa == 0.5 else exponent
    result = math.ldexp(1.0, power)
    need(math.isfinite(result) and result >= value > result / 2.0, "least upward dyadic")
    return result, power


def read_pinned(path, pin, cap, track=True):
    clock_check()
    need(path.is_file() and not path.is_symlink(), "regular pinned file")
    need(path.stat().st_size <= cap, "input single file cap")
    raw = path.read_bytes()
    WORK["input_bytes"] += len(raw)
    need(WORK["input_bytes"] <= CAPS["input_bytes_two_pass_total"], "input total cap")
    actual = digest(raw)
    need(all(actual[k] == pin[k] for k in ("bytes", "sha256", "git_blob")), "complete file identity")
    if track:
        READBACK.append((path, dict(pin), cap))
    return raw


def write_output(name, raw, publishing=False):
    global TOTAL_OUTPUT_BYTES
    clock_check(publishing)
    need(OUTPUT is not None and Path(name).name == name, "flat output name")
    need(len(raw) <= CAPS["single_output_bytes"], "single output cap")
    need(TOTAL_OUTPUT_BYTES + len(raw) <= CAPS["total_output_bytes"], "total output cap")
    path = OUTPUT / name
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    entry = {"name": name, **digest(raw)}
    ENTRIES.append(entry)
    TOTAL_OUTPUT_BYTES += len(raw)
    return entry


def write_json(name, value, publishing=False):
    return write_output(name, canon(value), publishing)


def mulsum(left, right, category):
    need(len(left) == len(right), "dot-product lengths")
    value = F(0)
    for a, b in zip(left, right):
        value += a * b
        WORK[category] += 1
        WORK["rational_multiply_terms"] += 1
    need(WORK["rational_multiply_terms"] <= CAPS["rational_multiply_terms"], "fixed rational product cap")
    return value


def runtime_admission(cfg):
    need(sys.version_info[:2] == (3, 12), "CPython 3.12 data carrier")
    need(sys.implementation.name == "cpython" and sys.byteorder == "little", "data carrier implementation")
    affinity = cfg["cpu_affinity"]
    need(type(affinity) is list and len(affinity) == 1 and type(affinity[0]) is int
         and 0 <= affinity[0] < 48 and list(sorted(os.sched_getaffinity(0))) == affinity
         and os.getpriority(os.PRIO_PROCESS, 0) == 15, "same ROOT-frozen single CPU and nice15")
    entries = Path("/proc/self/cgroup").read_text("ascii").splitlines()
    unified = [line.split(":", 2)[2] for line in entries if line.startswith("0::")]
    need(len(unified) == 1, "one cgroup v2 placement")
    cg = (Path("/sys/fs/cgroup") / unified[0].lstrip("/")).resolve()
    expected = {"cpu.max": "100000 100000", "memory.max": "1073741824", "memory.swap.max": "0"}
    values = {name: (cg / name).read_text("ascii").strip() for name in expected}
    need(values == expected, "fixed cgroup resource envelope")
    resource.setrlimit(resource.RLIMIT_CPU, (CAPS["rlimit_cpu_soft"], CAPS["rlimit_cpu_hard"]))
    resource.setrlimit(resource.RLIMIT_AS, (CAPS["address_space_bytes"], CAPS["address_space_bytes"]))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (CAPS["single_output_bytes"], CAPS["single_output_bytes"]))
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                 "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
        need(os.environ.get(name) == "1", "single-thread library environment " + name)
    return {"python_version": sys.version, "python_executable": sys.executable,
            "cgroup_cpu_stat_at_admission": (cg / "cpu.stat").read_text("ascii"),
            "affinity": list(affinity), "nice": 15, "cgroup_directory": str(cg), "cgroup_values": values,
            "configured_RLIMIT_CPU": list(resource.getrlimit(resource.RLIMIT_CPU)),
            "configured_RLIMIT_AS": list(resource.getrlimit(resource.RLIMIT_AS))}


def admit(args):
    global OUTPUT
    root = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-video-top8-v1")
    input_path = Path(args.input)
    need(input_path == root / "actual_one" / "lp_request" / "INPUT.json"
         and input_path.resolve() == input_path, "one current parent-created LP request")
    need(input_path.is_file() and not input_path.is_symlink()
         and input_path.stat().st_size <= CAPS["input_json_bytes"], "bounded complete child INPUT")
    raw = input_path.read_bytes()
    WORK["input_bytes"] += len(raw)
    need(hashlib.sha256(raw).hexdigest() == args.input_sha256, "whole generated request pin")
    cfg = parse_json(raw)
    need(cfg["schema"] == SCHEMA + ".input" and cfg["task_root"] == str(root),
         "fixed fresh anchored child identity")
    need(cfg["options"] == OPTIONS and cfg["caps"] == CAPS
         and cfg["method"] == "highs-ds" and cfg["required_scipy_version"] == "1.17.0",
         "unchanged fixed one-LP numerical contract")
    need(cfg["future_actual_endpoint_lambdas"] == [["1", "1"], ["1", "2"], ["1", "4"]],
         "complete prospective real endpoint menu")
    source = Path(__file__).resolve()
    need(source == root / "source" / "solve_anchored_lp.py", "admitted new LP source location")
    read_pinned(source, cfg["source"], CAPS["source_bytes"])
    READBACK.append((input_path, digest(raw), CAPS["input_json_bytes"]))
    item = cfg["model"]
    need(item["relative_path"] == "actual_one/ANCHORED_MODEL.json", "one new current matrix")
    path = root / item["relative_path"]
    need(path.resolve() == path, "current model canonical path")
    body = read_pinned(path, item, CAPS["single_input_bytes"])
    current = parse_json(body)
    need(sys.executable == "/home/qian-qi/HeptaRuntimeTasks/ndu-signed-kappa-lp-deps-v1/venv/bin/python",
         "existing isolated SciPy carrier, no installation into Torch environment")
    runtime = runtime_admission(cfg)
    need(runtime["cgroup_directory"] == cfg["parent_cgroup_directory"], "same admitted parent/child cgroup")
    out = root / "actual_one" / "lp_child"
    need(not out.exists() and not out.is_symlink(), "one exclusive child output, no retry")
    out.mkdir()
    OUTPUT = out
    state = {"schema": SCHEMA + ".admission", "normal": True,
             "input_sha256": args.input_sha256, "source": cfg["source"], "model": item,
             "runtime": runtime, "task_root": str(root), "parent_cgroup_directory": cfg["parent_cgroup_directory"],
             "model_VJP_codec_calls": 0, "new_Gram_reconstruction_in_child": False,
             "source_matrix_produced_by_current_parent_not_historic_saved_A": True}
    STATE["admission"] = state
    write_json("ADMISSION.json", state)
    return cfg, current


def original_model(p, cfg):
    need(p["schema"] == "fresh-video-top8-signed-kappa-LP-data.v1"
         and p["coefficient_geometry"] == GEOMETRY,
         "new top8 coefficient domain on the current represented model")
    need(p["anchor_checkpoint_sha256"] == cfg["anchor_checkpoint_sha256"]
         and type(cfg["anchor_checkpoint_sha256"]) is str and len(cfg["anchor_checkpoint_sha256"]) == 64
         and p["round_context_sha256"] == cfg["round_context_sha256"]
         and type(cfg["round_context_sha256"]) is str and len(cfg["round_context_sha256"]) == 64
         and p["radius"]["round_context_sha256"] == cfg["round_context_sha256"]
         and p["original_theta0_sha256"] == "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8",
         "fixed current anchor and unchanged total-radius origin")
    need(p["new_VJP_rows"] == 48 and p["new_Gram_contractions"] == 2304
         and p["saved_old_A_or_old_VJP_reused"] is False
         and p["current_anchor_is_shared_across_all_rows"] is True
         and p["no_added_baseline_nonregression_rows"] is True,
         "current source scope, not an independent VJP or Gram proof")
    matrix = decode_words(p["unique_A_f64_hex"], 2304)
    WORK["unique_A_words"] = len(matrix)
    unique = [[F.from_float(v) for v in matrix[48*i:48*(i+1)]] for i in range(48)]
    rows = p["scientific_quality_rows"]
    need(len(rows) == 96 and len(p["basis"]) == 48, "all original quality and fresh basis positions")
    a_rows, exact_d, upper_d, zero_flags, labels = [], [], [], [], []
    floors = {}
    for i, row in enumerate(rows):
        clock_check()
        law = LAWS[i // 32]
        context, mode = (i % 32) // 4, i % 4
        index = None if mode == 0 else 6*context + 2*(mode-1) + int(law == LAWS[2])
        need((row["ordinal"], row["law"], row["context"], row["modality"])
             == (i, law, context, mode) and row["unique_gradient_row"] == index,
             "unchanged complete original row mapping")
        need(row["original_scientific_row_retained"] is True, "retain every original scientific coordinate")
        q0, kappa = fraction(row["anchor_quality"]), fraction(row["kappa"])
        need(0 <= q0 <= 1 and 0 <= kappa <= 1, "current actual quality range")
        key = (context, mode)
        if key not in floors:
            floors[key] = kappa
        need(floors[key] == kappa, "one original kappa per context/modality")
        delta = kappa-q0
        need(delta == fraction(row["signed_exact_target_deficit"]), "current exact signed deficit")
        upper = decode_words(row["represented_deficit_f64_hex"], 1)[0]
        represented = F.from_float(upper)
        need(represented >= delta and F.from_float(math.nextafter(upper, -math.inf)) < delta,
             "least upward F64 endpoint of current signed deficit")
        a = [F(0)]*48 if index is None else unique[index]
        magnitude = max(map(abs, a))
        support = max(magnitude, sum(map(abs, a), F(0))/8)
        redundant = represented <= -support
        need(redundant == row["solver_zero_replacement"]
             == row["redundant_on_top8_ball_and_nonnegative_t"], "exact top8 zero-row screening")
        need(fraction(row["row_coefficient_linf_exact"]) == magnitude
             and fraction(row["row_coefficient_top8_support_exact"]) == support
             and fraction(row["upward_representation_error"]) == represented-delta,
             "complete row metadata re-evaluated")
        need(row["fine_uses_continuous_proposal_only"] == (law == LAWS[1]), "fine proxy is declared separately")
        if mode == 0:
            need(q0 == kappa == 1 and index is None and redundant, "text equality retained")
        a_rows.append(a); exact_d.append(delta); upper_d.append(represented); zero_flags.append(redundant)
        labels.append({"ordinal": i, "law": law, "context": context, "modality": mode,
                       "unique_gradient_row": index, "zero_solver_replacement": redundant,
                       "kappa": rational(kappa), "anchor_quality": rational(q0)})
        WORK["scientific_quality_rows"] += 1
    full_basis_pin = p["provenance"]["fresh_basis_file"]
    need(full_basis_pin["name"] == "FRESH_BASIS_AND_MATRIX.json"
         and type(full_basis_pin["bytes"]) is int and 0 < full_basis_pin["bytes"] <= 8 << 20
         and len(full_basis_pin["sha256"]) == 64,
         "compact model binds separate complete basis report; child does not replay it")
    need(p["anchor_checkpoint_sha256"]
         == "acac681858970a22da8d23e1b706f783a628e9c4dc1eb32f150f41bed1d9dab6"
         and p["filter_reference_checkpoint_sha256"] == cfg["filter_reference_checkpoint_sha256"]
         == "129e5fc1c5f1f4ac826e8fc4c42512902f59814a2d95afcb1d566dbfcb6d2f38"
         and p["proposal_origin_is_retained_reference"] is False
         and p["old_empirical_reserve_reused"] is False,
         "all current coefficients and signed deficits use full93; filter alone uses quarter")
    rho_numerator = p["radius"]["remaining_radius_numerator"]
    need(type(rho_numerator) is int and 1 <= rho_numerator <= 127, "bounded integer radius numerator")
    rho = F(rho_numerator, 1024)
    need(0 < rho <= F(127,1024), "bounded positive original-ball allowance")
    used = set()
    for i, entry in enumerate(p["basis"]):
        pixel, shift = entry["video_output_row"], entry["basis_shift"]
        need(type(pixel) is int and 0 <= pixel < 12288 and entry["row"] == i
             and type(shift) is int and 0 <= shift <= 32,
             "48 fixed sparse video rows and finite uniform scale menu")
        expected_indices = list(range(618227+16*pixel,618227+16*(pixel+1)))+[814835+pixel]
        need(entry["indices"] == expected_indices and not (used & set(expected_indices)),
             "complete disjoint 16-weight-plus-bias column support")
        used.update(expected_indices)
        basis = decode_words(entry["basis_f64_hex"],17)
        bf = list(map(F.from_float,basis))
        norm2 = mulsum(bf,bf,"sparse_basis_norm_products")
        need(any(v != 0 for v in basis)
             and norm2 == fraction(entry["represented_basis_squared_norm"]) <= rho*rho
             and fraction(entry["nominal_L2_radius"]) == rho
             and entry["box_bound_exact"] is True
             and entry["column_scaling_uniform_not_coordinate_headroom_multiplication"] is True,
             "actual represented sparse norm; saved box proof remains parent provenance")
    need(len(used) == 816 and WORK["sparse_basis_norm_products"] == 816,
         "complete fixed 48 by 17 exact squared-norm products")
    zero_c = [0.0]*48
    changes = [mulsum(a, [F(0)]*48, "anchor_primal_products") for a in a_rows]
    need(changes == [F(0)]*96, "complete explicit current-zero-coefficient witness")
    t0, bar_t0 = max(F(0), max(exact_d)), max(F(0), max(upper_d))
    return {"unique": unique, "unique_words": matrix, "a": a_rows, "d": exact_d, "dbar": upper_d,
            "zero": zero_flags, "labels": labels, "t0": t0, "bar_t0": bar_t0,
            "anchor_c": zero_c, "anchor_required": t0, "anchor_upper_required": bar_t0,
            "anchor_changes": changes, "basis": p["basis"]}


def prepare_lp(original):
    bar_t0 = original["bar_t0"]
    gamma, exponent = ceil_dyadic(float(bar_t0))
    gamma_q = F.from_float(gamma)
    need(gamma_q >= bar_t0 and (bar_t0 == 0 or gamma_q < 2*bar_t0), "gamma from tbar0 only")
    tau0 = exact_float(bar_t0/gamma_q, "exact feasible tau anchor")
    need(0 <= tau0 <= 1 and (bar_t0 == 0 or tau0 > 0.5), "nonzero tau0 away from zero")
    scaled_unique = [[exact_float(x/gamma_q, "exact A/gamma") for x in row] for row in original["unique"]]
    raw_rows, rhs, labels = [], [], []
    for i, (a, d, is_zero) in enumerate(zip(original["a"], original["dbar"], original["zero"])):
        clock_check()
        if is_zero:
            row, b = [0.0]*98, 0.0
        else:
            idx = original["labels"][i]["unique_gradient_row"]
            aa = [0.0]*48 if idx is None else scaled_unique[idx]
            row = list(aa) + [0.0]*49 + [1.0]
            b = exact_float(d/gamma_q, "exact retained RHS/gamma")
        raw_rows.append(row); rhs.append(b); labels.append(["signed_quality", i])
    for j in range(48):
        row = [0.0]*98; row[48+j] = 1.0
        raw_rows.append(row); rhs.append(0.0); labels.append(["r_nonnegative", j])
    for j in range(48):
        for sign in (-1.0, 1.0):
            row = [0.0]*98
            row[j], row[48+j], row[96] = sign, 1.0, 1.0
            raw_rows.append(row); rhs.append(0.0)
            labels.append(["r_plus_s_minus_c" if sign < 0 else "r_plus_s_plus_c", j])
    row = [0.0]*98; row[96] = 1.0
    raw_rows.append(row); rhs.append(0.0); labels.append(["s_nonnegative", 0])
    raw_rows.append([0.0]*48+[-1.0]*48+[-8.0,0.0])
    rhs.append(-1.0); labels.append(["top8_budget", 0])
    raw_rows.append([0.0]*97+[1.0]); rhs.append(0.0); labels.append(["tau_nonnegative", 0])
    raw_rows.append([0.0]*97+[-1.0]); rhs.append(-tau0); labels.append(["tau_upper", 0])
    need(len(raw_rows) == len(rhs) == 244 and all(len(row) == 98 for row in raw_rows),
         "fixed 244 by 98 complete top8 system")
    rows, right, divisors, descriptions, small = [], [], [], [], []
    threshold = F.from_float(OPTIONS["small_matrix_value"])
    for i, (raw, b) in enumerate(zip(raw_rows, rhs)):
        clock_check()
        peak = max(map(abs, raw))
        divisor, power = ceil_dyadic(peak)
        scale = F.from_float(divisor)
        row = [exact_float(F.from_float(v)/scale, "exact dyadic row entry") for v in raw]
        value = exact_float(F.from_float(b)/scale, "exact dyadic RHS entry")
        need(max(map(abs, row)) <= 1 and abs(value) <= 1, "full scaled row and RHS in unit range")
        for j, v in enumerate(row):
            WORK["scaled_matrix_entries_scanned"] += 1
            if v != 0.0 and abs(F.from_float(v)) <= threshold:
                small.append([i, j])
        rows.append(row); right.append(value); divisors.append(scale)
        descriptions.append({"ordinal": i, "label": labels[i], "divisor": rational(scale),
                             "divisor_f64_hex": word(divisor), "pow2_exponent": power,
                             "unscaled_infinity_norm_f64_hex": word(peak)})
    anchor = [F(0)]*97+[F.from_float(tau0)]
    need(all(F.from_float(row[97])*anchor[97] >= F.from_float(b)
             for row, b in zip(rows, right)), "exact complete top8 zero anchor")
    report = {"schema": SCHEMA + ".system", "variables": 98, "rows": 244,
        "scientific_quality_positions": original["labels"],
        "gamma_original_units": rational(gamma_q), "gamma_f64_hex": word(gamma),
        "gamma_pow2_exponent": exponent, "gamma_rule": "ceil_pow2(tbar0); zero maps to one",
        "tau0_f64_hex": word(tau0), "original_t0_exact": rational(original["t0"]),
        "original_t0_upper_F64": rational(bar_t0),
        "unique_A_f64_hex": words(original["unique_words"]),
        "scaled_unique_A_f64_hex": words([v for row in scaled_unique for v in row]),
        "exact_signed_d": [rational(v) for v in original["d"]],
        "upper_F64_d": [rational(v) for v in original["dbar"]],
        "row_descriptions": descriptions, "G_f64_hex": words([v for row in rows for v in row]),
        "h_f64_hex": words(right), "inequality": "G*x >= h; scipy receives -G*x <= -h",
        "variable_order": "c[48],r[48],s,tau", "scipy_bounds": "98 copies of (None,None)",
        "objective_f64_hex": words([0.0]*97+[1.0]),
        "zero_replaced_quality_rows": [i for i, z in enumerate(original["zero"]) if z],
        "small_matrix_value_f64_hex": word(OPTIONS["small_matrix_value"]),
        "nonzero_scaled_entries_at_or_below_small_matrix_value": small,
        "small_entry_scan_includes_all_244_by_98_entries_and_tau_column": True,
        "small_entries_removed_by_this_producer": 0,
        "HiGHS_may_treat_those_entries_as_zero": True,
        "finite_solver_trajectory_changed_with_coefficient_geometry": True,
        "new_anchor_and_fresh_proxy_matrix_not_reused_from_previous_round": True,
        "coefficient_geometry": dict(GEOMETRY),
        "old_L1_domain_is_subset": True, "same_48_basis_scales_and_original_radius_rule": True,
        "current_zero_model_upper_exact": rational(original["anchor_required"]),
        "current_zero_model_upper_upper_F64": rational(original["anchor_upper_required"])}
    STATE["system"] = report
    write_json("LP_SYSTEM.json", report)
    return rows, right, divisors, gamma_q


def returned_vector(value, count):
    if value is None:
        return {"available": False, "f64_hex": None, "finite": False}, None
    values = [float(v) for v in value]
    need(len(values) == count, "fixed numerical vector dimension")
    raw = struct.pack("<" + str(count) + "d", *values)
    return {"available": True, "f64_hex": raw.hex(),
            "finite": all(math.isfinite(v) for v in values)}, values


def solve_once(rows, rhs, cfg):
    clock_check()
    import numpy as np
    import scipy
    from scipy.optimize import linprog
    from scipy.optimize import OptimizeWarning

    need(scipy.__version__ == "1.17.0", "pinned SciPy version")
    need(np.__version__ == "1.26.4" and np.dtype(np.float64).itemsize == 8
         and np.finfo(np.float64).nmant == 52, "pinned isolated NumPy binary64")
    wrapper_records = []
    for relative, (size, sha) in WRAPPERS.items():
        path = Path(scipy.__file__).resolve().parent / relative
        body = path.read_bytes()
        WORK["input_bytes"] += len(body)
        need(len(body) == size and hashlib.sha256(body).hexdigest() == sha, "official 1.17.0 Python wrapper")
        wrapper_records.append({"relative_path": relative, **digest(body)})
    need(WORK["input_bytes"] <= CAPS["input_bytes_two_pass_total"], "runtime wrapper input cap")
    need("torch" not in sys.modules and "jax" not in sys.modules, "no neural framework imports")
    matrix = -np.array(rows, dtype=np.float64)
    bound = -np.array(rhs, dtype=np.float64)
    objective = np.array([0.0]*97+[1.0], dtype=np.float64)
    need(matrix.shape == (244, 98) and bound.shape == (244,), "complete linprog operand shapes")
    need(matrix.tobytes(order="C") == struct.pack("<23912d", *[-v for r in rows for v in r])
         and bound.tobytes() == struct.pack("<244d", *[-v for v in rhs]), "exact numerical matrix delivery")
    clock_check()
    start_cpu, start_wall = time.process_time(), time.monotonic()
    need(WORK["solver_calls"] == 0, "single solver call before dispatch")
    WORK["solver_calls"] += 1
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = linprog(objective, A_ub=matrix, b_ub=bound,
                         bounds=[(None, None)]*98, method="highs-ds", options=dict(OPTIONS))
    elapsed_cpu, elapsed_wall = time.process_time()-start_cpu, time.monotonic()-start_wall
    warning_records = [{"category": item.category.__name__, "message": str(item.message)}
                       for item in caught]
    expected = "Unrecognized options detected: " + str(FORWARDED) + ". These will be passed to HiGHS verbatim."
    options_pass = (len(warning_records) == 1
                    and warning_records[0] == {"category": "OptimizeWarning", "message": expected})
    x_report, x = returned_vector(getattr(result, "x", None), 98)
    sections, values = {}, {}
    for name, count in (("ineqlin", 244), ("eqlin", 0), ("lower", 98), ("upper", 98)):
        part = getattr(result, name, None)
        sections[name] = {}
        values[name] = {}
        for field in ("residual", "marginals"):
            obj = None if part is None else getattr(part, field, None)
            record, array = returned_vector(obj, count)
            sections[name][field] = record
            values[name][field] = array
    status = int(result.status)
    need(status in (0, 1, 2, 3, 4), "documented SciPy termination status")
    fun = None if result.fun is None else float(result.fun)
    eligible = (status == 0 and bool(result.success) and options_pass
                and x_report["available"] and x_report["finite"])
    numerical = {"schema": SCHEMA + ".numerical", "method": "highs-ds", "solver_calls": 1,
        "scipy_version": scipy.__version__, "numpy_version": np.__version__,
        "official_python_wrapper_identities": wrapper_records,
        "installed_compiled_wheel_identity_is_ROOT_dependency_admission_not_reproved_here": True,
        "options": dict(OPTIONS), "warnings": warning_records,
        "only_expected_option_forwarding_warning": options_pass,
        "status": status, "success": bool(result.success), "message": str(result.message),
        "nit": int(result.nit or 0), "crossover_nit": int(getattr(result, "crossover_nit", 0) or 0),
        "fun_f64_hex": None if fun is None else struct.pack("<d", fun).hex(),
        "x": x_report, "sections": sections,
        "call_cpu_seconds": elapsed_cpu, "call_wall_seconds": elapsed_wall,
        "eligible_finite_numerical_primal": eligible,
        "candidate_eligibility_requires_numeric_optimal_and_valid_options": True,
        "pinned_wrapper_nonoptimal_LP_x_is_None_no_incumbent_invented": True,
        "numerical_optimal_does_not_certify_full_original_A_or_actual_quality": True,
        "SciPy_marginals_are_derivatives_of_tau_objective_wrt_negative_scaled_RHS": True}
    STATE["numerical"] = numerical
    write_json("NUMERICAL.json", numerical)
    clock_check()
    return numerical, x, values["ineqlin"]["marginals"]


def cleanup(x):
    original = x[:48]
    targets0 = [F.from_float(v) for v in original]
    order0 = sorted(range(48), key=lambda j: (-abs(targets0[j]), j))
    total = sum((abs(targets0[j]) for j in order0[:8]), F(0))
    divisor = max(F(1), total)
    coefficients, proofs, underflow = [], [], []
    for i, value in enumerate(targets0):
        target = value/divisor
        WORK["cleanup_rational_divisions"] += 1
        magnitude = abs(target)
        converted_abs = float(magnitude)
        need(math.isfinite(converted_abs) and converted_abs >= 0, "finite coefficient magnitude")
        if F.from_float(converted_abs) > magnitude:
            converted_abs = math.nextafter(converted_abs, 0.0)
        next_up = math.nextafter(converted_abs, math.inf)
        need(F.from_float(converted_abs) <= magnitude <= F.from_float(next_up),
             "directed magnitude conversion toward zero")
        converted = math.copysign(converted_abs, original[i])
        if value != 0 and converted == 0:
            underflow.append(i)
        need(abs(F.from_float(converted)) <= magnitude
             and (converted == 0 or (converted > 0) == (value > 0)),
             "signed cleanup preserves direction and cannot increase absolute target")
        coefficients.append(converted)
        proofs.append({"index": i, "exact_target": rational(target),
                       "represented": rational(F.from_float(converted)),
                       "represented_f64_hex": word(converted),
                       "absolute_next_away_from_zero": rational(F.from_float(next_up))})
        WORK["cleanup_part_words"] += 1
    cf = list(map(F.from_float, coefficients))
    order = sorted(range(48), key=lambda j: (-abs(cf[j]), j))
    top8 = sum((abs(cf[j]) for j in order[:8]), F(0))
    l1 = sum(map(abs, cf), F(0))
    l2_squared = mulsum(cf, cf, "coefficient_norm_products")
    s = abs(cf[order[7]])
    rr = [max(F(0), abs(v)-s) for v in cf]
    need(top8 <= 1 and l2_squared <= 1, "exact represented top8 and Euclidean coefficient domain")
    need(s >= 0 and all(r >= 0 and r+s-v >= 0 and r+s+v >= 0 for r, v in zip(rr, cf))
         and sum(rr, F(0))+8*s == top8, "exact auxiliary top8 primal witness")
    return coefficients, {"schema": SCHEMA + ".cleanup",
        "raw_signed_coefficients_f64_hex": words(original),
        "raw_top8": rational(total), "normalizer": rational(divisor),
        "raw_abs_order": order0, "cleaned_abs_order": order,
        "directed_conversion_proofs": proofs, "nonzero_to_signed_zero_indices": underflow,
        "coefficients_f64_hex": words(coefficients),
        "exact_coefficient_top8": rational(top8), "exact_coefficient_l1_diagnostic": rational(l1),
        "exact_coefficient_l2_squared": rational(l2_squared),
        "exact_auxiliary_s": rational(s), "exact_auxiliary_r": [rational(v) for v in rr],
        "coefficient_geometry": dict(GEOMETRY), "cleanup_rational_divisions": 48,
        "cleaning_does_not_preserve_quality_feasibility_without_rechecking": True}


def certify(original, rows, rhs, divisors, gamma, numerical, x, marginals):
    clock_check()
    raw_feasibility = None
    if x is not None and all(math.isfinite(v) for v in x):
        xf = list(map(F.from_float, x))
        residuals = [mulsum(list(map(F.from_float, row)), xf, "raw_primal_products") - F.from_float(b)
                     for row, b in zip(rows, rhs)]
        raw_feasibility = {"scaled_244_residuals_exact": [rational(v) for v in residuals],
                           "minimum_residual_exact": rational(min(residuals)),
                           "all_244_full_represented_rows_pass": min(residuals) >= 0,
                           "binary64_solver_fun_not_used_as_primal_certificate": True}
    candidate, cleaning, candidate_info = None, None, None
    if numerical["eligible_finite_numerical_primal"]:
        candidate, cleaning = cleanup(x)
        cf = list(map(F.from_float, candidate))
        changes = [mulsum(a, cf, "new_primal_products") for a in original["a"]]
        need(len(changes) == 96, "all original candidate quality positions")
        required = max(F(0), max(d-v for d, v in zip(original["d"], changes)))
        bar_required = max(F(0), max(d-v for d, v in zip(original["dbar"], changes)))
        candidate_info = {
            "quality_changes_exact": [rational(v) for v in changes],
            "t_required_exact_rhs": rational(required),
            "t_required_upper_F64_rhs": rational(bar_required),
            "tau_required_exact_rhs": rational(required/gamma),
            "tau_required_upper_F64_rhs": rational(bar_required/gamma),
            "exact_rhs_original_t_bound_pass": required <= original["t0"],
            "upper_F64_rhs_original_t_bound_pass": bar_required <= original["bar_t0"],
            "exact_required_zero": required == 0,
            "upper_F64_required_zero": bar_required == 0,
            "quality_row_residuals_at_required_exact_t":
                [rational(v+required-d) for v, d in zip(changes, original["d"])],
            "quality_row_residuals_at_required_upper_F64_t":
                [rational(v+bar_required-d) for v, d in zip(changes, original["dbar"])],
            "proxy_flags_do_not_veto_later_three_endpoint_actual_assessment": True}
    dual_available = (marginals is not None and len(marginals) == 244
                      and all(math.isfinite(v) for v in marginals)
                      and numerical["only_expected_option_forwarding_warning"])
    raw_weights = []
    for i in range(96):
        if not dual_available or original["zero"][i]:
            value = F(0)
        else:
            value = max(F(0), -F.from_float(marginals[i]))/divisors[i]
        raw_weights.append(value)
    normalizer = max(F(1), sum(raw_weights, F(0)))
    weights = [v/normalizer for v in raw_weights]
    need(all(v >= 0 for v in weights) and sum(weights, F(0)) <= 1, "valid exact weak-dual weights")
    transpose = [mulsum(weights, [a[j] for a in original["a"]], "weak_dual_products")
                 for j in range(48)]
    infinity_support = max(map(abs, transpose))
    cube_support = sum(map(abs, transpose), F(0))/8
    z = max(infinity_support, cube_support)
    wd = mulsum(weights, original["d"], "weak_dual_products")
    wbar = mulsum(weights, original["dbar"], "weak_dual_products")
    lower, bar_lower = max(F(0), wd-z), max(F(0), wbar-z)
    uppers = [("zero_anchor", original["t0"]),
              ("current_zero_reference", original["anchor_required"])]
    bar_uppers = [("zero_anchor", original["bar_t0"]),
                  ("current_zero_reference", original["anchor_upper_required"])]
    if candidate_info is not None:
        uppers.append(("new_cleaned_coefficient", fraction(candidate_info["t_required_exact_rhs"])))
        bar_uppers.append(("new_cleaned_coefficient", fraction(candidate_info["t_required_upper_F64_rhs"])))
    upper_label, upper = min(uppers, key=lambda item: item[1])
    bar_upper_label, bar_upper = min(bar_uppers, key=lambda item: item[1])
    need(0 <= lower <= upper <= original["t0"]
         and 0 <= bar_lower <= bar_upper <= original["bar_t0"], "exact original-unit primal/weak-dual brackets")
    errors = [b-d for d, b in zip(original["d"], original["dbar"])]
    need(all(v >= 0 for v in errors), "upper RHS monotonicity")
    report = {"schema": SCHEMA + ".exact_certificate",
        "scope": "same freshly supplied represented A and signed d; not neural/media feasibility",
        "quality_positions": original["labels"], "raw_scaled_primal": raw_feasibility,
        "cleanup": cleaning, "candidate": candidate_info,
        "coefficient_file_available": candidate is not None,
        "current_zero_reference_coefficients_f64_hex": words(original["anchor_c"]),
        "current_zero_quality_changes_exact": [rational(v) for v in original["anchor_changes"]],
        "raw_quality_dual_weights": [rational(v) for v in raw_weights],
        "weak_dual_normalizer": rational(normalizer),
        "weak_dual_weights": [rational(v) for v in weights],
        "weak_dual_weights_sum": rational(sum(weights, F(0))),
        "weak_dual_A_transpose_weights": [rational(v) for v in transpose],
        "weak_dual_z": rational(z),
        "weak_dual_infinity_support": rational(infinity_support),
        "weak_dual_cube_support": rational(cube_support),
        "weak_dual_support_rule": "max(norm_inf(A_transpose_w), norm_1(A_transpose_w)/8)",
        "coefficient_geometry": dict(GEOMETRY),
        "weak_dual_weighted_exact_d": rational(wd),
        "weak_dual_weighted_upper_F64_d": rational(wbar),
        "weak_dual_marginals_available": dual_available,
        "dual_rule": "max(-marginal,0)/row_divisor; screen->0; divide by max(1,sum)",
        "gamma_factor_in_raw_weight": "none: objective tau and original-unit conversion cancel",
        "tau_upper_and_other_marginals_are_not_claimed_as_an_optimal_original_dual": True,
        "original_exact_model_optimum_interval": [rational(lower), rational(upper)],
        "original_exact_model_gap_upper": rational(upper-lower),
        "original_exact_upper_witness": upper_label,
        "upper_F64_model_optimum_interval": [rational(bar_lower), rational(bar_upper)],
        "upper_F64_model_gap_upper": rational(bar_upper-bar_lower),
        "upper_F64_upper_witness": bar_upper_label,
        "all_exact_primal_upper_witnesses": [[name, rational(v)] for name, v in uppers],
        "all_upper_F64_primal_upper_witnesses": [[name, rational(v)] for name, v in bar_uppers],
        "rhs_upward_errors": [rational(v) for v in errors],
        "maximum_rhs_upward_error": rational(max(errors)),
        "rhs_value_comparison_theorem": "P_exact <= P_upper <= P_exact + max(upward_error)",
        "exact_zero_gap_is_the_only_exact_optimality_claim_for_this_represented_model": upper == lower,
        "infeasible_neural_or_true_quality_claimed": False,
        "real_neural_quality_gates_or_thetaF_evaluated": False,
        "VJP_norm_Gram_and_full_direction_origin_reproved": False,
        "actual_endpoints_are_a_separate_frozen_followup_not_performed_here": True}
    STATE["certificate"] = report
    write_json("CERTIFICATE.json", report)
    coefficient_bytes = b"" if candidate is None else struct.pack("<48d", *candidate)
    exported = write_output("COEFFICIENTS.f64le", coefficient_bytes)
    return candidate is not None, report, exported


def finish_success(cfg, original, numerical, certificate, exported, available):
    for path, pin, cap in READBACK:
        read_pinned(path, pin, cap, track=False)
    clock_check()
    need(WORK["unique_A_words"] == 2304 and WORK["scientific_quality_rows"] == 96
         and WORK["scaled_matrix_entries_scanned"] == 23912 and WORK["solver_calls"] == 1,
         "fixed full data and single-solve menu")
    need(WORK["anchor_primal_products"] == 4608 and WORK["weak_dual_products"] == 4800
         and WORK["sparse_basis_norm_products"] == 816,
         "full reference and weak-dual products")
    if available:
        need(WORK["new_primal_products"] == 4608 and WORK["raw_primal_products"] == 23912
             and WORK["cleanup_part_words"] == 48 and WORK["cleanup_rational_divisions"] == 48
             and WORK["coefficient_norm_products"] == 48 and WORK["rational_multiply_terms"] == 38792,
             "complete finite-candidate exact work")
    else:
        need(WORK["new_primal_products"] == 0 and WORK["cleanup_part_words"] == 0
             and WORK["cleanup_rational_divisions"] == 0 and WORK["coefficient_norm_products"] == 0,
             "no candidate fabricated on absent or invalid solver result")
    status = ("COMPLETE_SINGLE_LP_WITH_EXACT_MODEL_WITNESSES" if available
              else "COMPLETE_SINGLE_LP_NO_NUMERICAL_CANDIDATE")
    result = {"schema": SCHEMA + ".result", "status": status, "fixed_menu_completed": True,
        "data_task_normal": True, "numerical_candidate_available": available,
        "solver_status": numerical["status"], "solver_success": numerical["success"],
        "option_forwarding_admission_pass": numerical["only_expected_option_forwarding_warning"],
        "coefficient_artifact": exported, "original_model_gap": certificate["original_exact_model_optimum_interval"],
        "upper_F64_model_gap": certificate["upper_F64_model_optimum_interval"],
        "candidate_proxy_flags": None if not available else {
            "exact_rhs_original_t_bound_pass": certificate["candidate"]["exact_rhs_original_t_bound_pass"],
            "upper_F64_rhs_original_t_bound_pass": certificate["candidate"]["upper_F64_rhs_original_t_bound_pass"]},
        "future_actual_endpoint_lambdas": cfg["future_actual_endpoint_lambdas"],
        "all_three_endpoints_required_before_actual_selection_if_candidate_available": True,
        "no_candidate_means_no_followup_model_run_authorized_by_this_result": not available,
        "thetaF": None, "actual_candidate_accepted": False, "objective_arms": 0,
        "heldout_reads": 0, "Torch_imports": 0, "model_VJP_codec_calls": 0,
        "all48_current_basis_and96_original_kappa_retained": True,
        "new_Gram_or_native_VJP_reconstruction": False,
        "represented_sparse_basis_norms_independently_recomputed": 48,
        "coefficient_geometry": dict(GEOMETRY),
        "old_L1_domain_is_subset_but_not_the_new_constraint": True,
        "box_headroom_and_nullspace_not_independently_recomputed": True,
        "proposal_origin_is_retained_reference": False,
        "thetaF_not_inferred_from_model": True,
        "work": dict(WORK), "input_postimages_match": True}
    runtime = {"schema": SCHEMA + ".runtime", "cpu_seconds": time.process_time()-START_CPU,
               "wall_seconds": time.monotonic()-START_WALL,
               "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
               "timing_origin": "script entry before admission and numerical imports",
                "cgroup_cpu_stat_at_publication": (Path(STATE["admission"]["runtime"]["cgroup_directory"]) / "cpu.stat").read_text("ascii"),
                "parent_counts_child_in_same_cgroup_CPU_budget": True,
               "publication_tail_not_included_in_snapshot": True,
               "work": dict(WORK), "caps": CAPS}
    remaining = CAPS["publish_wall_seconds"]-(time.monotonic()-START_WALL)
    need(remaining > 0, "normal publication time remains")
    signal.setitimer(signal.ITIMER_REAL, remaining)
    write_json("RESULT.json", result, True)
    write_json("RUNTIME.json", runtime, True)
    manifest = {"schema": SCHEMA + ".manifest", "publication_complete": True,
                "data_status": status, "files": list(ENTRIES), "payload_bytes": TOTAL_OUTPUT_BYTES,
                "all_files_created_exclusively": True, "candidate_model_executions": 0}
    write_json("ARTIFACT_MANIFEST.json", manifest, True)
    return result


def failure(error):
    signal.setitimer(signal.ITIMER_REAL, 0)
    remaining = CAPS["publish_wall_seconds"]-(time.monotonic()-START_WALL)
    if remaining > 0:
        signal.setitimer(signal.ITIMER_REAL, remaining)
    info = {"schema": SCHEMA + ".failure", "status": "INCOMPLETE_DATA_LP_PREFIX",
            "error_type": type(error).__name__, "error": str(error),
            "traceback": traceback.format_exc(), "work": dict(WORK),
            "completed_components": list(STATE), "candidate_model_executions": 0,
            "numerical_completion_not_inferred_from_process_failure": True}
    if OUTPUT is None:
        print(canon({**info, "publication_complete": False}).decode("ascii"), end="", flush=True)
        return 1
    try:
        write_json("FAILURE.json", info, True)
        if not any(item["name"] == "RUNTIME.json" for item in ENTRIES):
            write_json("RUNTIME.json", {"schema": SCHEMA + ".runtime",
                "cpu_seconds": time.process_time()-START_CPU, "wall_seconds": time.monotonic()-START_WALL,
                "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
                "work": dict(WORK), "caps": CAPS}, True)
        write_json("ARTIFACT_MANIFEST.json", {"schema": SCHEMA + ".manifest",
            "publication_complete": True, "data_status": info["status"], "files": list(ENTRIES),
            "payload_bytes": TOTAL_OUTPUT_BYTES, "all_files_created_exclusively": True}, True)
        print(canon({"status": info["status"], "publication_complete": True, "exit_code": 1}).decode("ascii"),
              end="", flush=True)
    except Exception as publication_error:
        print(canon({"status": "INCOMPLETE_PUBLICATION_PREFIX", "exit_code": 1,
            "publication_complete": False, "primary_error": str(error),
            "publication_error": str(publication_error), "known_files": list(ENTRIES)}).decode("ascii"),
            end="", flush=True)
    return 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--input-sha256", required=True)
    args = parser.parse_args()
    signal.signal(signal.SIGALRM, alarm_handler)
    signal.signal(signal.SIGXCPU, alarm_handler)
    signal.setitimer(signal.ITIMER_REAL, CAPS["work_wall_seconds"])
    try:
        cfg, data = admit(args)
        original = original_model(data, cfg)
        rows, rhs, divisors, gamma = prepare_lp(original)
        numerical, x, marginals = solve_once(rows, rhs, cfg)
        available, certificate, exported = certify(original, rows, rhs, divisors, gamma, numerical, x, marginals)
        result = finish_success(cfg, original, numerical, certificate, exported, available)
        print(canon({"status": result["status"], "publication_complete": True, "exit_code": 0,
                     "candidate_available": available}).decode("ascii"), end="", flush=True)
        return 0
    except Exception as error:
        return failure(error)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)


if __name__ == "__main__":
    sys.exit(main())
