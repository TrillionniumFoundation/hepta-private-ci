"""One pre-registered Gram/FW construction and one quantized head; root dispatch only."""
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
K = 1 + 4*BETA
FILE_LIMIT = 16 << 20
TOTAL_LIMIT = 64 << 20
FW_LIMIT = 4096
SOURCE_NAMES = ["george", "jackson", "lucas", "nicolas"]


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



def numeric_runtime(fr, result):
    require(sys.version.split()[0] == "3.12.16", "fixed Python version")
    require((sys.float_info.radix, sys.float_info.mant_dig,
             sys.float_info.max_exp, sys.float_info.min_exp) == (2, 53, 1024, -1021),
            "binary64 runtime")
    for name in fr["single_thread_environment"]:
        require(os.environ.get(name) == "1", "single-thread environment: " + name)
    for pin in fr["runtime_files"]:
        hash_file(pin)
    import numpy as np
    import threadpoolctl
    require(np.__version__ == "2.3.5"
            and importlib.metadata.version("threadpoolctl") == "3.6.0",
            "fixed numeric versions")
    blas = [x for x in threadpoolctl.threadpool_info() if x.get("user_api") == "blas"]
    expected = {str(Path(p).resolve()) for p in fr["blas_library_paths"]}
    require({str(Path(p["filepath"]).resolve()) for p in blas} == expected
            and all(p.get("num_threads") == 1 for p in blas),
            "actual single-thread BLAS identity")
    require("torch" not in sys.modules and "scipy" not in sys.modules,
            "no Torch or SciPy solver import")
    result["numeric_runtime"] = {
        "numpy": np.__version__, "threadpoolctl": "3.6.0", "threadpools_before": blas,
        "construction": "pinned NumPy binary64 matmul/reductions plus fixed scalar FW",
        "forward": "Python float separate products and left-fold adds; bias last; math.tanh"}
    return np, threadpoolctl


def prepare_data(fr, out, result):
    data = {name: read_file(pin) for name, pin in fr["input_files"].items()}
    previous = json.loads(data["PREVIOUS_SINGLE_HEAD_RESULT.json"])
    prior_freeze = json.loads(data["PREVIOUS_SINGLE_HEAD_FREEZE.json"])
    manifest = json.loads(data["INPUT_MANIFEST.json"])
    meta = json.loads(data["HIDDEN.train.META.private.json"])
    binding = json.loads(data["FROZEN_HEAD_INPUT_BINDINGS.json"])
    require(previous["passed"] and previous["protocol_completed"]
            and not previous["transfer_A_positive"] and not previous["direct_B_positive"],
            "the old completed negative candidate is retained")
    require(previous["freeze_sha256"] == sha(data["PREVIOUS_SINGLE_HEAD_FREEZE.json"]),
            "prior negative candidate freeze")
    for name in ("INPUT_MANIFEST.json", "speech.train.s16le",
                 "speech.train.valid.u32le", "HIDDEN.train.META.private.json",
                 "FROZEN_HEAD_INPUT_BINDINGS.json", "RANK8_SOURCE_FREEZE.json"):
        require(identity(data[name]) ==
                {k: prior_freeze["input_files"][name][k] for k in ("bytes", "sha256")},
                "same fixed train/metadata input: " + name)
    require(sha(data["RANK8_SOURCE_FREEZE.json"]) ==
            fr["scientific_source_freeze_sha256"], "original scientific source freeze")
    lengths = list(struct.unpack("<64I", data["speech.train.valid.u32le"]))
    require(all(1 <= n <= 4096 for n in lengths) and sum(lengths) == 219723,
            "fixed effective lengths")
    require(len(data["speech.train.s16le"]) == 64*4096*2, "PCM train byte extent")
    records = manifest["speech"]["split_records"]["train"]["selected_records"]
    require(len(records) == 64 and meta["split"] == "train"
            and meta["shape"] == [64, 64] and meta["dtype"] == "float64"
            and meta["input_manifest_sha256"] == sha(data["INPUT_MANIFEST.json"]),
            "fixed hidden metadata provenance")
    require(meta["original_checkpoint_identity"] == fr["original_checkpoint_identity"]
            and meta["scientific_source_freeze_sha256"] == fr["scientific_source_freeze_sha256"],
            "whole original checkpoint and feature source")
    require(meta["hidden_identity"] ==
            {k: fr["archive_members"]["hidden"][k] for k in ("bytes", "sha256")},
            "hidden payload identity")
    require(len(meta["original_parameter_identities"]) == 22
            and meta["original_parameter_identities"] == binding["original_speech_parameter_identities"],
            "all original feature-model parameter identities")
    require(len(meta["rows"]) == len(previous["actual_rows"]) == 64, "64 ordered train rows")
    for i, (mr, rec, n, old) in enumerate(zip(meta["rows"], records, lengths, previous["actual_rows"])):
        require(mr["local_row"] == old["row"] == i
                and mr["valid_samples"] == rec["valid_samples"] == old["length"] == n
                and mr["source_row"] == rec["source_row"]
                and mr["canonical_original_record_sha256"] == rec["canonical_original_record_sha256"]
                and mr["pcm_prefix_sha256"] == rec["pcm_prefix_sha256"],
                "original row identity/order " + str(i))
        require(-4 <= fraction(old["baseline_ideal_quality"]) <= 0
                and -4 <= exact(read_word(old["baseline_quality"])) <= 0,
                "saved zero endpoint quality range")
    groups = {g: [i for i, rec in enumerate(records) if rec["speaker"] == g]
              for g in SOURCE_NAMES}
    old_groups = previous["certificates"]["groups"]
    require([g["name"] for g in old_groups] == SOURCE_NAMES
            and groups == {g["name"]: g["indices"] for g in old_groups}
            and all(len(ii) == 16 for ii in groups.values())
            and sorted(i for ii in groups.values() for i in ii) == list(range(64)),
            "all four fixed development sources and original probabilities")
    prov = binding["candidate_provenance"]
    require(prov["actual_selected"] == "silence" and not prov["rank8_candidate_adopted"],
            "historical zero-head comparison")
    require(prov["excluded_selected_checkpoint"] ==
            {k: fr["archive_members"]["comparison_checkpoint"][k] for k in ("bytes", "sha256")},
            "historical whole comparison checkpoint identity")
    for suffix, count, shape in (("weight", 4096*64, [4096, 64]), ("bias", 4096, [4096])):
        p = prov["excluded_selected_parameter_identities"]["speech.decoder.2." + suffix]
        require(p["dtype"] == "torch.float64" and p["device"] == "cpu"
                and p["shape"] == shape and p["sha256"] == sha(bytes(count*8)),
                "historical actual zero-head parameter identity")
    archive = read_file(fr["archive"])
    old_model = archive_member(archive, fr["archive_members"]["comparison_checkpoint"],
                               result["archive_members_opened"])
    result["comparison_checkpoint_bytes_verified"] = identity(old_model)
    result["prior_negative_result_identity"] = identity(data["PREVIOUS_SINGLE_HEAD_RESULT.json"])
    result["old_negative_candidate_unchanged"] = True
    result["work"]["metadata_train_rows_bound"] = 64
    journal(out, "fixed_train_and_prior_negative_bound",
            {"sources": SOURCE_NAMES, "valid_coordinates": 219723})
    return data, previous, meta, binding, lengths, groups, archive


