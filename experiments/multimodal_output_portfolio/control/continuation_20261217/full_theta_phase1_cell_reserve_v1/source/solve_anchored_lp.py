#!/usr/bin/env python3
"""One fresh anchored data LP child. No neural, VJP, codec or candidate import.

This file is an unexecuted preparation until ROOT launches the frozen PROCESS.
Exact checks certify the represented matrix only. They do not certify its VJP
origin, any actual media quality, or a feasible neural checkpoint.
"""
import argparse
import hashlib
import importlib.util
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

SCHEMA = "single-highs-ds-cell-guarded-half-reserve.v1"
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
    "total_output_bytes": 4194304, "checks": 1000000,
    "rational_multiply_terms": 1000000, "solver_calls": 1,
}
START_CPU, START_WALL = time.process_time(), time.monotonic()
WORK = {"checks": 0, "input_bytes": 0, "unique_A_words": 0,
        "scientific_quality_rows": 0, "exact_scaled_words": 0,
        "scaled_matrix_entries_scanned": 0, "solver_calls": 0,
        "anchor_primal_products": 0, "raw_primal_products": 0,
        "new_primal_products": 0, "weak_dual_products": 0,
        "cleanup_part_words": 0, "rational_multiply_terms": 0,
        "cell_compile_products": 0, "cell_guard_rows": 0, "new_cell_primal_products": 0,
        "media_calibration_products": 0, "publication_checks": 0}
STATE, ENTRIES, OUTPUT = {}, [], None
TOTAL_OUTPUT_BYTES = 0
READBACK = []
CELL = None
PUBLISHING = False


class Limited(RuntimeError):
    pass


def need(condition, label):
    key = "publication_checks" if PUBLISHING else "checks"
    WORK[key] += 1
    if WORK[key] > (10000 if PUBLISHING else CAPS["checks"]):
        raise Limited("fixed publication check budget" if PUBLISHING else "fixed check budget")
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
    global OUTPUT, CELL
    root = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-cell-reserve-v1")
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
    kernel = root / "source" / "exact_cell_model.py"
    read_pinned(kernel, cfg["cell_kernel_source"], CAPS["source_bytes"])
    spec = importlib.util.spec_from_file_location("_ndu_cell_exact", kernel)
    need(spec is not None and spec.loader is not None, "pinned standard-library cell kernel")
    CELL = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(CELL)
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


