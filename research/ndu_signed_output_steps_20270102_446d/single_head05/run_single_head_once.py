"""One fixed quantized decoder head; source-only until root approves HEAD_FREEZE."""
import argparse
import ast
import hashlib
import importlib.metadata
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
import traceback
import zipfile
from fractions import Fraction as Q

ROOT = Path(__file__).resolve().parent
BETA = Q(3602879701896397, 1 << 55)
K = 1 + 4 * BETA
EXPECTED_INTEGERS = [-4424194341468, 3678375252932, -9338286778045, 4486158770998049]
EXPECTED_TARGET_DIGEST = "c6084c46fb491f002d4502fdbf21c7cc8ddc3b032f83e693161787411e64e906"
FILE_LIMIT = 16 << 20
TOTAL_LIMIT = 64 << 20


def require(ok, label):
    if not ok:
        raise ValueError(label)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(value):
    if isinstance(value, Q):
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if isinstance(value, dict):
        return {str(k): encode(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [encode(v) for v in value]
    return value


def fraction(value):
    return Q(int(value["numerator"]), int(value["denominator"]))


def bits(value):
    return struct.unpack("<Q", struct.pack("<d", value))[0]


def word(value):
    require(math.isfinite(value), "nonfinite scalar word")
    return {"word_hex": format(bits(value), "016x"), "float_hex": value.hex()}


def read_word(value):
    x = float.fromhex(value["float_hex"])
    require(math.isfinite(x) and format(bits(x), "016x") == value["word_hex"],
            "saved scalar word identity")
    return x


def units(value):
    u = bits(value)
    exponent, mantissa = (u >> 52) & 2047, u & ((1 << 52) - 1)
    require(exponent != 2047, "nonfinite coordinate")
    magnitude = mantissa if exponent == 0 else ((1 << 52) | mantissa) << (exponent - 1)
    return -magnitude if u >> 63 else magnitude


def exact(value):
    return Q(units(value), 1 << 1074)


def identity(data):
    return {"bytes": len(data), "sha256": sha(data)}


def read_file(pin):
    path = Path(pin["path"])
    require(path.is_file(), "missing pinned file: " + str(path))
    data = path.read_bytes()
    require(identity(data) == {"bytes": pin["bytes"], "sha256": pin["sha256"]},
            "file identity: " + str(path))
    return data


def hash_file(pin):
    digest = hashlib.sha256()
    size = 0
    with Path(pin["path"]).open("rb") as stream:
        for data in iter(lambda: stream.read(1 << 20), b""):
            digest.update(data)
            size += len(data)
    require(size == pin["bytes"] and digest.hexdigest() == pin["sha256"],
            "runtime/source identity: " + pin["path"])


def write_json(path, value):
    raw = (json.dumps(encode(value), ensure_ascii=False, indent=2,
                      allow_nan=False) + "\n").encode()
    require(len(raw) <= FILE_LIMIT, "JSON artifact byte cap")
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return identity(raw)


def journal(out, stage, details=None):
    row = {"stage": stage, "monotonic_ns": time.monotonic_ns(),
           "details": encode(details or {})}
    with (out / "PHASES.jsonl").open("ab") as stream:
        stream.write((json.dumps(row, allow_nan=False) + "\n").encode())
        stream.flush()
        os.fsync(stream.fileno())


def npy_header(data, shape):
    require(data[:8] == b"\x93NUMPY\x01\x00", "NPY v1 required")
    offset = 10 + struct.unpack_from("<H", data, 8)[0]
    require(offset == 128 and len(data) == 128 + 8 * math.prod(shape),
            "NPY byte extent")
    header = ast.literal_eval(data[10:offset].decode("ascii").strip())
    require(header == {"descr": "<f8", "fortran_order": False, "shape": shape},
            "NPY frozen descriptor")
    return offset


def archive_member(archive, pin, opened):
    require(pin["member"] in {
        "results/private/HIDDEN.train.npy",
        "results/private/SELECTED_PROVISIONAL.speech.pt"},
        "archive member outside train/model allowlist")
    with zipfile.ZipFile(io.BytesIO(archive)) as zipped:
        matches = [x for x in zipped.infolist() if x.filename == pin["member"]]
        require(len(matches) == 1 and matches[0].file_size == pin["bytes"],
                "archive unique member size")
        data = zipped.read(matches[0])
    require(identity(data) == {"bytes": pin["bytes"], "sha256": pin["sha256"]},
            "archive member identity")
    opened.append(pin["member"])
    return data


def save_npy(np, out, name, value, result):
    path = out / name
    with path.open("xb") as stream:
        np.save(stream, value, allow_pickle=False)
        stream.flush()
        os.fsync(stream.fileno())
    raw = path.read_bytes()
    require(len(raw) <= FILE_LIMIT, "NPY artifact byte cap")
    result["artifacts"][name] = identity(raw)
    return np.load(io.BytesIO(raw), allow_pickle=False)


def prepare_data(fr, out, result):
    work = result["work"]
    data = {name: read_file(pin) for name, pin in fr["input_files"].items()}
    previous = json.loads(data["PREVIOUS_ROUNDING_RESULT.json"])
    old = json.loads(data["MIXED_RESULT.json"])
    old_freeze = json.loads(data["MIXED_FREEZE.json"])
    previous_freeze = json.loads(data["PREVIOUS_ROUNDING_FREEZE.json"])
    recovered = json.loads(data["RECOVERED_AGGREGATES.json"])
    saved = json.loads(data["EXACT_OOF_RAYS.private.json"])
    manifest = json.loads(data["INPUT_MANIFEST.json"])
    meta = json.loads(data["HIDDEN.train.META.private.json"])
    binding = json.loads(data["FROZEN_HEAD_INPUT_BINDINGS.json"])
    require(old["passed"] and old["uniform_actual_gain_positive"] and previous["passed"]
            and recovered["passed"], "prior successful record bindings")
    require(old["freeze_sha256"] == sha(data["MIXED_FREEZE.json"])
            and previous["freeze_sha256"] == sha(data["PREVIOUS_ROUNDING_FREEZE.json"]),
            "prior result/freeze")
    require(old["integer_coefficients"] == EXPECTED_INTEGERS
            and old_freeze["fixed_integer_weights"] == EXPECTED_INTEGERS
            and fraction(old["alpha"]) == 1
            and old["output_words_sha256"] == EXPECTED_TARGET_DIGEST,
            "single frozen target/step")
    for name in ("INPUT_MANIFEST.json", "speech.train.s16le",
                 "speech.train.valid.u32le", "EXACT_OOF_RAYS.private.json",
                 "OOF.0.npy", "OOF.1.npy", "OOF.2.npy", "OOF.3.npy"):
        require(identity(data[name]) ==
                {k: old_freeze["inputs"][name][k] for k in ("bytes", "sha256")},
                "old mixed original input: " + name)
        require(identity(data[name]) ==
                {k: previous_freeze["inputs"][name][k] for k in ("bytes", "sha256")},
                "old rounding original input: " + name)
    lengths = list(struct.unpack("<64I", data["speech.train.valid.u32le"]))
    require(all(1 <= n <= 4096 for n in lengths) and sum(lengths) == 219723
            and lengths == saved["lengths"], "effective train lengths")
    records = manifest["speech"]["split_records"]["train"]["selected_records"]
    require(len(records) == 64 and meta["split"] == "train"
            and meta["shape"] == [64, 64] and meta["dtype"] == "float64"
            and meta["input_manifest_sha256"] == sha(data["INPUT_MANIFEST.json"]),
            "hidden/manifest dimensions and provenance")
    require(meta["scientific_source_freeze_sha256"] == fr["scientific_source_freeze_sha256"]
            and meta["original_checkpoint_identity"] == fr["original_checkpoint_identity"],
            "hidden original whole-checkpoint/source identity")
    require(meta["hidden_identity"] ==
            {k: fr["archive_members"]["hidden"][k] for k in ("bytes", "sha256")},
            "hidden metadata payload identity")
    require(len(meta["original_parameter_identities"]) == 22
            and meta["original_parameter_identities"] ==
            binding["original_speech_parameter_identities"], "all original parameter identities")
    require(len(meta["rows"]) == 64, "hidden row count")
    for i, (row, rec, n) in enumerate(zip(meta["rows"], records, lengths)):
        require(row["local_row"] == i and row["valid_samples"] == rec["valid_samples"] == n
                and row["source_row"] == rec["source_row"]
                and row["canonical_original_record_sha256"] == rec["canonical_original_record_sha256"]
                and row["pcm_prefix_sha256"] == rec["pcm_prefix_sha256"],
                "train row order/identity " + str(i))
    names = [g["name"] for g in old["group_bounds"]]
    require(len(names) == len(set(names)) == 4, "four fixed sources")
    groups = {g: [i for i, r in enumerate(records) if r["speaker"] == g] for g in names}
    require(all(len(v) == 16 for v in groups.values())
            and sorted(i for rows in groups.values() for i in rows) == list(range(64))
            and groups == recovered["group_indices"], "source partition identity")
    prov = binding["candidate_provenance"]
    require(prov["actual_selected"] == "silence" and not prov["rank8_candidate_adopted"],
            "comparison endpoint is historical silence")
    require(prov["excluded_selected_checkpoint"] ==
            {k: fr["archive_members"]["comparison_checkpoint"][k] for k in ("bytes", "sha256")},
            "comparison full checkpoint identity")
    for suffix, count, shape in (("weight", 4096*64, [4096, 64]),
                                  ("bias", 4096, [4096])):
        record = prov["excluded_selected_parameter_identities"]["speech.decoder.2." + suffix]
        require(record["dtype"] == "torch.float64" and record["device"] == "cpu"
                and record["shape"] == shape
                and record["sha256"] == sha(bytes(count*8)), "actual zero-head identity")
    require(len(old["actual_rows"]) == len(previous["baseline_quality_words"]) ==
            len(previous["baseline_quality_error_exact"]) == 64, "quality receipt row counts")
    for i, row in enumerate(old["actual_rows"]):
        require(row["row"] == i and row["length"] == lengths[i]
                and -4 <= fraction(row["ideal_quality"]) <= 0
                and -4 <= exact(read_word(row["quality"])) <= 0,
                "old reference quality guard")
    archive = read_file(fr["archive"])
    opened = result["archive_members_opened"]
    comparison = archive_member(archive, fr["archive_members"]["comparison_checkpoint"], opened)
    result["comparison_checkpoint_bytes_verified"] = identity(comparison)
    del comparison
    for j in range(4):
        npy_header(data["OOF." + str(j) + ".npy"], (64, 4096))
    require(len(data["speech.train.s16le"]) == 64*4096*2, "PCM byte extent")
    journal(out, "inputs_and_metadata_bound", {"sources": names, "valid_words": sum(lengths)})
    work["metadata_train_rows_bound"] = 64
    return data, previous, old, saved, meta, binding, lengths, groups, archive


def numeric_runtime(fr, result):
    require(sys.version.split()[0] == "3.12.16", "Python version")
    require((sys.float_info.radix, sys.float_info.mant_dig,
             sys.float_info.max_exp, sys.float_info.min_exp) == (2, 53, 1024, -1021),
            "binary64 runtime")
    for name in fr["single_thread_environment"]:
        require(os.environ.get(name) == "1", "single-thread environment: " + name)
    for pin in fr["runtime_files"]:
        hash_file(pin)
    import numpy as np
    import scipy
    import scipy.linalg as la
    import threadpoolctl
    require(np.__version__ == "2.3.5" and scipy.__version__ == "1.17.0"
            and importlib.metadata.version("threadpoolctl") == "3.6.0",
            "fixed numerical package versions")
    pools = threadpoolctl.threadpool_info()
    blas = [x for x in pools if x.get("user_api") == "blas"]
    expected = {str(Path(x).resolve()) for x in fr["blas_library_paths"]}
    require({str(Path(x["filepath"]).resolve()) for x in blas} == expected
            and all(x.get("num_threads") == 1 for x in blas), "actual BLAS thread/library gate")
    require("torch" not in sys.modules, "no Torch model runtime")
    result["numeric_runtime"] = {
        "numpy": np.__version__, "scipy": scipy.__version__,
        "threadpoolctl": importlib.metadata.version("threadpoolctl"), "threadpools": pools,
        "forward_path": "Python float F64 separated products/left-fold adds, bias last, math.tanh"}
    return np, la, threadpoolctl


def restore_target(np, data, lengths, out, result):
    target = np.full((64, 4096), np.nan, dtype="<f8")
    wf = [float(Q(n, 1 << 52)) for n in EXPECTED_INTEGERS]
    require(all(exact(f) == Q(n, 1 << 52) for f, n in zip(wf, EXPECTED_INTEGERS))
            and sum(abs(Q(n, 1 << 52)) for n in EXPECTED_INTEGERS) <= 1,
            "exact common coefficients")
    arrays = [data["OOF." + str(j) + ".npy"] for j in range(4)]
    digest = hashlib.sha256()
    for i, n in enumerate(lengths):
        for j in range(n):
            at = 128 + (i*4096+j)*8
            acc = 0.0
            for ray in range(4):
                v = struct.unpack_from("<d", arrays[ray], at)[0]
                require(math.isfinite(v) and -1 <= v <= 1, "valid source output range")
                product = wf[ray] * v
                acc = acc + product
                result["work"]["target_restore_source_terms"] += 1
            rhat = 1.0 * acc
            require(math.isfinite(rhat) and -1 <= rhat <= 1, "restored target range")
            target[i, j] = rhat
            digest.update(struct.pack("<Q", bits(rhat)))
            result["work"]["restored_valid_target_words"] += 1
    require(digest.hexdigest() == EXPECTED_TARGET_DIGEST, "restored target exact word digest")
    result["restored_valid_target_words_sha256"] = digest.hexdigest()
    saved = save_npy(np, out, "TARGET_COMMON.valid.npy", target, result)
    require(saved.shape == target.shape and saved.dtype.str == "<f8"
            and saved.tobytes() == target.tobytes(), "restored target serialization")
    journal(out, "target_digest_verified", {"sha256": digest.hexdigest()})
    return target


def solve_head(np, la, hidden, target, lengths, out, result):
    augmented = np.empty((64, 65), dtype=np.float64)
    augmented[:, :64] = hidden
    augmented[:, 64] = 1.0
    grouped = {}
    for j in range(4096):
        rows = tuple(i for i, n in enumerate(lengths) if j < n)
        grouped.setdefault(rows, []).append(j)
    require(sum(bool(rows) for rows in grouped) <= 64, "mask-group bound")
    coefficients = np.zeros((65, 4096), dtype="<f8")
    result["work"]["head_candidate_count"] = 1
    result["work"]["data_fit_started"] = True
    result["fit_groups"] = []
    parts = out / "FIT_COEFFICIENT_PARTS.f64.bin"
    with parts.open("xb"):
        pass
    part_offset = 0
    for group_id, (rows, columns) in enumerate(grouped.items()):
        record = {"group_id": group_id, "rows": list(rows),
                  "column_first": columns[0], "column_stop": columns[-1]+1,
                  "columns": len(columns), "empty_unconstrained_group": not rows}
        result["fit_groups"].append(record)
        require(columns == list(range(columns[0], columns[-1]+1)), "nested-prefix contiguous group")
        if not rows:
            record["coefficient_rule"] = "zero, no observations and no solve"
            continue
        left = np.ascontiguousarray(augmented[list(rows), :])
        rhs = np.ascontiguousarray(target[np.ix_(list(rows), columns)])
        require(bool(np.isfinite(left).all() and np.isfinite(rhs).all()), "finite masked problem")
        result["work"]["lstsq_calls"] += 1
        solution, residues, rank, singular = la.lstsq(
            left, rhs, cond=65.0*(2.0**-23), overwrite_a=False, overwrite_b=False,
            check_finite=True, lapack_driver="gelsd")
        raw = np.asarray(solution, dtype="<f8", order="C").tobytes()
        require(part_offset+len(raw) <= FILE_LIMIT, "partial coefficient cap")
        with parts.open("ab") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        record.update(partial_coefficients={"offset": part_offset, **identity(raw)},
                      coefficient_shape=list(solution.shape), numerical_effective_rank=int(rank))
        part_offset += len(raw)
        require(solution.shape == (65, len(columns)) and bool(np.isfinite(solution).all())
                and 0 <= int(rank) <= len(rows), "finite masked solution")
        require(residues.size == 0, "underdetermined residues is not a residual certificate")
        require(singular.shape == (len(rows),) and bool(np.isfinite(singular).all())
                and bool((singular >= 0).all()), "singular diagnostic shape/range")
        residual = left @ solution - rhs
        require(bool(np.isfinite(residual).all()), "finite explicitly recomputed residual")
        record.update(singular_values=[word(float(x)) for x in singular],
                      max_abs_residual=word(float(np.max(np.abs(residual)))),
                      residual_max_abs_per_column=[word(float(x)) for x in np.max(np.abs(residual), axis=0)],
                      construction_rank_cutoff=Q(65, 1 << 23))
        coefficients[:, columns] = solution
        result["work"]["nonempty_mask_groups"] += 1
        result["work"]["solver_residual_values"] += len(rows)*len(columns)
        result["work"]["solver_residual_logical_product_terms"] += len(rows)*len(columns)*65
        journal(out, "mask_group_completed", record)
    result["artifacts"][parts.name] = identity(parts.read_bytes())
    write_json(out / "MASK_GROUPS.json", result["fit_groups"])
    retained = save_npy(np, out, "C64.npy", coefficients, result)
    require(retained.shape == (65, 4096) and retained.dtype.str == "<f8"
            and retained.tobytes() == coefficients.tobytes(), "C64 serialization")
    return coefficients


def quantize_head(np, coefficients, fr, meta, binding, out, result):
    with np.errstate(over="raise", invalid="raise"):
        weight = np.array(coefficients[:64, :].T, dtype="<f4", order="C", copy=True)
        bias = np.array(coefficients[64, :], dtype="<f4", order="C", copy=True)
    require(bool(np.isfinite(weight).all() and np.isfinite(bias).all()),
            "finite F32 quantization; no fallback")
    result["work"]["parameter_quantizations"] = int(weight.size+bias.size)
    stored_w = save_npy(np, out, "HEAD.weight.f32.npy", weight, result)
    stored_b = save_npy(np, out, "HEAD.bias.f32.npy", bias, result)
    require(stored_w.shape == (4096, 64) and stored_b.shape == (4096,)
            and stored_w.dtype.str == stored_b.dtype.str == "<f4"
            and stored_w.flags.c_contiguous and stored_b.flags.c_contiguous
            and stored_w.tobytes() == weight.tobytes()
            and stored_b.tobytes() == bias.tobytes(), "F32 head full serialization readback")
    dw = stored_w.astype(np.float64) - coefficients[:64, :].T
    db = stored_b.astype(np.float64) - coefficients[64, :]
    wi, bi = int(np.argmax(np.abs(dw))), int(np.argmax(np.abs(db)))
    result["quantization"] = {
        "original_storage_dtype": "float32", "candidate_storage_dtype": "float32",
        "saved_hidden_dtype": "float64", "actual_head_arithmetic_dtype": "float64",
        "max_weight_difference": word(float(np.max(np.abs(dw)))),
        "max_weight_difference_index": [wi//64, wi % 64],
        "max_bias_difference": word(float(np.max(np.abs(db)))),
        "max_bias_difference_index": bi,
        "difference_diagnostics_are_not_the_gain_certificate": True}
    manifest = {
        "schema": "hepta.m02.single-head-parameter-overlay.v1",
        "replacement_state_dict_keys": ["decoder.2.weight", "decoder.2.bias"],
        "runtime_identity_name_prefix_only": "speech.",
        "original_F32_loading_checkpoint_identity": fr["original_checkpoint_identity"],
        "original_checkpoint_raw_bytes_reverified_this_execution": False,
        "comparison_silence_checkpoint_identity":
            result["comparison_checkpoint_bytes_verified"],
        "comparison_is_historical_zero_head_not_current_installation": True,
        "zero_head_parameter_identities":
            binding["candidate_provenance"]["excluded_selected_parameter_identities"],
        "hidden_source": {"identity": meta["hidden_identity"],
                          "metadata_identity": fr["input_files"]["HIDDEN.train.META.private.json"],
                          "original_checkpoint_identity": meta["original_checkpoint_identity"],
                          "scientific_source_freeze_sha256": meta["scientific_source_freeze_sha256"]},
        "coefficient_axes": ["64 hidden coordinates followed by bias", "4096 output samples"],
        "weight_axes": ["4096 output samples", "64 hidden coordinates"],
        "conversion": "F64 coefficients -> F32 stored tensors -> exact F64 promotion for fixed-H replay",
        "artifacts": {n: result["artifacts"][n] for n in (
            "C64.npy", "HEAD.weight.f32.npy", "HEAD.bias.f32.npy")},
        "full_checkpoint": False, "checkpoint_loaded_or_installed": False,
        "Torch_or_HIA_forward_executed": False, "fixed_development_only": True}
    result["artifacts"]["HEAD_MANIFEST.json"] = write_json(out/"HEAD_MANIFEST.json", manifest)
    result["head_constructed"] = True
    result["serialized_head_readback_passed"] = True
    journal(out, "quantized_head_serialized", result["quantization"])
    return stored_w.tolist(), stored_b.tolist()


def actual_outputs(np, hidden, weights, biases, target, data, previous, old,
                   saved, lengths, out, result):
    hf, rf = hidden.tolist(), target.tolist()
    require(all(type(x) is float for row in hf for x in row)
            and all(type(x) is float for row in weights for x in row)
            and all(type(x) is float for x in biases), "preconverted Python floats")
    prediction = np.full((64, 4096), np.nan, dtype="<f8")
    pcm = data["speech.train.s16le"]
    old_c = [fraction(x) for x in saved["rays"][0]["mse_C"]]
    require(len(old_c) == 64 and all(0 <= c <= 1 for c in old_c), "saved exact C")
    require(all([fraction(x) for x in ray["mse_C"]] == old_c for ray in saved["rays"]),
            "all old rays share target C")
    rows, c_list, a_list, q_list, y0 = [], [], [], [], []
    base_errors, transfer_errors, direct_errors = [], [], []
    result["actual_rows"] = rows
    digest = hashlib.sha256()
    matched = 0
    output_l1 = output_l2 = logit_l1 = logit_l2 = 0.0
    output_max = logit_max = 0.0
    output_max_at = logit_max_at = None
    base_mses, new_mses = [], []
    work = result["work"]
    for i, n in enumerate(lengths):
        hrow = hf[i]
        zero_acc = head_acc = 0.0
        sum_c = sum_a = sum_q = 0
        for j in range(n):
            wrow = weights[j]
            acc = 0.0
            for hv, wv in zip(hrow, wrow):
                product = hv * wv
                acc = acc + product
            work["head_scalar_products"] += 64
            work["head_scalar_inner_adds"] += 64
            acc = acc + biases[j]
            work["head_scalar_bias_adds"] += 1
            require(math.isfinite(acc), "finite quantized-head preactivation")
            work["head_tanh_calls"] += 1
            p = math.tanh(acc)
            require(math.isfinite(p) and -1 <= p <= 1, "actual head output range")
            prediction[i, j] = p
            digest.update(struct.pack("<Q", bits(p)))
            matched += int(bits(p) == bits(rf[i][j]))
            od, ld = abs(p-rf[i][j]), abs(acc-rf[i][j])
            output_l1 += od
            output_l2 += od*od
            logit_l1 += ld
            logit_l2 += ld*ld
            if od > output_max:
                output_max, output_max_at = od, [i, j]
            if ld > logit_max:
                logit_max, logit_max_at = ld, [i, j]
            integer_target = struct.unpack_from("<h", pcm, 2*(i*4096+j))[0]
            t = float(integer_target)/32768.0
            require(-1 <= t <= 1 and units(t) == integer_target << 1059,
                    "exact normalized PCM word")
            u = units(p)
            sum_c += integer_target*integer_target
            sum_a += integer_target*u
            sum_q += u*u
            work["new_target_exact_square_terms"] += 1
            work["new_target_head_exact_products"] += 1
            work["new_head_exact_square_terms"] += 1
            delta = p-t
            square = delta*delta
            head_acc = head_acc+square
            zero_delta = 0.0-t
            zero_square = zero_delta*zero_delta
            zero_acc = zero_acc+zero_square
            work["candidate_mse_square_terms"] += 1
            work["baseline_mse_square_terms"] += 1
            work["actual_valid_head_outputs"] += 1
            work["valid_pcm_samples_decoded"] += 1
        c, a, q = Q(sum_c, n*(1 << 30)), Q(sum_a, n*(1 << 1089)), Q(sum_q, n*(1 << 2148))
        require(c == old_c[i] and 0 <= c <= 1 and 0 <= q <= 1 and a*a <= c*q,
                "new direct moments and original C")
        bmse, hmse = zero_acc/n, head_acc/n
        bquality, hquality = -0.25-0.5*bmse, -0.25-0.5*hmse
        baseline_ideal = -Q(1, 4)-c/2
        head_ideal = -Q(1, 4)-(c-2*a+q)/2
        teacher_ideal = fraction(old["actual_rows"][i]["ideal_quality"])
        require(all(-4 <= x <= 0 for x in (
            baseline_ideal, head_ideal, teacher_ideal, exact(bquality), exact(hquality))),
                "all reference and actual quality endpoints in [-4,0]")
        require(word(bquality) == previous["baseline_quality_words"][i],
                "actual zero-head quality word differs from old receipt")
        e0 = abs(exact(bquality)-baseline_ideal)
        require(e0 == fraction(previous["baseline_quality_error_exact"][i]),
                "old endpoint exact error")
        ea, eb = abs(exact(hquality)-teacher_ideal), abs(exact(hquality)-head_ideal)
        rows.append({"row": i, "length": n, "C": c, "A": a, "Q": q,
                     "baseline_mse": word(bmse), "head_mse": word(hmse),
                     "baseline_quality": word(bquality), "head_quality": word(hquality),
                     "baseline_ideal_quality": baseline_ideal,
                     "teacher_ideal_quality": teacher_ideal, "head_ideal_quality": head_ideal,
                     "baseline_error": e0, "transfer_A_new_endpoint_error": ea,
                     "direct_B_new_endpoint_error": eb})
        c_list.append(c)
        a_list.append(a)
        q_list.append(q)
        y0.append(baseline_ideal)
        base_errors.append(e0)
        transfer_errors.append(ea)
        direct_errors.append(eb)
        base_mses.append(bmse)
        new_mses.append(hmse)
        work["actual_quality_rows_each_endpoint"] += 1
        journal(out, "head_and_quality_row_completed", {"row": i, "length": n})
    result["valid_head_output_words_sha256"] = digest.hexdigest()
    result["exact_valid_target_word_match_count"] = matched
    result["exact_valid_target_words_equal"] = matched == 219723
    result["residual_diagnostics"] = {
        "valid_words": 219723, "output_max_abs": word(output_max), "output_max_at": output_max_at,
        "output_mean_abs": word(output_l1/219723), "output_mean_square": word(output_l2/219723),
        "logit_max_abs": word(logit_max), "logit_max_at": logit_max_at,
        "logit_mean_abs": word(logit_l1/219723), "logit_mean_square": word(logit_l2/219723),
        "relative_to": "restored floating Rhat; not the ideal real R",
        "not_a_substitute_for_exact_quality_error_certificates": True}
    kept = save_npy(np, out, "HEAD_OUTPUT.valid.npy", prediction, result)
    require(kept.shape == prediction.shape and kept.dtype.str == "<f8"
            and kept.tobytes() == prediction.tobytes(), "head output serialization")
    bm, hm = 0.0, 0.0
    for b, h in zip(base_mses, new_mses):
        bm = bm+b
        hm = hm+h
    bm, hm = bm/64.0, hm/64.0
    require(word(bm) == previous["rows"][0]["baseline_native_mean_mse"],
            "old actual baseline mean word")
    result["native_mean_mse"] = {"baseline": word(bm), "head": word(hm),
                               "word_decrease_exact": exact(bm)-exact(hm)}
    return c_list, a_list, q_list, y0, base_errors, transfer_errors, direct_errors


def certify(old, groups, moments, result):
    c_list, a_list, q_list, y0, base_errors, transfer_errors, direct_errors = moments
    means = {g: sum((y0[i] for i in ii), Q(0))/16 for g, ii in groups.items()}
    mu_box = ((min(means.values())-4)/2, max(means.values())/2)
    require(mu_box == tuple(fraction(x) for x in old["uniform_mu_box"]),
            "same baseline all-source/image mu box")
    theta_box = (4*BETA/9, BETA)
    old_by_name = {g["name"]: g for g in old["group_bounds"]}
    new_groups, corners = [], []
    for g, ii in groups.items():
        d = sum((a_list[i] for i in ii), Q(0))/32
        h = sum((y0[i]*a_list[i] for i in ii), Q(0))/32
        q = sum((q_list[i] for i in ii), Q(0))/32
        local = []
        for theta in theta_box:
            for mu in mu_box:
                value = (1+theta*mu)*d-theta*h
                corners.append({"source": g, "theta": theta, "mu": mu, "gamma": value})
                local.append(value)
        gamma = min(local)
        ra = K*sum((base_errors[i]+transfer_errors[i] for i in ii), Q(0))/32
        rb = K*sum((base_errors[i]+direct_errors[i] for i in ii), Q(0))/32
        old_b = fraction(old_by_name[g]["ideal_F_lower"])
        direct_b = gamma-(1+8*BETA)*q/2
        new_groups.append({
            "name": g, "indices": ii, "d": d, "h": h, "q": q,
            "direct_gamma": gamma, "direct_ideal_F_lower": direct_b,
            "direct_B_both_endpoint_error": rb, "direct_B_actual_F_lower": direct_b-rb,
            "direct_B_positive": direct_b > rb, "exact_MSE_decrease": 4*d-2*q,
            "old_teacher_ideal_F_lower": old_b, "transfer_A_both_endpoint_error": ra,
            "transfer_A_actual_F_lower": old_b-ra, "transfer_A_positive": old_b > ra})
    require(len(corners) == 16, "all sixteen direct corners retained")
    gamma = min(c["gamma"] for c in corners)
    qmax = max(g["q"] for g in new_groups)
    bdirect = gamma-(1+8*BETA)*qmax/2
    old_b = fraction(old["ideal_uniform_F_lower"])
    ra = max(g["transfer_A_both_endpoint_error"] for g in new_groups)
    rb = max(g["direct_B_both_endpoint_error"] for g in new_groups)
    anet, bnet = old_b-ra, bdirect-rb
    result["certificates"] = {
        "beta": BETA, "K": K, "theta_endpoints": theta_box, "uniform_mu_box": mu_box,
        "fixed_source_probabilities": "any pi in the simplex over all four sources",
        "speech_mass": Q(1, 2), "unchanged_image_mass": Q(1, 2),
        "unchanged_image_quality_law": "any originally admissible law supported in [-4,0]",
        "alpha": Q(1), "groups": new_groups, "all_direct_corners": corners,
        "transfer_A": {"old_ideal_B": old_b, "both_endpoint_Rmax": ra,
                       "actual_F_lower": anet, "positive": anet > 0},
        "direct_B": {"gamma": gamma, "qmax": qmax, "ideal_B": bdirect,
                     "both_endpoint_Rmax": rb, "actual_F_lower": bnet, "positive": bnet > 0}}
    require(anet <= 0 or all(g["transfer_A_positive"] for g in new_groups),
            "A uniform/per-source reconciliation")
    require(bnet <= 0 or all(g["direct_B_positive"] for g in new_groups),
            "B uniform/per-source reconciliation")
    result["transfer_A_positive"] = anet > 0
    result["direct_B_positive"] = bnet > 0
    result["fixed_development_certificate_positive"] = anet > 0 or bnet > 0
    result["display"] = {"transfer_A_F_lower": format(float(anet), ".17g"),
                         "direct_B_F_lower": format(float(bnet), ".17g"),
                         "direct_gamma": format(float(gamma), ".17g"),
                         "direct_qmax": format(float(qmax), ".17g")}
    result["claims"] = {
        "single_data_fitted_head": True, "same_candidate_used_for_both_checks": True,
        "fixed_development_sources_only": True, "arbitrary_mixture_of_four_fixed_sources": True,
        "exact_training_valid_word_reproduction": result["exact_valid_target_words_equal"],
        "OOF_function_equal_on_unseen_inputs": False, "fresh_holdout": False,
        "original_full_model_forward_executed": False, "Torch_or_HIA_forward_executed": False,
        "complete_checkpoint_created_or_loaded": False, "production_adoption": False,
        "execution_cost_to_quality_measured": False, "new_source_qualification": False,
        "old_failed_validation_retained": True, "B_only_is_not_teacher_reproduction": True}


def execute(fr, out, result):
    np, la, pools = numeric_runtime(fr, result)
    data, previous, old, saved, meta, binding, lengths, groups, archive = prepare_data(fr, out, result)
    target = restore_target(np, data, lengths, out, result)
    hraw = archive_member(archive, fr["archive_members"]["hidden"], result["archive_members_opened"])
    offset = npy_header(hraw, (64, 64))
    hidden = np.frombuffer(hraw, dtype="<f8", offset=offset).reshape(64, 64).copy()
    require(bool(np.isfinite(hidden).all() and (np.abs(hidden) <= 1).all()),
            "actual frozen hidden finite/unit range")
    result["work"]["hidden_numeric_values_read"] = 4096
    coefficients = solve_head(np, la, hidden, target, lengths, out, result)
    weights, biases = quantize_head(np, coefficients, fr, meta, binding, out, result)
    moments = actual_outputs(np, hidden, weights, biases, target, data, previous,
                             old, saved, lengths, out, result)
    certify(old, groups, moments, result)
    work = result["work"]
    expected = {
        "head_candidate_count": 1, "hidden_numeric_values_read": 4096,
        "metadata_train_rows_bound": 64, "target_restore_source_terms": 878892,
        "restored_valid_target_words": 219723, "solver_residual_values": 219723,
        "solver_residual_logical_product_terms": 14281995, "parameter_quantizations": 266240,
        "head_scalar_products": 14062272, "head_scalar_inner_adds": 14062272,
        "head_scalar_bias_adds": 219723, "head_tanh_calls": 219723,
        "actual_valid_head_outputs": 219723, "valid_pcm_samples_decoded": 219723,
        "new_target_exact_square_terms": 219723, "new_target_head_exact_products": 219723,
        "new_head_exact_square_terms": 219723, "candidate_mse_square_terms": 219723,
        "baseline_mse_square_terms": 219723, "actual_quality_rows_each_endpoint": 64}
    require(all(work[k] == v for k, v in expected.items()), "completed work count reconciliation")
    require(work["data_fit_started"] and
            1 <= work["lstsq_calls"] == work["nonempty_mask_groups"] <= 64,
            "one candidate and completed mask-group solves")
    require(result["archive_members_opened"] == [
        "results/private/SELECTED_PROVISIONAL.speech.pt", "results/private/HIDDEN.train.npy"],
        "only named model/train archive members opened")
    after_pools = [x for x in pools.threadpool_info() if x.get("user_api") == "blas"]
    require(all(x.get("num_threads") == 1 for x in after_pools), "final single-thread BLAS gate")
    result["numeric_runtime"]["threadpools_after"] = after_pools
    for name, pin in fr["input_files"].items():
        require(read_file(pin) == data[name], "input changed during execution: " + name)
    require(read_file(fr["archive"]) == archive, "original archive changed")
    result["input_bytes_before_after_equal"] = True
    journal(out, "both_pre_registered_certificates_completed", result["display"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze-sha256", required=True)
    args = parser.parse_args()
    begin, begin_cpu = time.perf_counter(), time.process_time()
    raw_freeze = (ROOT/"HEAD_FREEZE.json").read_bytes()
    require(sha(raw_freeze) == args.freeze_sha256, "HEAD_FREEZE exact identity")
    fr = json.loads(raw_freeze)
    require(fr["schema"] == "hepta.m02.single-head-execution-freeze.v1"
            and fr["candidate_family"] == "masked-gelsd-65eps32-Rhat-f32-v1"
            and fr["cond_exact"] == {"numerator": "65", "denominator": "8388608"},
            "one pre-registered family")
    for pin in fr["source_files"]:
        hash_file(pin)
    out = ROOT/"execution01"
    out.mkdir(exist_ok=False)
    write_json(out/"STARTED.json", {
        "schema": "hepta.m02.single-head-started.v1",
        "freeze_sha256": args.freeze_sha256, "pid": os.getpid(),
        "wall_time_ns": time.time_ns(), "automatic_retry": False,
        "candidate_count_pre_registered": 1, "root_review_required_before_invocation": True})
    names = (
        "head_candidate_count", "metadata_train_rows_bound", "target_restore_source_terms",
        "restored_valid_target_words", "hidden_numeric_values_read", "lstsq_calls",
        "nonempty_mask_groups", "solver_residual_values", "solver_residual_logical_product_terms",
        "parameter_quantizations", "head_scalar_products", "head_scalar_inner_adds",
        "head_scalar_bias_adds", "head_tanh_calls", "actual_valid_head_outputs",
        "valid_pcm_samples_decoded", "new_target_exact_square_terms",
        "new_target_head_exact_products", "new_head_exact_square_terms",
        "candidate_mse_square_terms", "baseline_mse_square_terms", "actual_quality_rows_each_endpoint")
    result = {
        "schema": "hepta.m02.single-head-quantized-actual.v1",
        "freeze_sha256": args.freeze_sha256, "passed": False, "protocol_completed": False,
        "head_constructed": False, "serialized_head_readback_passed": False,
        "transfer_A_positive": False, "direct_B_positive": False,
        "fixed_development_certificate_positive": False, "exact_valid_target_words_equal": False,
        "automatic_retry": False, "work": {k: 0 for k in names}, "artifacts": {},
        "archive_members_opened": [], "new_original_full_model_forward_calls": 0,
        "validation_test_numeric_reads": 0, "image_numeric_reads": 0,
        "H_or_Cloud_calls": 0, "new_dependency_installs": 0, "complete_checkpoint_created": False}
    result["work"]["data_fit_started"] = False
    result["work"]["head_candidates_pre_registered"] = 1
    exit_code = 1
    reserve = None
    try:
        resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
        resource.setrlimit(resource.RLIMIT_CPU, (40, 40))
        resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_LIMIT, FILE_LIMIT))
        allowed = os.sched_getaffinity(0)
        require(bool(allowed), "available CPU affinity")
        os.sched_setaffinity(0, {min(allowed)})
        priority = os.getpriority(os.PRIO_PROCESS, 0)
        if priority < 10:
            os.nice(10-priority)
        def alarm(_signum, _frame):
            raise TimeoutError("single-head body wall limit: 60 seconds")
        signal.signal(signal.SIGALRM, alarm)
        signal.alarm(60)
        reserve = bytearray(1 << 20)
        execute(fr, out, result)
        for pin in fr["source_files"] + fr["runtime_files"]:
            hash_file(pin)
        require((ROOT/"HEAD_FREEZE.json").read_bytes() == raw_freeze, "freeze changed")
        result.update(passed=True, protocol_completed=True, error=None,
                      source_and_runtime_hashes_before_after_equal=True)
        exit_code = 0
    except BaseException as exc:
        result["error"] = {"type": type(exc).__name__, "message": str(exc),
                           "traceback": traceback.format_exc()}
    finally:
        signal.alarm(0)
        reserve = None
        result["runtime"] = {
            "elapsed_seconds": time.perf_counter()-begin,
            "cpu_seconds": time.process_time()-begin_cpu, "python": sys.version,
            "pid": os.getpid(), "cpu_affinity": sorted(os.sched_getaffinity(0)),
            "nice": os.getpriority(os.PRIO_PROCESS, 0),
            "max_rss_KiB_Linux": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "rlimit_as": resource.getrlimit(resource.RLIMIT_AS),
            "rlimit_cpu": resource.getrlimit(resource.RLIMIT_CPU),
            "rlimit_fsize": resource.getrlimit(resource.RLIMIT_FSIZE)}
        inventory, total = {}, 0
        for path in sorted(out.iterdir()):
            if path.is_file() and path.name != "RESULT.json":
                raw = path.read_bytes()
                require(len(raw) <= FILE_LIMIT, "output individual file cap")
                inventory[path.name] = identity(raw)
                total += len(raw)
        result["artifact_manifest_before_RESULT"] = inventory
        result["artifact_bytes_before_RESULT"] = total
        preview = (json.dumps(encode(result), ensure_ascii=False, indent=2,
                              allow_nan=False)+"\n").encode()
        require(len(preview) <= FILE_LIMIT and total+len(preview) <= TOTAL_LIMIT,
                "output total byte cap")
        write_json(out/"RESULT.json", result)
    print(json.dumps({"protocol_completed": result["protocol_completed"],
                      "head_constructed": result["head_constructed"],
                      "transfer_A_positive": result["transfer_A_positive"],
                      "direct_B_positive": result["direct_B_positive"],
                      "work": result["work"], "runtime": result["runtime"],
                      "display": result.get("display")}, allow_nan=False))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