def features_and_targets(np, fr, data, previous, lengths, groups, archive, out, result):
    hraw = archive_member(archive, fr["archive_members"]["hidden"],
                          result["archive_members_opened"])
    offset = npy_header(hraw, (64, 64))
    hidden = np.frombuffer(hraw, dtype="<f8", offset=offset).reshape(64, 64).copy()
    require(bool(np.isfinite(hidden).all() and (np.abs(hidden) <= 1).all()),
            "actual fixed hidden finite and in [-1,1]")
    result["work"]["hidden_numeric_values_read"] = 4096
    phi = np.empty((64, 65), dtype="<f8")
    phi[:, :64], phi[:, 64] = hidden, 1.0
    target = np.zeros((64, 4096), dtype="<f8")
    integers, c_values, y0 = [], [], []
    pcm = data["speech.train.s16le"]
    for i, n in enumerate(lengths):
        row, square_sum = [], 0
        for j in range(n):
            integer = struct.unpack_from("<h", pcm, 2*(i*4096+j))[0]
            t = float(integer)/32768.0
            require(-1 <= t <= 1 and units(t) == integer << 1059,
                    "exact finite normalized PCM")
            row.append(integer)
            target[i, j] = t/n
            square_sum += integer*integer
            result["work"]["train_pcm_coordinates_decoded"] += 1
            result["work"]["target_float_normalizations_construction"] += 1
            result["work"]["target_length_normalizations"] += 1
            result["work"]["new_target_exact_square_terms"] += 1
        c = Q(square_sum, n*(1 << 30))
        y = -Q(1, 4)-c/2
        require(c == fraction(previous["actual_rows"][i]["C"])
                and y == fraction(previous["actual_rows"][i]["baseline_ideal_quality"])
                and 0 <= c <= 1 and -4 <= y <= 0,
                "actual target C and zero endpoint match original")
        integers.append(row)
        c_values.append(c)
        y0.append(y)
    require(bool(np.isfinite(target).all()), "finite length-normalized targets")
    means = {g: sum((y0[i] for i in ii), Q(0))/16 for g, ii in groups.items()}
    mu = ((min(means.values())-4)/2, max(means.values())/2)
    theta = (4*BETA/9, BETA)
    require(mu == tuple(fraction(x) for x in previous["certificates"]["uniform_mu_box"])
            and theta == tuple(fraction(x) for x in previous["certificates"]["theta_endpoints"]),
            "same all-source baseline mu/theta box")
    coefficients = np.zeros((16, 64), dtype="<f8")
    corner_rows = []
    index = 0
    for g, ii in groups.items():
        for th in theta:
            for mu_value in mu:
                values = [Q(0) for _ in range(64)]
                for i in ii:
                    values[i] = (1+th*mu_value-th*y0[i])/32
                    coefficients[index, i] = float(values[i])
                    result["work"]["corner_nonzero_coefficient_conversions"] += 1
                corner_rows.append({"index": index, "source": g, "theta": th,
                                    "mu": mu_value, "exact_coefficients": values})
                index += 1
    require(index == 16 and bool(np.isfinite(coefficients).all()),
            "all sixteen finite corner coefficient rows")
    result["artifacts"]["CORNERS_EXACT.json"] = write_json(
        out/"CORNERS_EXACT.json", {
            "beta": BETA, "speech_mass": Q(1, 2), "mu_box": mu, "theta_box": theta,
            "baseline_exact_quality": y0, "corners": corner_rows,
            "T_definition": "valid t_ij/n_i; zero outside mask is an outer-product definition, not an added zero target constraint"})
    journal(out, "fixed_features_targets_and_corner_coefficients_ready")
    return hidden, phi, target, coefficients, integers, c_values, y0, mu, theta