def quality_model(p, cfg):
    need(p["schema"] == "fresh-joint-F64-cell-reserve-LP-data.v1",
         "new current anchored represented model")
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
        redundant = represented <= -magnitude
        need(redundant == row["solver_zero_replacement"]
             == row["redundant_on_L1_ball_and_nonnegative_t"], "exact valid zero-row screening")
        need(fraction(row["row_coefficient_linf_exact"]) == magnitude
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
    for i, entry in enumerate(p["basis"]):
        exponent, shift = entry["normalization_exponent"], entry["basis_shift"]
        need(entry["row"] == i and type(exponent) is int and -1074 <= exponent <= 1024
             and type(shift) is int and 0 <= shift <= 20,
             "complete integer normalization and scaled-basis provenance")
        need(entry["text_projection_before_exact_norm_and_scale"] is True
             and len(entry["source_gradient_sha256"]) == 64
             and entry["rounded_scaled_basis_norm_is_not_Q"] is True
             and entry["full_record_in_pinned_basis_report"] is True
             and entry["represented_v_grid_denominator_power"] == 2148,
             "declared masked F64 column, not an independent norm/VJP reconstruction")
    zero_c = [0.0]*48
    changes = [mulsum(a, [F(0)]*48, "anchor_primal_products") for a in a_rows]
    need(changes == [F(0)]*96, "complete explicit current-zero-coefficient witness")
    t0, bar_t0 = max(F(0), max(exact_d)), max(F(0), max(upper_d))
    return {"unique": unique, "unique_words": matrix, "a": a_rows, "d": exact_d, "dbar": upper_d,
            "zero": zero_flags, "labels": labels, "t0": t0, "bar_t0": bar_t0,
            "anchor_c": zero_c, "anchor_required": t0, "anchor_upper_required": bar_t0,
            "anchor_changes": changes, "basis": p["basis"]}



def upward_float(value):
    result = float(value)
    need(math.isfinite(result), "finite original-unit bound")
    if F.from_float(result) < value:
        result = math.nextafter(result, math.inf)
    need(math.isfinite(result) and F.from_float(result) >= value
         and F.from_float(math.nextafter(result, -math.inf)) < value,
         "least upward original-unit binary64")
    return result


def original_model(p, cfg):
    original = quality_model(p, cfg)
    body = p["cell_reserve"]
    need(body["schema"] == "cell-reserve-parent-pinned-projection.v1"
         and body["anchor_checkpoint_sha256"] == CELL.ANCHOR
         and p["anchor_checkpoint_sha256"] == CELL.ANCHOR
         and body["quality_semantics"] == "fixed-anchor-Hamilton-leaf-mass",
         "same accepted partial point and new legacy quality-only derivative")
    sources = body["sources"]
    need(sources["historical288"]["git_blob"] == CELL.CALIBRATION_GIT
         and sources["focus36"]["git_blob"] == CELL.FOCUS_GIT
         and sources["old_direction"]["sha256"] ==
             "e74b55fd14c67fcfabfd37e7f0342b5908407c5ca8128ce6f10ab881c4d0968f"
         and sources["old_direction"]["bytes"] == 6616984,
         "explicit complete parent-authenticated source pins, no fabricated report wrapper")
    saved = body["historical_buffer_rows"]
    need(len(saved) == 96, "complete projected historical coordinate list")
    for i, (row, label) in enumerate(zip(saved, original["labels"])):
        need((row["index"], row["law"], row["context"], row["modality"]) ==
             (i, label["law"], label["context"], label["modality"])
             and fraction(row["signed_b"]) == original["d"][i]
             and row["future_uniform_bound_claimed"] is False,
             "same current anchor and all original coordinates")
    correction = body["media_calibration"]
    need(correction["schema"] == "new-fixed-media-slopes-on-original-R2-direction.v1"
         and correction["old_direction_sha256"] == sources["old_direction"]["sha256"]
         and correction["parameter_words"] == 827123 and correction["blocks"] == 202
         and correction["new_contraction_count"] == 3
         and correction["new_F64_scalar_multiply_terms"] == 2481369
         and correction["new_VJP_calls"] == correction["new_model_calls"] ==
             correction["new_candidate_checkpoints"] == 0,
         "separately declared three fresh-gradient/old-direction contractions")
    observations = body["focus_M0_rows"]
    need(len(observations) == 9 and len(correction["records"]) == 3,
         "only the fixed context2 three-mode, three-old-lambda calibration")
    media_reserves, media_receipts = {}, []
    for mode, record in zip((1, 2, 3), correction["records"]):
        ordinal = 11+2*mode
        need((record["context"], record["modality"], record["native_ordinal"], record["family"]) ==
             (2, mode, ordinal, "legacy_fixed_cell")
             and record["new_gradient_file"]["sha256"] ==
                 p["basis"][ordinal]["source_gradient_sha256"],
             "new fixed-media slope identity")
        slope = F.from_float(decode_words(record["contraction_f64_hex"], 1)[0])
        reserve, samples = F(0), []
        for label, lam in CELL.LAMBDAS:
            matches = [row for row in observations
                       if row["label"] == label and row["modality"] == mode]
            need(len(matches) == 1, "unique fixed calibration sample")
            row = matches[0]
            need(row["context"] == 2 and row["law"] == LAWS[2]
                 and fraction(row["lambda"]) == lam,
                 "legacy context2 same original lambda")
            index = 64+8+mode
            need(fraction(row["kappa"])-fraction(row["anchor_quality"]) == original["d"][index],
                 "M0 belongs to the same current coordinate")
            observed = fraction(row["M0"])
            prediction = mulsum([lam], [slope], "media_calibration_products")
            remainder = observed-prediction
            reserve = max(reserve, -remainder)
            samples.append({"label": label, "M0": rational(observed),
                            "new_linear_prediction": rational(prediction),
                            "observed_remainder": rational(remainder)})
        media_reserves[mode] = reserve
        media_receipts.append({"modality": mode, "native_ordinal": ordinal,
                              "slope": rational(slope), "samples": samples,
                              "heuristic_reserve": rational(reserve)})
    reserves, reserve_origins = [], []
    for i, label in enumerate(original["labels"]):
        law, context, mode = label["law"], label["context"], label["modality"]
        if mode == 0:
            value, origin = F(0), "protected-text-exact-zero-row"
            need(original["d"][i] == 0 and all(v == 0 for v in original["a"][i]), "exact text row")
        elif law != LAWS[2]:
            value = fraction(saved[i]["observed_common_E"])
            origin = "historical-continuous-family-pointwise-negative-R"
        elif context == 2:
            value, origin = media_reserves[mode], "new-fixed-media-slope-on-old-context2-D"
        else:
            value, origin = F(0), "unestimated-legacy-zero-heuristic-reserve"
        need(value >= 0, "nonnegative heuristic reserve, not a future bound")
        reserves.append(value); reserve_origins.append(origin)
    b_exact = [d+e for d, e in zip(original["d"], reserves)]
    b_upper = [F.from_float(upward_float(v)) for v in b_exact]
    zero = [b <= -max(map(abs, a))/2 for a, b in zip(original["a"], b_upper)]
    nodes = body["raw_policy_nodes"]
    need(len(nodes) == 72, "all physical policy nodes")
    guards, right, descriptions, aliases = [], [], [], {}
    for ordinal, node in enumerate(nodes):
        clock_check()
        need((node["context"], node["node"]) == divmod(ordinal, 9)
             and node["legal"] == [0,1,2,3,4], "complete same physical node menu")
        reference = CELL.cell_reference(node["raw_f32_hex"])
        encoded = node["raw_tangent_f64_words"]
        need(len(encoded) == 5 and all(len(row) == 48 for row in encoded), "complete raw policy K row")
        tangent = [list(map(F.from_float, decode_words("".join(row), 48))) for row in encoded]
        actor_class = node["public_class"]
        need(type(actor_class) is str and len(actor_class) <= 256, "bounded class label")
        alias = (node["raw_f32_hex"], encoded)
        if actor_class in aliases:
            need(aliases[actor_class] == alias, "canonical actor primal and tangent reuse")
        else:
            aliases[actor_class] = alias
        raw = [F(u, 1 << 149) for u in reference["units"]]
        for item in CELL.guard_rows(reference):
            coefficients = list(map(F, item["coefficients"]))
            old_gap = mulsum(coefficients, raw, "cell_compile_products")
            strict = item["minimum_integer"] == 1
            need(old_gap > 0 if strict else old_gap >= 0, "valid raw anchor cell")
            threshold = old_gap/2 if strict else F(0)
            row = [mulsum(coefficients, [tangent[a][j] for a in range(5)],
                          "cell_compile_products") for j in range(48)]
            guards.append(row); right.append(threshold-old_gap)
            descriptions.append({"context": node["context"], "node": node["node"],
                "name": item["name"], "strict_actual_integer_side": strict,
                "original_raw_gap": rational(old_gap), "predicted_threshold": rational(threshold),
                "rhs": rational(threshold-old_gap), "actual_integer_threshold": item["minimum_integer"]})
    need(720 <= len(guards) <= 1152, "bounded complete physical guard rows")
    WORK["cell_guard_rows"] = len(guards)
    original.update(reserve=reserves, reserve_origins=reserve_origins,
        buffer_d=b_exact, buffer_dbar=b_upper, buffer_zero=zero,
        buffer_t0=max(F(0), max(b_exact)), buffer_bar_t0=max(F(0), max(b_upper)),
        cell_a=guards, cell_d=right, cell_labels=descriptions, source_projection=sources)
    report = {"schema": SCHEMA+".cell_model", "source_projection": sources,
        "scope": "parent-authenticated compact slices; not an independent complete-source read here",
        "same_original_96_positions": original["labels"], "heuristic_reserves": [rational(v) for v in reserves],
        "reserve_origins": reserve_origins, "fixed_media_calibration": media_receipts,
        "buffered_signed_rhs": [rational(v) for v in b_exact],
        "buffered_upper_F64_rhs": [rational(v) for v in b_upper],
        "all_guard_descriptions": descriptions, "guard_count": len(guards),
        "no_uniform_future_remainder_bound": True, "no_radial_repair_of_zero_gap_rows": True,
        "represented_K_and_new_Gram_origin_not_independently_recomputed": True}
    STATE["cell_model"] = report
    write_json("CELL_MODEL.json", report)
    return original



def prepare_lp(original):
    gamma_float, gamma_exponent = ceil_dyadic(upward_float(original["buffer_bar_t0"]))
    gamma = F.from_float(gamma_float)
    tau0 = original["buffer_bar_t0"]/gamma
    need(0 <= tau0 <= 1, "bounded normalized buffered elastic reference")
    exact_rows, exact_rhs, labels = [], [], []
    for i, (a, b, screened) in enumerate(zip(
            original["a"], original["buffer_dbar"], original["buffer_zero"])):
        if screened:
            row, bound = [F(0)]*97, F(0)
        else:
            scaled = [v/(2*gamma) for v in a]
            row, bound = scaled + [-v for v in scaled] + [F(1)], b/gamma
        exact_rows.append(row); exact_rhs.append(bound)
        labels.append({"kind": "quality", "original_ordinal": i,
                       "redundant_zero_replacement": screened})
    for j in range(96):
        row = [F(0)]*97
        row[j] = F(1)
        exact_rows.append(row); exact_rhs.append(F(0))
        labels.append({"kind": "nonnegative_part", "part": j})
    exact_rows.append([F(-1)]*96+[F(0)]); exact_rhs.append(F(-1))
    labels.append({"kind": "part_simplex"})
    exact_rows.append([F(0)]*96+[F(1)]); exact_rhs.append(F(0))
    labels.append({"kind": "nonnegative_tau"})
    exact_rows.append([F(0)]*96+[F(-1)]); exact_rhs.append(-tau0)
    labels.append({"kind": "anchor_tau_upper"})
    need(len(exact_rows) == 195, "all original base constraint positions retained")
    for j, (a, b) in enumerate(zip(original["cell_a"], original["cell_d"])):
        exact_rows.append(a+[-v for v in a]+[F(0)])
        exact_rhs.append(b)
        labels.append({"kind": "raw_policy_cell", "guard_ordinal": j})
    count = len(exact_rows)
    need(915 <= count <= 1347 and count == 195+WORK["cell_guard_rows"],
         "fixed bounded complete guarded system")
    rows, rhs, divisors, scale_records, rounding = [], [], [], [], []
    small_mask = bytearray((count*97+7)//8)
    small_count, nonzero_count, rounded_to_zero = 0, 0, 0
    threshold = F.from_float(1e-12)
    for i, (row, bound) in enumerate(zip(exact_rows, exact_rhs)):
        clock_check()
        peak = max(max(map(abs, row)), abs(bound))
        divisor_float, exponent = ceil_dyadic(upward_float(peak))
        divisor = F.from_float(divisor_float)
        divisors.append(divisor)
        exact_scaled = [v/divisor for v in row]
        converted = [float(v) for v in exact_scaled]
        need(all(math.isfinite(v) for v in converted), "finite submitted scaled coefficient words")
        converted_rhs = upward_float(bound/divisor)
        errors = [abs(F.from_float(v)-a) for v, a in zip(converted, exact_scaled)]
        zero_count = sum(a != 0 and v == 0.0 for a, v in zip(exact_scaled, converted))
        rounded_to_zero += zero_count
        rounding.append({"row": i, "coefficient_rounding_linf_exact": rational(max(errors)),
                         "RHS_upward_error_exact":
                             rational(F.from_float(converted_rhs)-bound/divisor),
                         "nonzero_coefficient_rounded_to_zero": zero_count})
        rows.append(converted); rhs.append(converted_rhs)
        scale_records.append({"row": i, "power_of_two_exponent": exponent,
                              "divisor_f64_hex": word(divisor_float), **labels[i]})
        for j, value in enumerate(converted):
            WORK["scaled_matrix_entries_scanned"] += 1
            if value != 0.0:
                nonzero_count += 1
                if abs(F.from_float(value)) <= threshold:
                    flat = i*97+j
                    small_mask[flat//8] |= 1 << (flat % 8)
                    small_count += 1
        # Numerical delivery and original exact rows remain separate claims.
        # Zero-coefficient candidate satisfies every guard RHS <= 0.
        if i >= 195:
            need(bound <= 0 and converted_rhs <= 0.0, "original and submitted anchor guard")
    need(WORK["scaled_matrix_entries_scanned"] == count*97, "scan every submitted matrix entry")
    matrix_bytes = struct.pack("<"+str(count*97)+"d", *[v for row in rows for v in row])
    rhs_bytes = struct.pack("<"+str(count)+"d", *rhs)
    matrix_file = write_output("LP_MATRIX.f64le", matrix_bytes)
    rhs_file = write_output("LP_RHS.f64le", rhs_bytes)
    small_file = write_output("SMALL_MATRIX_MASK.bits", bytes(small_mask))
    state = {"schema": SCHEMA+".lp_system", "matrix_rows": count, "matrix_columns": 97,
        "row_convention": "G*x>=h; SciPy receives -G,-h",
        "matrix_file": matrix_file, "rhs_file": rhs_file,
        "matrix_encoding": "little-endian binary64 row-major; plus[48],minus[48],tau",
        "gamma_f64_hex": word(gamma_float), "gamma_exponent": gamma_exponent,
        "gamma_original_units_exact": rational(gamma), "tau0_exact": rational(tau0),
        "target_lambda": ["1","2"], "all96_quality_rows_retained": True,
        "guard_rows": WORK["cell_guard_rows"], "scale_records": scale_records,
        "coefficient_and_rhs_rounding": rounding,
        "exact_original_guard_checks_are_required_after_cleanup": True,
        "guard_coefficient_scaling_is_not_claimed_exact_binary64": True,
        "nonzero_before_solver": nonzero_count, "nonzero_rounded_to_zero": rounded_to_zero,
        "small_matrix_value_f64_hex": word(1e-12),
        "small_nonzero_count": small_count, "small_nonzero_position_mask": small_file,
        "position_mask_bit_order": "bit (row*97+column)%8 low-first; full submitted matrix recovers values",
        "small_nonzero_scan_includes_tau_and_every_constraint_row": True,
        "Python_warnings_empty_would_not_prove_no_HiGHS_small_item_deletion": True}
    STATE["lp_system"] = state
    write_json("LP_SYSTEM.json", state)
    return rows, rhs, divisors, gamma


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
    objective = np.array([0.0]*96+[1.0], dtype=np.float64)
    count = len(rows)
    need(count == 195+WORK["cell_guard_rows"] and 915 <= count <= 1347
         and matrix.shape == (count, 97) and bound.shape == (count,), "complete linprog operand shapes")
    need(matrix.tobytes(order="C") == struct.pack("<"+str(count*97)+"d", *[-v for r in rows for v in r])
         and bound.tobytes() == struct.pack("<"+str(count)+"d", *[-v for v in rhs]), "exact numerical matrix delivery")
    clock_check()
    start_cpu, start_wall = time.process_time(), time.monotonic()
    need(WORK["solver_calls"] == 0, "single solver call before dispatch")
    WORK["solver_calls"] += 1
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = linprog(objective, A_ub=matrix, b_ub=bound,
                         bounds=[(None, None)]*97, method="highs-ds", options=dict(OPTIONS))
    elapsed_cpu, elapsed_wall = time.process_time()-start_cpu, time.monotonic()-start_wall
    warning_records = [{"category": item.category.__name__, "message": str(item.message)}
                       for item in caught]
    expected = "Unrecognized options detected: " + str(FORWARDED) + ". These will be passed to HiGHS verbatim."
    options_pass = (len(warning_records) == 1
                    and warning_records[0] == {"category": "OptimizeWarning", "message": expected})
    x_report, x = returned_vector(getattr(result, "x", None), 97)
    sections, values = {}, {}
    for name, count in (("ineqlin", count), ("eqlin", 0), ("lower", 97), ("upper", 97)):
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
    original = x[:96]
    parts0 = [max(0.0, v) for v in original]
    targets0 = [F.from_float(v) for v in parts0]
    total = sum(targets0, F(0))
    divisor = max(F(1), total)
    parts, proofs = [], []
    for i, value in enumerate(targets0):
        target = value/divisor
        converted = float(target)
        need(math.isfinite(converted) and converted >= 0, "finite nonnegative coefficient part")
        if F.from_float(converted) > target:
            converted = math.nextafter(converted, 0.0)
        next_up = math.nextafter(converted, math.inf)
        need(F.from_float(converted) <= target <= F.from_float(next_up), "directed coefficient conversion")
        parts.append(converted)
        proofs.append({"index": i, "exact_target": rational(target),
                       "represented": rational(F.from_float(converted)),
                       "next_up": rational(F.from_float(next_up))})
        WORK["cleanup_part_words"] += 1
    exact_sum = sum(map(F.from_float, parts), F(0))
    need(exact_sum <= 1, "exact represented part simplex")
    coefficients = [parts[j]-parts[48+j] for j in range(48)]
    need(all(math.isfinite(v) for v in coefficients), "finite cleaned coefficients")
    l1 = sum((abs(F.from_float(v)) for v in coefficients), F(0))
    need(l1 <= 1, "exact represented coefficient L1 without tolerance")
    return coefficients, {"schema": SCHEMA + ".cleanup",
        "raw_parts_f64_hex": words(original), "clipped_parts_f64_hex": words(parts0),
        "raw_positive_sum": rational(total), "normalizer": rational(divisor),
        "downward_parts_f64_hex": words(parts), "directed_conversion_proofs": proofs,
        "exact_part_sum": rational(exact_sum), "coefficients_f64_hex": words(coefficients),
        "exact_coefficient_l1": rational(l1),
        "cleaning_does_not_preserve_quality_feasibility_without_rechecking": True}



def certify(original, rows, rhs, divisors, gamma, numerical, x, marginals):
    clock_check()
    count = len(rows)
    raw_feasibility = None
    if x is not None and all(math.isfinite(v) for v in x):
        xf = list(map(F.from_float, x))
        residuals = []
        for row, bound in zip(rows, rhs):
            clock_check()
            residuals.append(mulsum(list(map(F.from_float, row)), xf,
                                    "raw_primal_products")-F.from_float(bound))
        raw_feasibility = {"submitted_scaled_row_count": count,
            "scaled_residuals_exact": [rational(v) for v in residuals],
            "minimum_residual_exact": rational(min(residuals)),
            "all_submitted_represented_rows_pass": min(residuals) >= 0,
            "not_an_exact_original_unrounded_guard_certificate": True,
            "binary64_solver_fun_not_used_as_primal_certificate": True}
    candidate, cleaning, candidate_info = None, None, None
    if numerical["eligible_finite_numerical_primal"]:
        candidate, cleaning = cleanup(x)
        cf = list(map(F.from_float, candidate))
        changes = [mulsum(a, cf, "new_primal_products") for a in original["a"]]
        need(len(changes) == 96, "all original candidate quality positions")
        required = max(F(0), max(d-v for d, v in zip(original["d"], changes)))
        bar_required = max(F(0), max(d-v for d, v in zip(original["dbar"], changes)))
        half_changes = [v/2 for v in changes]
        buffered_required = max(F(0), max(d-v for d, v in zip(original["buffer_d"], half_changes)))
        buffered_bar_required = max(F(0), max(d-v for d, v in zip(original["buffer_dbar"], half_changes)))
        cell_changes, cell_residuals = [], []
        for row, bound in zip(original["cell_a"], original["cell_d"]):
            clock_check()
            value = mulsum(row, cf, "new_cell_primal_products")
            cell_changes.append(value); cell_residuals.append(value-bound)
        cells_pass = all(value >= 0 for value in cell_residuals)
        predicted = []
        for label, lam in CELL.LAMBDAS:
            flags = []
            for value, item in zip(cell_changes, original["cell_labels"]):
                old_gap = fraction(item["original_raw_gap"])
                gap = old_gap+lam*value
                flags.append(gap > 0 if item["strict_actual_integer_side"] else gap >= 0)
            predicted.append({"label": label, "lambda": rational(lam),
                              "all_affine_raw_cell_signs_pass": all(flags),
                              "failed_guard_ordinals": [i for i, ok in enumerate(flags) if not ok],
                              "not_actual_F32_integer_threshold_admission": True})
        if cells_pass:
            need(all(item["all_affine_raw_cell_signs_pass"] for item in predicted),
                 "full-step guarded model implies all three affine sign conditions")
        zero_gap_failures = [i for i, (value, item) in enumerate(zip(cell_residuals, original["cell_labels"]))
                             if value < 0 and fraction(item["original_raw_gap"]) == 0]
        candidate_info = {
            "quality_changes_exact": [rational(v) for v in changes],
            "t_required_exact_rhs": rational(required),
            "t_required_upper_F64_rhs": rational(bar_required),
            "exact_rhs_original_t_bound_pass": required <= original["t0"],
            "upper_F64_rhs_original_t_bound_pass": bar_required <= original["bar_t0"],
            "exact_required_zero": required == 0, "upper_F64_required_zero": bar_required == 0,
            "unbuffered_full_step_checks_are_not_the_new_guarded_half_problem": True,
            "quality_row_residuals_at_required_exact_t":
                [rational(v+required-d) for v, d in zip(changes, original["d"])],
            "quality_row_residuals_at_required_upper_F64_t":
                [rational(v+bar_required-d) for v, d in zip(changes, original["dbar"])],
            "target_lambda": ["1","2"], "target_quality_changes_exact": [rational(v) for v in half_changes],
            "buffered_t_required_exact_rhs": rational(buffered_required),
            "buffered_t_required_upper_F64_rhs": rational(buffered_bar_required),
            "buffered_tau_required_exact_rhs": rational(buffered_required/gamma),
            "buffered_tau_required_upper_F64_rhs": rational(buffered_bar_required/gamma),
            "buffered_exact_rhs_t_bound_pass": buffered_required <= original["buffer_t0"],
            "buffered_upper_F64_rhs_t_bound_pass": buffered_bar_required <= original["buffer_bar_t0"],
            "all_exact_guard_rows_pass": cells_pass,
            "guard_changes_exact": [rational(v) for v in cell_changes],
            "guard_residuals_exact": [rational(v) for v in cell_residuals],
            "minimum_guard_residual": rational(min(cell_residuals)),
            "failed_guard_ordinals": [i for i, value in enumerate(cell_residuals) if value < 0],
            "zero_anchor_gap_failure_ordinals": zero_gap_failures,
            "zero_gap_failures_cannot_be_repaired_by_any_positive_radial_shrink": True,
            "radial_cell_repair_attempts": 0, "affine_three_point_sign_checks": predicted,
            "guarded_exact_primal_upper_witness_available":
                cells_pass and buffered_required <= original["buffer_t0"],
            "guarded_upper_F64_primal_upper_witness_available":
                cells_pass and buffered_bar_required <= original["buffer_bar_t0"],
            "proxy_flags_do_not_veto_later_three_endpoint_actual_assessment": True}
    dual_available = (marginals is not None and len(marginals) == count
                      and all(math.isfinite(v) for v in marginals)
                      and numerical["only_expected_option_forwarding_warning"])
    raw_weights = []
    for i in range(96):
        value = (F(0) if not dual_available or original["buffer_zero"][i] else
                 max(F(0), -F.from_float(marginals[i]))/divisors[i])
        raw_weights.append(value)
    normalizer = max(F(1), sum(raw_weights, F(0)))
    weights = [v/normalizer for v in raw_weights]
    need(all(v >= 0 for v in weights) and sum(weights, F(0)) <= 1,
         "valid exact elastic-quality weak-dual weights")
    transpose = [mulsum(weights, [a[j] for a in original["a"]], "weak_dual_products")
                 for j in range(48)]
    norm = max(map(abs, transpose))
    wd = mulsum(weights, original["d"], "weak_dual_products")
    wbar = mulsum(weights, original["dbar"], "weak_dual_products")
    buffered_wd = mulsum(weights, original["buffer_d"], "weak_dual_products")
    buffered_wbar = mulsum(weights, original["buffer_dbar"], "weak_dual_products")
    lower, bar_lower = max(F(0), wd-norm), max(F(0), wbar-norm)
    buffered_lower = max(F(0), buffered_wd-norm/2)
    buffered_bar_lower = max(F(0), buffered_wbar-norm/2)
    uppers = [("current_zero_reference", original["t0"])]
    bar_uppers = [("current_zero_reference", original["bar_t0"])]
    buffered_uppers = [("guarded_zero_reference", original["buffer_t0"])]
    buffered_bar_uppers = [("guarded_zero_reference", original["buffer_bar_t0"])]
    if candidate_info is not None:
        if candidate_info["exact_rhs_original_t_bound_pass"]:
            uppers.append(("cleaned_full_unbuffered", fraction(candidate_info["t_required_exact_rhs"])))
        if candidate_info["upper_F64_rhs_original_t_bound_pass"]:
            bar_uppers.append(("cleaned_full_unbuffered", fraction(candidate_info["t_required_upper_F64_rhs"])))
        if candidate_info["guarded_exact_primal_upper_witness_available"]:
            buffered_uppers.append(("cleaned_guarded_half", fraction(candidate_info["buffered_t_required_exact_rhs"])))
        if candidate_info["guarded_upper_F64_primal_upper_witness_available"]:
            buffered_bar_uppers.append(("cleaned_guarded_half", fraction(candidate_info["buffered_t_required_upper_F64_rhs"])))
    upper_label, upper = min(uppers, key=lambda item: item[1])
    bar_upper_label, bar_upper = min(bar_uppers, key=lambda item: item[1])
    buffered_upper_label, buffered_upper = min(buffered_uppers, key=lambda item: item[1])
    buffered_bar_upper_label, buffered_bar_upper = min(buffered_bar_uppers, key=lambda item: item[1])
    need(0 <= lower <= upper <= original["t0"]
         and 0 <= bar_lower <= bar_upper <= original["bar_t0"],
         "separate unbuffered full-step original-unit model brackets")
    need(0 <= buffered_lower <= buffered_upper <= original["buffer_t0"]
         and 0 <= buffered_bar_lower <= buffered_bar_upper <= original["buffer_bar_t0"],
         "guarded target-half original-unit exact primal and weak-dual brackets")
    errors = [b-d for d, b in zip(original["d"], original["dbar"])]
    buffer_errors = [b-d for d, b in zip(original["buffer_d"], original["buffer_dbar"])]
    need(all(v >= 0 for v in errors+buffer_errors), "upward RHS errors")
    report = {"schema": SCHEMA + ".exact_certificate",
        "scope": "same represented fresh A/K and original signed d; not neural/media feasibility",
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
        "weak_dual_z": rational(norm), "weak_dual_weighted_exact_d": rational(wd),
        "weak_dual_weighted_upper_F64_d": rational(wbar),
        "weak_dual_marginals_available": dual_available,
        "dual_rule": "positive(-quality_marginal)/quality_row_divisor; screened->0; exact normalize sum<=1",
        "gamma_factor_in_raw_weight": "none: objective tau and original-unit conversion cancel",
        "all_guard_dual_weights_are_zero": True,
        "ignored_guard_marginals_do_not_invalidate_this_weaker_bound": True,
        "numerical_marginals_are_not_claimed_as_an_optimal_original_dual": True,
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
        "original_full_step_exact_zero_gap": upper == lower,
        "guarded_target_half": {
            "target_lambda": ["1","2"], "guard_count": WORK["cell_guard_rows"],
            "exact_rhs_interval": [rational(buffered_lower), rational(buffered_upper)],
            "upper_F64_rhs_interval": [rational(buffered_bar_lower), rational(buffered_bar_upper)],
            "exact_gap": rational(buffered_upper-buffered_lower),
            "upper_F64_gap": rational(buffered_bar_upper-buffered_bar_lower),
            "exact_upper_witness": buffered_upper_label,
            "upper_F64_upper_witness": buffered_bar_upper_label,
            "weighted_exact_buffered_d": rational(buffered_wd),
            "weighted_upper_buffered_d": rational(buffered_wbar),
            "half_A_transpose_norm": rational(norm/2),
            "weak_dual_formula": "w.(d+E)-||0.5*A^T*w||inf; all cell dual z=0",
            "all_exact_primal_upper_witnesses": [[name, rational(v)] for name, v in buffered_uppers],
            "all_upper_F64_primal_upper_witnesses": [[name, rational(v)] for name, v in buffered_bar_uppers],
            "rhs_upward_errors": [rational(v) for v in buffer_errors],
            "exact_zero_gap_is_only_exact_optimality_claim": buffered_upper == buffered_lower},
        "heuristic_reserve_is_not_a_uniform_future_bound": True,
        "infeasible_neural_or_true_quality_claimed": False,
        "real_neural_quality_gates_or_thetaF_evaluated": False,
        "VJP_norm_Gram_K_and_full_direction_origin_reproved": False,
        "actual_endpoints_are_a_separate_frozen_followup_not_performed_here": True}
    STATE["certificate"] = report
    write_json("CERTIFICATE.json", report)
    coefficient_bytes = b"" if candidate is None else struct.pack("<48d", *candidate)
    exported = write_output("COEFFICIENTS.f64le", coefficient_bytes)
    return candidate is not None, report, exported


def finish_success(cfg, original, numerical, certificate, exported, available):
    global PUBLISHING
    for path, pin, cap in READBACK:
        read_pinned(path, pin, cap, track=False)
    clock_check()
    guard_count = WORK["cell_guard_rows"]
    matrix_words = (195+guard_count)*97
    need(WORK["unique_A_words"] == 2304 and WORK["scientific_quality_rows"] == 96
         and WORK["scaled_matrix_entries_scanned"] == matrix_words and WORK["solver_calls"] == 1,
         "full bounded guarded data and single-solve menu")
    need(WORK["anchor_primal_products"] == 4608 and WORK["weak_dual_products"] == 4992
         and WORK["cell_compile_products"] == 245*guard_count
         and WORK["media_calibration_products"] == 9, "all original-unit model construction work")
    need(WORK["raw_primal_products"] in (0, matrix_words), "complete or absent numerical primal")
    if available:
        need(WORK["new_primal_products"] == 4608
             and WORK["new_cell_primal_products"] == 48*guard_count
             and WORK["raw_primal_products"] == matrix_words
             and WORK["cleanup_part_words"] == 96, "complete finite-candidate exact work")
    else:
        need(WORK["new_primal_products"] == 0 and WORK["new_cell_primal_products"] == 0
             and WORK["cleanup_part_words"] == 0, "no numerical candidate fabricated")
    categories = ("anchor_primal_products", "raw_primal_products", "new_primal_products",
                  "weak_dual_products", "cell_compile_products", "new_cell_primal_products",
                  "media_calibration_products")
    need(WORK["rational_multiply_terms"] == sum(WORK[name] for name in categories)
         and WORK["rational_multiply_terms"] <= 482412,
         "exact complete operation accounting at the maximum guard dimension")
    status = ("COMPLETE_SINGLE_LP_WITH_EXACT_MODEL_WITNESSES" if available
              else "COMPLETE_SINGLE_LP_NO_NUMERICAL_CANDIDATE")
    result = {"schema": SCHEMA + ".result", "status": status, "fixed_menu_completed": True,
        "data_task_normal": True, "numerical_candidate_available": available,
        "solver_status": numerical["status"], "solver_success": numerical["success"],
        "option_forwarding_admission_pass": numerical["only_expected_option_forwarding_warning"],
        "coefficient_artifact": exported, "original_model_gap": certificate["original_exact_model_optimum_interval"],
        "upper_F64_model_gap": certificate["upper_F64_model_optimum_interval"],
        "guarded_half_model": certificate["guarded_target_half"],
        "candidate_proxy_flags": None if not available else {
            "exact_rhs_original_t_bound_pass": certificate["candidate"]["exact_rhs_original_t_bound_pass"],
            "upper_F64_rhs_original_t_bound_pass": certificate["candidate"]["upper_F64_rhs_original_t_bound_pass"],
            "buffered_exact_rhs_t_bound_pass": certificate["candidate"]["buffered_exact_rhs_t_bound_pass"],
            "buffered_upper_F64_rhs_t_bound_pass": certificate["candidate"]["buffered_upper_F64_rhs_t_bound_pass"],
            "all_exact_guard_rows_pass": certificate["candidate"]["all_exact_guard_rows_pass"]},
        "future_actual_endpoint_lambdas": cfg["future_actual_endpoint_lambdas"],
        "all_three_endpoints_required_before_actual_selection_if_candidate_available": True,
        "no_candidate_means_no_followup_model_run_authorized_by_this_result": not available,
        "thetaF": None, "actual_candidate_accepted": False, "objective_arms": 0,
        "heldout_reads": 0, "Torch_imports": 0, "model_VJP_codec_calls": 0,
        "all48_current_basis_and96_original_kappa_retained": True,
        "new_Gram_or_native_VJP_or_basis_norm_reconstruction": False,
        "ROOT_accepted_anchor_not_promoted_to_thetaF": True,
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
    PUBLISHING = True
    write_json("RESULT.json", result, True)
    write_json("RUNTIME.json", runtime, True)
    manifest = {"schema": SCHEMA + ".manifest", "publication_complete": True,
                "data_status": status, "files": list(ENTRIES), "payload_bytes": TOTAL_OUTPUT_BYTES,
                "all_files_created_exclusively": True, "candidate_model_executions": 0}
    write_json("ARTIFACT_MANIFEST.json", manifest, True)
    return result


def failure(error):
    global PUBLISHING
    PUBLISHING = True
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