def gram_probe(np, gram, lam, work):
    q = np.matmul(gram, np.asarray(lam, dtype="<f8")).tolist()
    work["FW_gram_vector_products"] += 256
    r = 0.0
    for x, y in zip(lam, q):
        r = r+x*y
    work["FW_quadratic_scalar_products"] += 16
    require(all(math.isfinite(x) for x in q) and math.isfinite(r), "finite Gram probe")
    chosen = min(range(16), key=lambda j: (q[j], j))
    gamma, gap = q[chosen], r-q[chosen]
    d = (float(gram[chosen, chosen])-2.0*q[chosen])+r
    require(all(math.isfinite(x) for x in (gamma, gap, d)), "finite FW diagnostics")
    return q, r, chosen, gamma, gap, d


def construct_fw(np, phi, target, corner_coefficients, out, result):
    work = result["work"]
    work["data_fit_started"] = True
    work["new_data_fits"] = 1
    journal(out, "new_Gram_FW_fit_started", {"iteration_limit": FW_LIMIT})
    feature_gram = np.matmul(phi, phi.T)
    work["feature_Gram_logical_products"] = 64*64*65
    target_gram = np.matmul(target, target.T)
    work["target_Gram_logical_products"] = 64*64*4096
    kernel = feature_gram*target_gram
    work["kernel_entry_products"] = 64*64
    left = np.matmul(corner_coefficients, kernel)
    raw_gram = np.matmul(left, corner_coefficients.T)
    work["corner_Gram_logical_products"] = 16*64*64+16*64*16
    require(bool(np.isfinite(kernel).all() and np.isfinite(raw_gram).all()),
            "finite row kernel and corner Gram")
    symmetry_difference = float(np.max(np.abs(raw_gram-raw_gram.T)))
    gram = (raw_gram+raw_gram.T)*0.5
    work["Gram_symmetrization_entries"] = 16*16
    require(bool(np.isfinite(gram).all()), "finite symmetrized approximate Gram")
    for name, value in (("K64.npy", kernel), ("G16.raw.npy", raw_gram),
                        ("G16.symmetric.npy", gram),
                        ("CORNER_COEFFICIENTS.f64.npy", corner_coefficients)):
        saved = save_npy(np, out, name, value, result)
        require(saved.dtype.str == "<f8" and saved.tobytes() == value.tobytes(),
                "construction matrix byte readback: " + name)
    result["Gram"] = {
        "target_matrix_definition": "T_ij=t_ij/n_i on valid coordinates, zero elsewhere",
        "row_kernel": "(Phi @ Phi.T) elementwise (T @ T.T)",
        "corner_matrix": "(A @ K) @ A.T",
        "symmetrization": "(G_raw + G_raw.T)*0.5 in binary64; no PSD projection",
        "raw_max_abs_asymmetry": word(symmetry_difference),
        "exact_PSD_certified": False,
        "epsilon_Gram_error_bound": None, "machine_probe_error_bounds": None,
        "all_Gram_values_are_construction_diagnostics": True}
    lam = [1.0/16.0 for _ in range(16)]
    result["FW"] = {
        "objective_convention": "f(C)=||C||_F^2/2",
        "initial_lambda_words": [word(x) for x in lam],
        "initialization": "uniform16",
        "tie_rule": "smallest corner index among exactly equal computed q values",
        "iteration_limit": FW_LIMIT, "automatic_restart": False,
        "exact_optimality_or_direction_certificate": False}
    stop = "fixed_4096_iteration_budget"
    with (out/"FW_STEPS.jsonl").open("xb", buffering=0) as stream:
        for iteration in range(FW_LIMIT):
            q, r, chosen, gamma, gap, d = gram_probe(np, gram, lam, work)
            work["FW_iterations"] += 1
            row = {"iteration": iteration, "chosen": chosen, "q": [word(x) for x in q],
                   "r": word(r), "f_half_norm_diagnostic": word(0.5*r),
                   "gamma_diagnostic": word(gamma), "gap_diagnostic": word(gap),
                   "D_diagnostic": word(d), "eta": None, "branch": None}
            if d < 0.0:
                row["branch"] = "negative_D_rejected_without_clipping"
                stream.write((json.dumps(row)+"\n").encode())
                os.fsync(stream.fileno())
                result["FW"]["stop_reason"] = row["branch"]
                raise ValueError("negative approximate FW D; no epsilon certificate or retry")
            if d == 0.0:
                if gap > 0.0:
                    row["branch"] = "zero_D_positive_gap_rejected"
                    stream.write((json.dumps(row)+"\n").encode())
                    os.fsync(stream.fileno())
                    result["FW"]["stop_reason"] = row["branch"]
                    raise ValueError("zero D with positive computed gap")
                eta = 0.0
                row["branch"] = "zero_D_nonpositive_gap_stop_diagnostic_only"
                stop = row["branch"]
            elif gap <= 0.0:
                eta = 0.0
                row["branch"] = "nonpositive_computed_gap_stop_diagnostic_only"
                stop = row["branch"]
            else:
                eta = min(1.0, max(0.0, gap/d))
                require(math.isfinite(eta) and 0.0 < eta <= 1.0, "positive finite FW segment step")
                row["branch"] = "fixed_segment_update"
            row["eta"] = word(eta)
            stream.write((json.dumps(row)+"\n").encode())
            if iteration % 64 == 63:
                os.fsync(stream.fileno())
            if eta == 0.0:
                break
            updated = [(1.0-eta)*x for x in lam]
            updated[chosen] = updated[chosen]+eta
            total = 0.0
            for x in updated:
                require(math.isfinite(x) and x >= 0.0, "nonnegative finite FW weight")
                total = total+x
            require(math.isfinite(total) and total > 0.0, "positive FW weight sum")
            lam = [x/total for x in updated]
            require(all(math.isfinite(x) and x >= 0.0 for x in lam), "normalized working weights")
            work["FW_updates"] += 1
        os.fsync(stream.fileno())
    q, r, chosen, gamma, gap, d = gram_probe(np, gram, lam, work)
    exact_weights = [exact(x) for x in lam]
    denominator = sum(exact_weights, Q(0))
    require(denominator > 0 and all(x >= 0 for x in exact_weights), "final raw positive weights")
    normalized = [x/denominator for x in exact_weights]
    require(sum(normalized, Q(0)) == 1 and all(x >= 0 for x in normalized),
            "exact normalized simplex interpretation")
    assembly_lambda = np.asarray([float(x) for x in normalized], dtype="<f8")
    require(bool(np.isfinite(assembly_lambda).all() and (assembly_lambda >= 0).all()),
            "finite assembly lambda conversion")
    result["FW"].update({
        "stop_reason": stop, "iterations": work["FW_iterations"], "updates": work["FW_updates"],
        "final_working_weights": [word(x) for x in lam],
        "final_q_diagnostic": [word(x) for x in q],
        "final_r_diagnostic": word(r), "final_gamma_diagnostic": word(gamma),
        "final_gap_diagnostic": word(gap),
        "negative_computed_gap_retained": gap < 0.0,
        "exact_normalized_lambda": normalized,
        "assembly_lambda_words": [word(float(x)) for x in assembly_lambda],
        "normalization_and_assembly_error_bound_tau": None,
        "float_assembled_head_convex_hull_membership_certified": False})
    result["artifacts"]["FW_FINAL.json"] = write_json(out/"FW_FINAL.json", result["FW"])
    save_npy(np, out, "LAMBDA_ASSEMBLY.f64.npy", assembly_lambda, result)
    sample_weights = np.matmul(corner_coefficients.T, assembly_lambda)
    work["sample_weight_logical_products"] = 64*16
    scaled_phi = phi.T*sample_weights[None, :]
    work["assembly_feature_weight_products"] = 65*64
    coefficients = np.matmul(scaled_phi, target)
    work["direction_assembly_logical_products"] = 65*64*4096
    require(bool(np.isfinite(sample_weights).all() and np.isfinite(coefficients).all()),
            "finite assembled single direction")
    save_npy(np, out, "SAMPLE_WEIGHTS.f64.npy", sample_weights, result)
    readback = save_npy(np, out, "DIRECTION.C64.npy", coefficients, result)
    require(readback.shape == (65, 4096) and readback.dtype.str == "<f8"
            and readback.tobytes() == coefficients.tobytes(), "direction byte readback")
    result["direction_assembled"] = True
    journal(out, "single_FW_direction_assembled",
            {"iterations": work["FW_iterations"], "updates": work["FW_updates"],
             "stop_reason": stop, "certified_gamma": None})
    return readback


def parameter_step(np, phi, target, coefficients, lengths, groups, y0, mu_box, theta_box,
                   out, result):
    logits = np.matmul(phi, coefficients)
    result["work"]["direction_logit_diagnostic_products"] = 64*65*4096
    require(bool(np.isfinite(logits).all()), "finite assembled-direction logits")
    a_diag, q_diag = [], []
    for i, n in enumerate(lengths):
        a = float(np.dot(target[i, :n], logits[i, :n]))
        q = float(np.dot(logits[i, :n], logits[i, :n]))/n
        require(math.isfinite(a) and math.isfinite(q) and q >= 0.0,
                "finite assembled-direction row diagnostics")
        a_diag.append(a)
        q_diag.append(q)
        result["work"]["direction_target_logical_products"] += n
        result["work"]["direction_square_logical_products"] += n
    corner_values, group_q = [], []
    for g, ii in groups.items():
        d = h = qq = 0.0
        for i in ii:
            d = d+a_diag[i]
            h = h+float(y0[i])*a_diag[i]
            qq = qq+q_diag[i]
        d, h, qq = d/32.0, h/32.0, qq/16.0
        group_q.append({"source": g, "q_unweighted": word(qq)})
        for theta in theta_box:
            for mu in mu_box:
                value = (1.0+float(theta)*float(mu))*d-float(theta)*h
                require(math.isfinite(value), "finite assembled-direction corner")
                corner_values.append({"source": g, "theta": theta, "mu": mu,
                                      "gamma_diagnostic": word(value)})
    gamma = min(read_word(c["gamma_diagnostic"]) for c in corner_values)
    qmax = max(read_word(g["q_unweighted"]) for g in group_q)
    factor_exact = 4*K/3+Q(1024, 729)*BETA
    curvature = (float(factor_exact)*0.5)*qmax
    diagnostics = {
        "assembled_direction_identity": result["artifacts"]["DIRECTION.C64.npy"],
        "row_A_diagnostic": [word(x) for x in a_diag],
        "row_Q_diagnostic": [word(x) for x in q_diag],
        "corners": corner_values, "group_unweighted_Q": group_q,
        "gamma_diagnostic": word(gamma), "qmax_unweighted_diagnostic": word(qmax),
        "curvature_factor_exact": factor_exact,
        "L_diagnostic": word(curvature),
        "gamma_lower_certificate": None, "L_upper_certificate": None,
        "epsilon": None, "tau": None, "xi_q": None, "xi_r": None,
        "mathematical_parameter_path_gain_certified": False,
        "used_only_for_one_deterministic_candidate_construction": True}
    result["parameter_step_diagnostics"] = diagnostics
    result["artifacts"]["PARAMETER_STEP_DIAGNOSTICS.json"] = write_json(
        out/"PARAMETER_STEP_DIAGNOSTICS.json", diagnostics)
    require(gamma > 0.0 and qmax > 0.0 and math.isfinite(curvature) and curvature > 0.0,
            "positive finite construction diagnostics required; no replacement direction")
    alpha = gamma/curvature
    require(math.isfinite(alpha) and alpha > 0.0, "one finite positive parameter amplitude")
    result["parameter_alpha"] = word(alpha)
    result["parameter_alpha_rule"] = "one binary64 gamma_diagnostic/L_diagnostic division"
    result["work"]["parameter_step_selections"] = 1
    journal(out, "one_parameter_amplitude_selected",
            {"alpha": word(alpha), "certified_parameter_step": False})
    return alpha



def quantize_head(np, coefficients, alpha, fr, meta, binding, out, result):
    result["work"]["head_candidate_attempts"] = 1
    with np.errstate(over="raise", invalid="raise"):
        scaled = coefficients*alpha
        weight = np.array(scaled[:64, :].T, dtype="<f4", order="C", copy=True)
        bias = np.array(scaled[64, :], dtype="<f4", order="C", copy=True)
    require(bool(np.isfinite(scaled).all() and np.isfinite(weight).all()
                 and np.isfinite(bias).all()), "finite single scaled F32 head")
    result["work"]["parameter_scalings"] = 266240
    result["work"]["parameter_quantizations"] = 266240
    saved_scaled = save_npy(np, out, "SCALED.C64.npy", scaled, result)
    require(saved_scaled.tobytes() == scaled.tobytes(), "scaled coefficient readback")
    saved_w = save_npy(np, out, "HEAD.weight.f32.npy", weight, result)
    saved_b = save_npy(np, out, "HEAD.bias.f32.npy", bias, result)
    require(saved_w.shape == (4096, 64) and saved_b.shape == (4096,)
            and saved_w.dtype.str == saved_b.dtype.str == "<f4"
            and saved_w.flags.c_contiguous and saved_b.flags.c_contiguous
            and saved_w.tobytes() == weight.tobytes() and saved_b.tobytes() == bias.tobytes(),
            "complete F32 head serialization readback")
    dw = saved_w.astype(np.float64)-scaled[:64, :].T
    db = saved_b.astype(np.float64)-scaled[64, :]
    result["quantization_diagnostics"] = {
        "max_weight_difference_from_scaled_C64": word(float(np.max(np.abs(dw)))),
        "max_bias_difference_from_scaled_C64": word(float(np.max(np.abs(db)))),
        "not_a_quality_or_parameter_path_certificate": True}
    manifest = {
        "schema": "hepta.m02.common-direction-fw-head-overlay.v1",
        "replacement_state_dict_keys": ["decoder.2.weight", "decoder.2.bias"],
        "runtime_identity_name_prefix_only": "speech.",
        "original_F32_loading_checkpoint_identity": fr["original_checkpoint_identity"],
        "original_checkpoint_raw_bytes_reverified_this_execution": False,
        "comparison_silence_checkpoint_identity": result["comparison_checkpoint_bytes_verified"],
        "zero_head_parameter_identities":
            binding["candidate_provenance"]["excluded_selected_parameter_identities"],
        "hidden_source": {"identity": meta["hidden_identity"],
                          "metadata_identity": fr["input_files"]["HIDDEN.train.META.private.json"],
                          "original_checkpoint_identity": meta["original_checkpoint_identity"],
                          "scientific_source_freeze_sha256": meta["scientific_source_freeze_sha256"]},
        "direction_axes": ["64 hidden coordinates followed by bias", "4096 output samples"],
        "weight_axes": ["4096 output samples", "64 hidden coordinates"],
        "direction_identity": result["artifacts"]["DIRECTION.C64.npy"],
        "parameter_alpha": word(alpha),
        "parameter_step_uses_uncertified_construction_diagnostics": True,
        "conversion": "alpha times assembled C64 -> F32 stored tensors -> exact F64 promotion",
        "artifacts": {n: result["artifacts"][n] for n in (
            "DIRECTION.C64.npy", "SCALED.C64.npy", "HEAD.weight.f32.npy", "HEAD.bias.f32.npy")},
        "full_checkpoint": False, "checkpoint_loaded_or_installed": False,
        "Torch_or_HIA_forward_executed": False, "fixed_development_only": True}
    result["artifacts"]["HEAD_MANIFEST.json"] = write_json(out/"HEAD_MANIFEST.json", manifest)
    result["head_constructed"] = True
    result["serialized_head_readback_passed"] = True
    result["work"]["head_candidate_count"] = 1
    journal(out, "one_quantized_head_serialized", result["quantization_diagnostics"])
    return saved_w.tolist(), saved_b.tolist()


def actual_outputs(np, hidden, weights, biases, integer_rows, c_values, previous,
                   lengths, out, result):
    hf = hidden.tolist()
    require(all(type(x) is float for row in hf for x in row)
            and all(type(x) is float for row in weights for x in row)
            and all(type(x) is float for x in biases), "preconverted Python floats")
    prediction = np.full((64, 4096), np.nan, dtype="<f8")
    rows, a_values, q_values, y0, base_errors, direct_errors = [], [], [], [], [], []
    result["actual_rows"] = rows
    digest = hashlib.sha256()
    baseline_mses, head_mses = [], []
    work = result["work"]
    for i, n in enumerate(lengths):
        zero_acc = head_acc = 0.0
        sum_a = sum_q = 0
        for j in range(n):
            acc = 0.0
            for hv, wv in zip(hf[i], weights[j]):
                product = hv*wv
                acc = acc+product
            work["head_scalar_products"] += 64
            work["head_scalar_inner_adds"] += 64
            acc = acc+biases[j]
            work["head_scalar_bias_adds"] += 1
            require(math.isfinite(acc), "finite actual preactivation")
            work["head_tanh_calls"] += 1
            p = math.tanh(acc)
            require(math.isfinite(p) and -1 <= p <= 1, "actual finite output in [-1,1]")
            prediction[i, j] = p
            digest.update(struct.pack("<Q", bits(p)))
            integer = integer_rows[i][j]
            t = float(integer)/32768.0
            work["target_float_normalizations_evaluation"] += 1
            u = units(p)
            sum_a += integer*u
            sum_q += u*u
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
        c, a, q = c_values[i], Q(sum_a, n*(1 << 1089)), Q(sum_q, n*(1 << 2148))
        require(0 <= c <= 1 and 0 <= q <= 1 and a*a <= c*q, "actual exact C/A/Q")
        bmse, hmse = zero_acc/n, head_acc/n
        bquality, hquality = -0.25-0.5*bmse, -0.25-0.5*hmse
        baseline_ideal = -Q(1, 4)-c/2
        head_ideal = -Q(1, 4)-(c-2*a+q)/2
        require(all(-4 <= x <= 0 for x in (
            baseline_ideal, head_ideal, exact(bquality), exact(hquality))),
            "both ideal and actual endpoints in [-4,0]")
        old = previous["actual_rows"][i]
        require(word(bquality) == old["baseline_quality"] and word(bmse) == old["baseline_mse"],
                "original actual zero-head baseline words")
        e0 = abs(exact(bquality)-baseline_ideal)
        e1 = abs(exact(hquality)-head_ideal)
        require(e0 == fraction(old["baseline_error"]), "original baseline exact error")
        rows.append({"row": i, "length": n, "C": c, "A": a, "Q": q,
                     "baseline_mse": word(bmse), "head_mse": word(hmse),
                     "baseline_quality": word(bquality), "head_quality": word(hquality),
                     "baseline_ideal_quality": baseline_ideal,
                     "head_ideal_quality": head_ideal,
                     "baseline_error": e0, "direct_B_new_endpoint_error": e1})
        a_values.append(a)
        q_values.append(q)
        y0.append(baseline_ideal)
        base_errors.append(e0)
        direct_errors.append(e1)
        baseline_mses.append(bmse)
        head_mses.append(hmse)
        work["actual_quality_rows_each_endpoint"] += 1
        journal(out, "actual_head_quality_row_completed", {"row": i, "length": n})
    result["valid_head_output_words_sha256"] = digest.hexdigest()
    kept = save_npy(np, out, "HEAD_OUTPUT.valid.npy", prediction, result)
    require(kept.shape == prediction.shape and kept.dtype.str == "<f8"
            and kept.tobytes() == prediction.tobytes(), "actual output byte readback")
    bm, hm = 0.0, 0.0
    for b, h in zip(baseline_mses, head_mses):
        bm, hm = bm+b, hm+h
    bm, hm = bm/64.0, hm/64.0
    require(word(bm) == previous["native_mean_mse"]["baseline"], "original baseline mean word")
    result["native_mean_mse"] = {"baseline": word(bm), "head": word(hm),
                                "word_decrease_exact": exact(bm)-exact(hm)}
    return a_values, q_values, y0, base_errors, direct_errors


def certify_actual_endpoints(previous, groups, moments, result):
    a_values, q_values, y0, base_errors, direct_errors = moments
    means = {g: sum((y0[i] for i in ii), Q(0))/16 for g, ii in groups.items()}
    mu_box = ((min(means.values())-4)/2, max(means.values())/2)
    theta_box = (4*BETA/9, BETA)
    require(mu_box == tuple(fraction(x) for x in previous["certificates"]["uniform_mu_box"]),
            "same exact uniform mu box")
    records, corners = [], []
    for g, ii in groups.items():
        d = sum((a_values[i] for i in ii), Q(0))/32
        h = sum((y0[i]*a_values[i] for i in ii), Q(0))/32
        q = sum((q_values[i] for i in ii), Q(0))/32
        local = []
        for theta in theta_box:
            for mu in mu_box:
                value = (1+theta*mu)*d-theta*h
                corners.append({"source": g, "theta": theta, "mu": mu, "gamma": value})
                local.append(value)
        gamma = min(local)
        rb = K*sum((base_errors[i]+direct_errors[i] for i in ii), Q(0))/32
        ideal = gamma-(1+8*BETA)*q/2
        records.append({"name": g, "indices": ii, "d": d, "h": h, "q": q,
                        "direct_gamma": gamma, "direct_ideal_F_lower": ideal,
                        "direct_B_both_endpoint_error": rb,
                        "direct_B_actual_F_lower": ideal-rb,
                        "direct_B_positive": ideal > rb,
                        "exact_MSE_decrease": 4*d-2*q})
    require(len(corners) == 16, "all exact output-space corners")
    gamma = min(c["gamma"] for c in corners)
    qmax = max(g["q"] for g in records)
    rb = max(g["direct_B_both_endpoint_error"] for g in records)
    ideal = gamma-(1+8*BETA)*qmax/2
    net = ideal-rb
    require(net <= 0 or all(g["direct_B_positive"] for g in records),
            "uniform/per-source direct bound reconciliation")
    result["certificates"] = {
        "beta": BETA, "K": K, "theta_endpoints": theta_box, "uniform_mu_box": mu_box,
        "speech_mass": Q(1, 2), "unchanged_image_mass": Q(1, 2),
        "unchanged_image_quality_law": "any originally admissible unchanged law in [-4,0]",
        "source_probabilities": "all pi in the simplex over all four fixed sources",
        "output_comparison_alpha": Q(1), "groups": records, "all_direct_corners": corners,
        "direct_B": {"gamma": gamma, "qmax": qmax, "ideal_B": ideal,
                     "both_endpoint_Rmax": rb, "actual_F_lower": net, "positive": net > 0}}
    result["direct_B_positive"] = net > 0
    result["fixed_development_certificate_positive"] = net > 0
    result["display"] = {"direct_B_F_lower": format(float(net), ".17g"),
                         "direct_gamma": format(float(gamma), ".17g"),
                         "direct_qmax": format(float(qmax), ".17g"),
                         "parameter_alpha": result["parameter_alpha"]["float_hex"]}
    result["claims"] = {
        "one_new_mechanism_driven_data_fit": True, "one_quantized_head": True,
        "all_four_fixed_development_sources_retained": True,
        "exact_convex_projection_or_FW_optimality_certified": False,
        "exact_parameter_direction_gamma_certified": False,
        "whole_tanh_parameter_path_step_certified": False,
        "actual_B_is_output_space_sP_endpoint_bound": True,
        "OOF_teacher_reproduction_claimed": False, "fresh_holdout": False,
        "original_full_model_forward_executed": False, "Torch_or_HIA_forward_executed": False,
        "complete_checkpoint_created_or_loaded": False, "production_adoption": False,
        "cost_to_quality_measured": False, "new_source_qualification": False,
        "old_gelsd_negative_and_fullfit_failure_retained": True}



def execute(fr, out, result):
    np, pools = numeric_runtime(fr, result)
    data, previous, meta, binding, lengths, groups, archive = prepare_data(fr, out, result)
    hidden, phi, target, corners, integers, c_values, y0, mu, theta = features_and_targets(
        np, fr, data, previous, lengths, groups, archive, out, result)
    coefficients = construct_fw(np, phi, target, corners, out, result)
    alpha = parameter_step(np, phi, target, coefficients, lengths, groups, y0, mu, theta,
                           out, result)
    weights, biases = quantize_head(np, coefficients, alpha, fr, meta, binding, out, result)
    moments = actual_outputs(np, hidden, weights, biases, integers, c_values, previous,
                             lengths, out, result)
    certify_actual_endpoints(previous, groups, moments, result)
    work = result["work"]
    expected = {
        "metadata_train_rows_bound": 64, "hidden_numeric_values_read": 4096,
        "train_pcm_coordinates_decoded": 219723,
        "target_float_normalizations_construction": 219723,
        "target_float_normalizations_evaluation": 219723,
        "target_length_normalizations": 219723, "new_target_exact_square_terms": 219723,
        "corner_nonzero_coefficient_conversions": 256, "new_data_fits": 1,
        "feature_Gram_logical_products": 266240,
        "target_Gram_logical_products": 16777216, "kernel_entry_products": 4096,
        "corner_Gram_logical_products": 81920, "Gram_symmetrization_entries": 256,
        "sample_weight_logical_products": 1024, "assembly_feature_weight_products": 4160,
        "direction_assembly_logical_products": 17039360,
        "direction_logit_diagnostic_products": 17039360,
        "direction_target_logical_products": 219723,
        "direction_square_logical_products": 219723,
        "parameter_step_selections": 1, "head_candidate_attempts": 1,
        "head_candidate_count": 1, "parameter_scalings": 266240,
        "parameter_quantizations": 266240, "head_scalar_products": 14062272,
        "head_scalar_inner_adds": 14062272, "head_scalar_bias_adds": 219723,
        "head_tanh_calls": 219723, "new_target_head_exact_products": 219723,
        "new_head_exact_square_terms": 219723, "candidate_mse_square_terms": 219723,
        "baseline_mse_square_terms": 219723, "actual_valid_head_outputs": 219723,
        "actual_quality_rows_each_endpoint": 64}
    require(all(work[k] == v for k, v in expected.items()), "completed logical work accounting")
    require(work["data_fit_started"] and 1 <= work["FW_iterations"] <= FW_LIMIT
            and 0 <= work["FW_updates"] <= work["FW_iterations"]
            and work["FW_gram_vector_products"] == 256*(work["FW_iterations"]+1)
            and work["FW_quadratic_scalar_products"] == 16*(work["FW_iterations"]+1),
            "single bounded construction")
    require(result["archive_members_opened"] == [
        "results/private/SELECTED_PROVISIONAL.speech.pt", "results/private/HIDDEN.train.npy"],
        "only allowlisted original model bytes and train hidden opened")
    final_pools = [x for x in pools.threadpool_info() if x.get("user_api") == "blas"]
    require({str(Path(x["filepath"]).resolve()) for x in final_pools}
            == {str(Path(x).resolve()) for x in fr["blas_library_paths"]}
            and all(x.get("num_threads") == 1 for x in final_pools),
            "final BLAS identity and threads")
    result["numeric_runtime"]["threadpools_after"] = final_pools
    for name, pin in fr["input_files"].items():
        require(read_file(pin) == data[name], "input changed during execution: " + name)
    require(read_file(fr["archive"]) == archive, "original archive changed")
    result["input_bytes_before_after_equal"] = True
    journal(out, "one_actual_candidate_and_exact_B_completed", result["display"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze-sha256", required=True)
    args = parser.parse_args()
    begin, begin_cpu = time.perf_counter(), time.process_time()
    raw = (ROOT/"FW_FREEZE.json").read_bytes()
    require(sha(raw) == args.freeze_sha256, "exact FW freeze")
    fr = json.loads(raw)
    require(fr["schema"] == "hepta.m02.common-direction-fw-execution-freeze.v1"
            and fr["candidate_family"] == "kernel64-gram16-fw4096-uniform-f32-v1"
            and fr["construction"]["max_FW_iterations"] == FW_LIMIT
            and fr["construction"]["initial_lambda"] == "uniform16"
            and fr["construction"]["parameter_step_rule"] ==
                "one_f64_ratio_on_assembled_direction",
            "one pre-registered mechanism and step")
    require(0 <= BETA <= Q(1, 4), "objective beta range")
    for pin in fr["source_files"]:
        hash_file(pin)
    out = ROOT/"execution01"
    out.mkdir(exist_ok=False)
    write_json(out/"STARTED.json", {
        "schema": "hepta.m02.common-direction-fw-started.v1",
        "freeze_sha256": args.freeze_sha256, "pid": os.getpid(),
        "wall_time_ns": time.time_ns(), "automatic_retry": False,
        "max_final_candidates": 1, "FW_iteration_limit": FW_LIMIT,
        "root_review_required_before_invocation": True})
    names = (
        "metadata_train_rows_bound", "hidden_numeric_values_read",
        "train_pcm_coordinates_decoded", "target_float_normalizations_construction",
        "target_float_normalizations_evaluation", "target_length_normalizations",
        "new_target_exact_square_terms", "corner_nonzero_coefficient_conversions",
        "new_data_fits", "feature_Gram_logical_products", "target_Gram_logical_products",
        "kernel_entry_products", "corner_Gram_logical_products", "Gram_symmetrization_entries",
        "FW_iterations", "FW_updates", "FW_gram_vector_products", "FW_quadratic_scalar_products",
        "sample_weight_logical_products", "assembly_feature_weight_products",
        "direction_assembly_logical_products", "direction_logit_diagnostic_products",
        "direction_target_logical_products", "direction_square_logical_products",
        "parameter_step_selections", "head_candidate_attempts", "head_candidate_count",
        "parameter_scalings", "parameter_quantizations", "head_scalar_products",
        "head_scalar_inner_adds", "head_scalar_bias_adds", "head_tanh_calls",
        "new_target_head_exact_products", "new_head_exact_square_terms",
        "candidate_mse_square_terms", "baseline_mse_square_terms",
        "actual_valid_head_outputs", "actual_quality_rows_each_endpoint")
    result = {
        "schema": "hepta.m02.common-direction-fw-quantized-actual.v1",
        "freeze_sha256": args.freeze_sha256, "passed": False, "protocol_completed": False,
        "direction_assembled": False, "head_constructed": False,
        "serialized_head_readback_passed": False, "direct_B_positive": False,
        "fixed_development_certificate_positive": False, "automatic_retry": False,
        "work": {k: 0 for k in names}, "artifacts": {}, "archive_members_opened": [],
        "new_original_full_model_forward_calls": 0, "validation_test_numeric_reads": 0,
        "OOF_numeric_payload_reads": 0, "image_numeric_reads": 0,
        "H_or_Cloud_calls": 0, "new_dependency_installs": 0,
        "complete_checkpoint_created": False,
        "new_candidate_is_separate_from_prior_gelsd_failure": True,
        "construction_error_certificates": {"epsilon": None, "tau": None, "xi_q": None,
                                           "xi_r": None, "gamma_lower": None, "L_upper": None}}
    result["work"]["data_fit_started"] = False
    result["work_count_scope"] = (
        "completed declared logical dot/product terms and coordinate operations; "
        "not a count of BLAS microinstructions or every array allocation/range scan")
    exit_code, reserve = 1, None
    try:
        resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
        resource.setrlimit(resource.RLIMIT_CPU, (40, 40))
        resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_LIMIT, FILE_LIMIT))
        allowed = os.sched_getaffinity(0)
        require(bool(allowed), "available CPU")
        os.sched_setaffinity(0, {min(allowed)})
        priority = os.getpriority(os.PRIO_PROCESS, 0)
        if priority < 10:
            os.nice(10-priority)
        def alarm(_signum, _frame):
            raise TimeoutError("FW worker body wall limit: 60 seconds")
        signal.signal(signal.SIGALRM, alarm)
        signal.alarm(60)
        reserve = bytearray(1 << 20)
        execute(fr, out, result)
        for pin in fr["source_files"] + fr["runtime_files"]:
            hash_file(pin)
        require((ROOT/"FW_FREEZE.json").read_bytes() == raw, "freeze changed")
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
                data = path.read_bytes()
                require(len(data) <= FILE_LIMIT, "individual artifact cap")
                inventory[path.name] = identity(data)
                total += len(data)
        result["artifact_manifest_before_RESULT"] = inventory
        result["artifact_bytes_before_RESULT"] = total
        preview = (json.dumps(encode(result), ensure_ascii=False, indent=2,
                              allow_nan=False)+"\n").encode()
        require(len(preview) <= FILE_LIMIT and total+len(preview) <= TOTAL_LIMIT,
                "final output byte cap")
        write_json(out/"RESULT.json", result)
    print(json.dumps({"protocol_completed": result["protocol_completed"],
                      "head_constructed": result["head_constructed"],
                      "direct_B_positive": result["direct_B_positive"],
                      "parameter_alpha": result.get("parameter_alpha"),
                      "work": result["work"], "runtime": result["runtime"],
                      "display": result.get("display")}, allow_nan=False))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
