"""One frozen fast-codec execution; all selection precedes original-logit access."""
import argparse
import csv
import ctypes
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import resource
import struct
import sys
import time
import traceback

F = Fraction
SPLITS = (("fit", 0, 256), ("development", 1, 1495), ("official_test", 2, 3498))
HEADER = (["sample", "label", "absorbing_prediction", "reflected_prediction",
           "absorbing_ce", "reflected_ce"]
          + [p + str(i) for p in ("af", "rf") for i in range(8)]
          + [p + str(i) for p in ("al", "rl") for i in range(10)])
WORK = {"batch_exact_head_evaluations": 0, "batch_binary64_head_evaluations": 0,
        "batch_integer_quantizations": 0, "batch_integer_reconstructions": 0,
        "body_forwards": 0, "training_steps": 0, "parameter_writes": 0,
        "network_messages": 0, "native_compilations": 0}


@dataclass(frozen=True)
class FeatureRow:
    split: int
    sample: int
    features: tuple


def sha(data):
    return hashlib.sha256(data).hexdigest()


def json_bytes(value):
    return (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=True,
                       allow_nan=False) + "\n").encode("ascii")


def write_new(path, data):
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def inspect_pinned(root, item):
    relative = Path(item["path"])
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("input path is not a fixed relative path")
    path = root / relative
    if path.is_symlink() or not path.is_file():
        raise ValueError("regular pinned file required: " + item["path"])
    before = path.stat()
    data = path.read_bytes()
    after = path.stat()
    if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (
            after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns):
        raise ValueError("file changed during read: " + item["path"])
    if len(data) != item["bytes"] or sha(data) != item["sha256"]:
        raise ValueError("source identity differs: " + item["path"])
    return data, {"path": item["path"], "bytes": len(data), "sha256": sha(data)}


def load_source_manifest(source, expected_sha):
    raw = (source / "MANIFEST.json").read_bytes()
    if sha(raw) != expected_sha:
        raise ValueError("execution manifest identity mismatch")
    manifest = json.loads(raw)
    if manifest["schema"] != "hepta.feature-message-fast.source-manifest.v1":
        raise ValueError("manifest schema")
    for item in manifest["files"]:
        inspect_pinned(source, item)
    return manifest


def load_core(source):
    spec = importlib.util.spec_from_file_location("hepta_frozen_fast_feature_codec",
                                                 source / "fast_codec_core.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def csv_rows(raw):
    reader = csv.reader(io.StringIO(raw.decode("ascii"), newline=""))
    if next(reader) != HEADER:
        raise ValueError("original CSV schema changed")
    for fields in reader:
        if len(fields) != len(HEADER):
            raise ValueError("incomplete CSV row")
        yield fields


def project_features(raw, split, expected_ids):
    projected = []
    for fields in csv_rows(raw):
        sample = int(fields[0])
        features = tuple(float(fields[14 + i]) for i in range(8))
        if not all(math.isfinite(x) for x in features):
            raise ValueError("nonfinite reflected feature")
        projected.append(FeatureRow(split, sample, features))
    if [row.sample for row in projected] != expected_ids:
        raise ValueError("original sample identity/order mismatch")
    return projected


def timed(function):
    wall, cpu = time.monotonic_ns(), time.process_time_ns()
    value = function()
    return value, {"wall_ns": time.monotonic_ns() - wall,
                   "cpu_ns": time.process_time_ns() - cpu}


def exact_head(core, x, weights, bias):
    WORK["batch_exact_head_evaluations"] += 1
    return core.exact_head(x, weights, bias)


def float_head(core, x, weights, bias):
    WORK["batch_binary64_head_evaluations"] += 1
    return core.f64_head(x, weights, bias)


def rounding_environment():
    info = sys.float_info
    if (info.radix, info.mant_dig, info.max_exp, info.min_exp) != (2, 53, 1024, -1021):
        raise ValueError("unsupported floating-point representation")
    libc = ctypes.CDLL(None)
    fegetround = libc.fegetround
    fegetround.argtypes = []
    fegetround.restype = ctypes.c_int
    mode = fegetround()
    if mode != 0 or info.rounds != 1:
        raise ValueError("nearest rounding mode is required")
    smallest = math.ulp(0.0)
    if smallest.hex() != "0x0.0000000000001p-1022" or smallest * 1.0 != smallest:
        raise ValueError("gradual-underflow binary64 arithmetic required")
    return {"radix": info.radix, "mant_dig": info.mant_dig, "rounds": info.rounds,
            "fegetround": mode, "smallest_subnormal_hex": smallest.hex(),
            "platform": sys.platform, "python": sys.version}


def write_stream(core, path, context, rows, encode):
    context_sha = core.digest(core.canonical(context))
    prefix = core.stream_prefix(context)
    records = []
    counts = {"compressed": 0, "raw": 0, "context_bytes": len(prefix),
              "row_header_bytes": 0, "compressed_payload_bytes": 0,
              "raw_payload_bytes": 0, "fallback_reasons": {}}
    with path.open("xb") as stream:
        stream.write(prefix)
        for row in rows:
            mode, payload, reason = encode(row)
            packet = core.frame(row.split, row.sample, context_sha, mode, payload)
            stream.write(packet)
            records.append((mode, reason, len(packet)))
            counts["row_header_bytes"] += core.PACKET.size
            if mode == 0:
                counts["compressed"] += 1
                counts["compressed_payload_bytes"] += len(payload)
            else:
                counts["raw"] += 1
                counts["raw_payload_bytes"] += len(payload)
                counts["fallback_reasons"][reason] = counts["fallback_reasons"].get(reason, 0) + 1
        stream.flush()
        os.fsync(stream.fileno())
    raw = path.read_bytes()
    counts["wire_bytes"] = len(raw)
    counts["wire_sha256"] = sha(raw)
    if len(raw) != sum(counts[key] for key in (
            "context_bytes", "row_header_bytes", "compressed_payload_bytes", "raw_payload_bytes")):
        raise AssertionError("complete byte accounting failed")
    return {"path": path.name, "context_sha256": context_sha,
            "counts": counts, "records": records, "context": context}




def make_encoder(core, axes, bits, denominator, weights, bias):
    def encode(row):
        if bits is None:
            return 1, core.raw_payload(row.features), "infeasible_bit_budget"
        WORK["batch_integer_quantizations"] += 1
        try:
            indices = core.quantize_fast(row.features, axes)
        except core.OutOfRange:
            return 1, core.raw_payload(row.features), "out_of_range"
        reconstructed = core.reconstruct_fast(indices, axes)
        WORK["batch_integer_reconstructions"] += 1
        scores = float_head(core, reconstructed, weights, bias)
        _, _, passed = core.certified_f64_choice(scores, denominator)
        if passed:
            return 0, core.pack_indices(indices, bits), "strict_binary64_interval_gate"
        return 1, core.raw_payload(row.features), "margin_not_certified"
    return encode


def receive_stream(core, directory, artifact, rows, axes, bits, denominator, weights, bias):
    """Actual receiver path: integers, binary64 and wire checks; no Fraction/oracle."""
    received = []
    context_sha = artifact["context_sha256"]
    path = directory / artifact["path"]
    with path.open("rb") as stream:
        core.read_prefix(stream, artifact["context"])
        for row, expected in zip(rows, artifact["records"]):
            encoded = core.read_frame(stream)
            mode, payload = core.unframe(encoded, row.split, row.sample, context_sha)
            core.require(mode == expected[0] and len(encoded) == expected[2], "sender/receiver mode identity")
            indices, gate = None, None
            if mode == 0:
                core.require(bits is not None and axes is not None and denominator is not None,
                             "compressed frame lacks fixed context")
                indices = core.unpack_indices(payload, bits)
                features = core.reconstruct_fast(indices, axes)
                WORK["batch_integer_reconstructions"] += 1
                scores = float_head(core, features, weights, bias)
                prediction, _, gate = core.certified_f64_choice(scores, denominator)
                core.require(gate, "received compressed frame fails its strict certificate")
            else:
                features = core.unpack_raw(payload)
                scores = float_head(core, features, weights, bias)
                prediction = core.first_argmax(scores)
            received.append({"split": row.split, "sample": row.sample, "mode": mode,
                             "payload": payload, "indices": indices, "features": features,
                             "scores": scores, "prediction": prediction, "gate": gate,
                             "packet_bytes": len(encoded)})
        core.require(stream.read(1) == b"", "trailing frame or data")
    core.require(len(received) == 5249, "receiver row count")
    core.require(sha(path.read_bytes()) == artifact["counts"]["wire_sha256"], "wire changed at receiver")
    return received


def save_received(path, received):
    with path.open("x", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["split", "sample", "mode", "prediction", "gate"]
                        + ["feature_" + str(i) + "_hex" for i in range(8)]
                        + ["logit_" + str(c) + "_hex" for c in range(10)])
        for row in received:
            writer.writerow([row["split"], row["sample"], row["mode"], row["prediction"],
                             "" if row["gate"] is None else int(row["gate"])]
                            + [x.hex() for x in row["features"]]
                            + [x.hex() for x in row["scores"]])
        stream.flush()
        os.fsync(stream.fileno())
    return {"path": path.name, "bytes": path.stat().st_size, "sha256": sha(path.read_bytes())}


def reference_oracle(core, blobs, rows, exact_weights, exact_bias, weights, bias, eta):
    """Only after all wire files and actual receiver outputs have been sealed."""
    oracle, failures = [], []
    maximum_error = F(0)
    offset = 0
    for name, split, count in SPLITS:
        fields_list = list(csv_rows(blobs["execution_linux_001/" + name + ".csv"]))
        if len(fields_list) != count:
            raise ValueError("oracle row count")
        for fields in fields_list:
            row = rows[offset]
            offset += 1
            if (row.split, row.sample) != (split, int(fields[0])):
                raise ValueError("oracle identity mismatch")
            prediction = int(fields[3])
            logits = tuple(float(fields[32 + c]) for c in range(10))
            if not 0 <= prediction < 10 or not all(math.isfinite(x) for x in logits):
                raise ValueError("invalid original reflected oracle")
            exact = exact_head(core, tuple(map(core.exact_f64, row.features)),
                               exact_weights, exact_bias)
            replay = float_head(core, row.features, weights, bias)
            original_exact = tuple(map(core.exact_f64, logits))
            error = max(abs(x - y) for x, y in zip(original_exact, exact))
            maximum_error = max(maximum_error, error)
            issues = []
            if any(struct.pack("<d", x) != struct.pack("<d", y) for x, y in zip(replay, logits)):
                issues.append("binary64_replay_not_bit_identical")
            if core.first_argmax(logits) != prediction or core.first_argmax(replay) != prediction:
                issues.append("original_prediction_or_replay_inconsistent")
            if error > eta:
                issues.append("original_head_outside_uniform_roundoff_bound")
            if issues:
                failures.append({"split": split, "sample": row.sample, "issues": issues})
            oracle.append((original_exact, prediction, logits))
    return oracle, {"rows": len(oracle), "failure_count": len(failures),
                    "failures": failures, "maximum_original_roundoff": core.frac_json(maximum_error),
                    "labels_parsed_or_used": False}


def audit_received(core, directory, artifact, rows, received, oracle, ranges, bits, delta,
                   exact_weights, exact_bias, bounds):
    """Post-seal independent rational audit; excluded from the receiver timing."""
    counts = {"rows": 0, "compressed": 0, "raw": 0, "decision_changes": 0,
              "bound_violations": 0, "identity_or_mode_changes": 0, "raw_payload_changes": 0,
              "compressed_gate_failures": 0, "bin_mismatches": 0, "decoder_byte_mismatches": 0,
              "decoder_bound_violations": 0, "head_roundoff_violations": 0}
    maximum_error, maximum_decoder_error, maximum_head_error = F(0), F(0), F(0)
    audit_path = directory / (artifact["path"] + ".audit.csv")
    with audit_path.open("x", newline="") as audit:
        writer = csv.writer(audit)
        writer.writerow(["split", "sample", "mode", "reason", "packet_bytes", "decision_matches",
                         "uniform_error_bound", "raw_payload_exact", "bin_exact", "decoder_exact_rn",
                         "decoder_error_bounded", "head_roundoff_bounded", "strict_gate"])
        for row, got, original, expected in zip(rows, received, oracle, artifact["records"]):
            counts["rows"] += 1
            mode = got["mode"]
            if ((got["split"], got["sample"]) != (row.split, row.sample)
                    or mode != expected[0] or got["packet_bytes"] != expected[2]):
                counts["identity_or_mode_changes"] += 1
            raw_exact = bin_exact = decoder_exact = decoder_bounded = head_bounded = bounded = True
            gate = None
            scores_exact = tuple(map(core.exact_f64, got["scores"]))
            if mode == 0:
                core.require(bits is not None and delta is not None, "audit compressed plan")
                indices = got["indices"]
                exact_source = tuple(map(core.exact_f64, row.features))
                bin_exact = indices == core.ref.quantize(exact_source, ranges, bits)
                if not bin_exact:
                    counts["bin_mismatches"] += 1
                midpoint = core.ref.reconstruct(indices, ranges, bits)
                decoded_exact = tuple(map(core.exact_f64, got["features"]))
                decoder_exact = all(struct.pack("<d", x) == struct.pack("<d", float(y))
                                    for x, y in zip(got["features"], midpoint))
                if not decoder_exact:
                    counts["decoder_byte_mismatches"] += 1
                errors = tuple(abs(x - y) for x, y in zip(decoded_exact, midpoint))
                maximum_decoder_error = max(maximum_decoder_error, max(errors))
                decoder_bounded = all(e <= bound for e, bound in zip(errors, bounds["decoder_per_feature"]))
                if not decoder_bounded:
                    counts["decoder_bound_violations"] += 1
                exact_decoded_head = exact_head(core, decoded_exact, exact_weights, exact_bias)
                head_errors = tuple(abs(x - y) for x, y in zip(scores_exact, exact_decoded_head))
                maximum_head_error = max(maximum_head_error, max(head_errors))
                head_bounded = all(e <= bound for e, bound in zip(head_errors, bounds["head_eta_per_class"]))
                if not head_bounded:
                    counts["head_roundoff_violations"] += 1
                best, _, gate = core.ref.certified_choice(scores_exact, delta)
                if not gate or got["gate"] is not True or got["prediction"] != best:
                    counts["compressed_gate_failures"] += 1
                error = max(abs(x - y) for x, y in zip(scores_exact, original[0]))
                maximum_error = max(maximum_error, error)
                bounded = error <= delta
                if not bounded:
                    counts["bound_violations"] += 1
                counts["compressed"] += 1
            else:
                raw_exact = got["payload"] == core.raw_payload(row.features)
                if not raw_exact:
                    counts["raw_payload_changes"] += 1
                if any(struct.pack("<d", a) != struct.pack("<d", b)
                       for a, b in zip(got["scores"], original[2])):
                    counts["head_roundoff_violations"] += 1
                    head_bounded = False
                counts["raw"] += 1
            matches = got["prediction"] == original[1]
            if not matches:
                counts["decision_changes"] += 1
            writer.writerow([row.split, row.sample, mode, expected[1], got["packet_bytes"],
                              int(matches), int(bounded), int(raw_exact), int(bin_exact),
                              int(decoder_exact), int(decoder_bounded), int(head_bounded),
                              "" if gate is None else int(gate)])
        audit.flush()
        os.fsync(audit.fileno())
    core.require(counts["rows"] == 5249 and counts["compressed"] + counts["raw"] == 5249,
                 "complete independent audit")
    core.require(sha((directory / artifact["path"]).read_bytes()) == artifact["counts"]["wire_sha256"],
                 "wire changed after audit")
    counts["maximum_compressed_logit_error"] = core.frac_json(maximum_error)
    counts["maximum_decoder_rounding_error"] = core.frac_json(maximum_decoder_error)
    counts["maximum_decoded_head_roundoff"] = core.frac_json(maximum_head_error)
    counts["accepted"] = all(counts[key] == 0 for key in (
        "decision_changes", "bound_violations", "identity_or_mode_changes", "raw_payload_changes",
        "compressed_gate_failures", "bin_mismatches", "decoder_byte_mismatches",
        "decoder_bound_violations", "head_roundoff_violations"))
    return counts


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs-root", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--manifest-sha256", required=True)
    args = parser.parse_args()
    source = Path(__file__).resolve().parent
    manifest = load_source_manifest(source, args.manifest_sha256)
    protocol = json.loads((source / "PROTOCOL.json").read_bytes())
    pins = json.loads((source / "INPUT_PINS.json").read_bytes())
    output = Path(args.output)
    output.mkdir(parents=False, exist_ok=False)
    wall, cpu = time.monotonic_ns(), time.process_time_ns()
    record = {"schema": "hepta.exposed-feature-message-fast.result.v1", "status": "running",
              "accepted": False, "source_manifest_sha256": args.manifest_sha256,
              "phases": {}, "work": WORK, "scientific_attempt": 1,
              "model_training": False, "native_codec_qualification": False,
              "network_advantage_measured": False, "runtime_adopted": False}
    events = (output / "EVENTS.jsonl").open("x", encoding="ascii")
    def event(value):
        events.write(json.dumps(value, sort_keys=True, ensure_ascii=True) + "\n")
        events.flush()
        os.fsync(events.fileno())
    try:
        core = load_core(source)
        environment = rounding_environment()
        record["environment"] = environment
        actual_limits = {"cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
                         "file": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
                         "core": list(resource.getrlimit(resource.RLIMIT_CORE))}
        record["actual_child_limits"] = actual_limits
        if actual_limits != {"cpu": [120, 130], "file": [4194304, 4194304], "core": [0, 0]}:
            raise ValueError("owned child resource limits are not active")
        controls, timing = timed(lambda: core.controls(event))
        record["controls"] = controls
        record["phases"]["synthetic_controls"] = timing
        input_root = Path(args.inputs_root)
        def prepare():
            blobs, identities = {}, []
            for item in pins["files"]:
                data, identity = inspect_pinned(input_root, item)
                blobs[item["path"]] = data
                identities.append(identity)
            previous = pins["previous_reference_run"]
            previous_bytes, previous_identity = inspect_pinned(Path(previous["root"]), previous["file"])
            previous_identity["path"] = "@previous_reference/" + previous_identity["path"]
            identities.append(previous_identity)
            weights, bias = core.model_head(blobs["inputs/initializer.f64le"])
            exact_weights, exact_bias = core.exact_parameters(weights, bias)
            rows = []
            for name, split, count in SPLITS:
                expected_ids = [int(x) for x in blobs["inputs/" + name + ".ids"].decode("ascii").splitlines()]
                if len(expected_ids) != count or len(set(expected_ids)) != count:
                    raise ValueError("invalid original fixed ID set")
                rows.extend(project_features(blobs["execution_linux_001/" + name + ".csv"], split, expected_ids))
            if len(rows) != protocol["rows"]:
                raise ValueError("fixed batch row count")
            ranges_float = tuple((min(row.features[i] for row in rows),
                                  max(row.features[i] for row in rows)) for i in range(8))
            ranges = tuple(tuple(map(core.exact_f64, pair)) for pair in ranges_float)
            bounds = core.static_error_envelope(exact_weights, exact_bias, ranges)
            amplitudes = core.coefficients(exact_weights, ranges)
            return (blobs, identities, previous_bytes, rows, weights, bias, exact_weights, exact_bias,
                    ranges_float, ranges, bounds, amplitudes)
        prepared, timing = timed(prepare)
        record["phases"]["input_scan_ranges_and_static_certificate"] = timing
        (blobs, identities, previous_bytes, rows, weights, bias, exact_weights, exact_bias,
         ranges_float, ranges, bounds, amplitudes) = prepared
        write_new(output / "INPUTS_BEFORE.json", json_bytes(identities))
        proof = {key: ([core.frac_json(x) for x in value] if isinstance(value, tuple)
                       else core.frac_json(value)) for key, value in bounds.items()}
        proof["schema"] = "hepta.binary64-midpoint.static-error-certificate.v1"
        proof["decomposition"] = "Q(bits) + max_c(2*head_eta_c + sum_i abs(W_ic)*decoder_error_i)"
        proof["global_scope"] = "entire frozen finite feature interval; not a per-row original-logit oracle"
        write_new(output / "STATIC_ERROR_CERTIFICATE.json", json_bytes(proof))
        shared = {
            "schema": "hepta.exposed-feature-message.context.v2",
            "feature_profile": "hepta.hcsn.reflected-network.fixed-physics.8cell-166parameter.research.v1",
            "numeric_type": "eight finite binary64 source values",
            "features": [("upper_normalized_boundary_mean_" if i < 4 else
                          "upper_normalized_boundary_final_") + str(i % 4) for i in range(8)],
            "head_layout": "weights[76+i*10+c],bias[156+c],separate mul/add,first-argmax",
            "initializer_sha256": pins["initializer_sha256"],
            "network_sha256": pins["network_sha256"],
            "source_manifest_sha256": args.manifest_sha256,
            "source_csv": [{"split": name, "split_id": split, "rows": count,
                           "sha256": sha(blobs["execution_linux_001/" + name + ".csv"]),
                           "sample_ids_sha256": sha(blobs["inputs/" + name + ".ids"])}
                          for name, split, count in SPLITS],
            "complete_feature_mask": 255, "unknown_or_missing_mask": "reject",
            "identity_binding": "lossless split/sample/context; hash is not authentication",
            "row_count": 5249, "source_epoch": 1}
        raw_context = dict(shared, codec="raw_binary64_little_endian_v2")
        baseline, timing = timed(lambda: write_stream(
            core, output / "baseline_raw.bin", raw_context, rows,
            lambda row: (1, core.raw_payload(row.features), "raw_baseline")))
        record["phases"]["baseline_pack"] = timing
        artifacts, plans = [], []
        for denominator in protocol["delta_denominators"]:
            delta = F(1, denominator)
            def plan():
                bits = core.allocate_bits(amplitudes, delta, bounds["combined_roundoff"])
                quantization = (None if bits is None else
                                sum((a / (1 << b) for a, b in zip(amplitudes, bits)), F(0)))
                axes = None if bits is None else core.axes_for(ranges_float, bits)
                context = dict(shared, codec="midpoint_integer_bins_correctly_rounded_binary64_v2",
                               target_delta=core.frac_json(delta),
                               bits=None if bits is None else list(bits),
                               ranges=[{"low_hex": lo.hex(), "high_hex": hi.hex()}
                                       for lo, hi in ranges_float],
                               decoder_rounding="integer nearest-even IEEE binary64 bit construction",
                               combined_roundoff_bound=core.frac_json(bounds["combined_roundoff"]),
                               quantization_bound=None if quantization is None else core.frac_json(quantization),
                               certified_total_bound=None if quantization is None else
                               core.frac_json(quantization + bounds["combined_roundoff"]),
                               amplitudes=[core.frac_json(a) for a in amplitudes],
                               gate="exact dyadic value of binary64 top margin strictly greater than 2*delta",
                               out_of_range="raw 64-byte feature fallback")
                return bits, context, quantization, axes
            planned, planning_time = timed(plan)
            bits, context, quantization, axes = planned
            artifact, encoding_time = timed(lambda: write_stream(
                core, output / ("delta_" + str(denominator) + ".bin"), context, rows,
                make_encoder(core, axes, bits, denominator, weights, bias)))
            artifacts.append(artifact)
            plans.append({"denominator": denominator, "bits": bits, "delta": delta,
                          "quantization": quantization, "axes": axes})
            record["phases"]["delta_" + str(denominator) + "_planning"] = planning_time
            record["phases"]["delta_" + str(denominator) + "_encoding_no_oracle"] = encoding_time
            event({"stage": "encoded", "denominator": denominator,
                   "wire_sha256": artifact["counts"]["wire_sha256"],
                   "counts": artifact["counts"], "original_logit_columns_consulted": False,
                   "fraction_calls_in_per_row_codec": 0})
        seal = {"schema": "hepta.feature-message-fast.encoding-seal.v1",
                "all_streams_written_before_oracle": True, "labels_used": False,
                "artifacts": [{"path": a["path"], "context_sha256": a["context_sha256"],
                               "wire_sha256": a["counts"]["wire_sha256"],
                               "wire_bytes": a["counts"]["wire_bytes"]}
                              for a in [baseline] + artifacts]}
        write_new(output / "ENCODING_SEAL.json", json_bytes(seal))
        baseline_received, timing = timed(lambda: receive_stream(
            core, output, baseline, rows, None, None, None, weights, bias))
        record["phases"]["baseline_receiver_no_oracle"] = timing
        decoded_files = []
        saved, timing = timed(lambda: save_received(output / "baseline_received.csv", baseline_received))
        decoded_files.append(saved)
        record["phases"]["baseline_save_receiver_outputs"] = timing
        all_received = []
        for artifact, plan in zip(artifacts, plans):
            received, timing = timed(lambda: receive_stream(
                core, output, artifact, rows, plan["axes"], plan["bits"], plan["denominator"], weights, bias))
            record["phases"]["delta_" + str(plan["denominator"]) + "_receiver_no_oracle"] = timing
            all_received.append(received)
            saved, timing = timed(lambda: save_received(
                output / ("delta_" + str(plan["denominator"]) + "_received.csv"), received))
            decoded_files.append(saved)
            record["phases"]["delta_" + str(plan["denominator"]) + "_save_receiver_outputs"] = timing
        write_new(output / "RECEIVER_SEAL.json", json_bytes({
            "schema": "hepta.feature-message-fast.receiver-seal.v1",
            "all_actual_receiver_outputs_written_before_oracle": True,
            "source_manifest_sha256": args.manifest_sha256, "files": decoded_files}))
        oracle_result, timing = timed(lambda: reference_oracle(
            core, blobs, rows, exact_weights, exact_bias, weights, bias, bounds["original_head_eta"]))
        oracle, oracle_report = oracle_result
        record["phases"]["independent_original_logit_validation"] = timing
        record["original_head_validation"] = oracle_report
        baseline_validation, timing = timed(lambda: audit_received(
            core, output, baseline, rows, baseline_received, oracle, ranges, None, None,
            exact_weights, exact_bias, bounds))
        record["phases"]["baseline_independent_audit"] = timing
        record["baseline"] = {"bytes": baseline["counts"], "validation": baseline_validation}
        outcomes = []
        for artifact, plan, received in zip(artifacts, plans, all_received):
            validation, timing = timed(lambda: audit_received(
                core, output, artifact, rows, received, oracle, ranges, plan["bits"], plan["delta"],
                exact_weights, exact_bias, bounds))
            key = "delta_" + str(plan["denominator"])
            record["phases"][key + "_independent_rational_audit"] = timing
            codec_cpu = (record["phases"][key + "_encoding_no_oracle"]["cpu_ns"]
                         + record["phases"][key + "_receiver_no_oracle"]["cpu_ns"])
            outcomes.append({"target_delta": core.frac_json(plan["delta"]), "bits": plan["bits"],
                             "feasible_compressed_plan": plan["bits"] is not None,
                             "bytes": artifact["counts"], "validation": validation,
                             "encode_plus_receiver_cpu_ns": codec_cpu,
                             "net_bytes_minus_raw_baseline": artifact["counts"]["wire_bytes"] - baseline["counts"]["wire_bytes"],
                             "context": artifact["context"]})
        record["arms"] = outcomes
        previous_result = json.loads(previous_bytes)
        core.require(previous_result["schema"] == "hepta.exposed-feature-message.result.v1"
                     and previous_result["accepted"] is True, "fixed historical reference identity")
        comparison = []
        for denominator, arm in zip(protocol["delta_denominators"], outcomes):
            key = "delta_" + str(denominator)
            old_encode = previous_result["phases"][key + "_encoding"]["cpu_ns"]
            old_decode_audit = previous_result["phases"][key + "_unpack_and_head_validation"]["cpu_ns"]
            new_encode = record["phases"][key + "_encoding_no_oracle"]["cpu_ns"]
            new_receive = record["phases"][key + "_receiver_no_oracle"]["cpu_ns"]
            new_audit = record["phases"][key + "_independent_rational_audit"]["cpu_ns"]
            comparison.append({"denominator": denominator,
                               "historical_reference_encode_cpu_ns": old_encode,
                               "historical_reference_decode_and_audit_cpu_ns": old_decode_audit,
                               "new_encode_cpu_ns": new_encode,
                               "new_receiver_cpu_ns": new_receive,
                               "new_independent_rational_audit_cpu_ns": new_audit,
                               "new_codec_plus_audit_cpu_ns": new_encode + new_receive + new_audit,
                               "new_encoding_observed_faster": new_encode < old_encode,
                               "new_codec_plus_audit_observed_faster": new_encode + new_receive + new_audit < old_encode + old_decode_audit})
        record["historical_timing_comparison"] = {
            "reference_result_sha256": sha(previous_bytes), "entries": comparison,
            "not_a_paired_repeated_benchmark": True,
            "historical_decoder_timing_includes_its_audit": True,
            "new_receiver_timing_excludes_separately_recorded_audit": True,
            "performance_is_an_observation_not_correctness_gate": True}
        record["static_error_certificate"] = proof
        post = [inspect_pinned(input_root, item)[1] for item in pins["files"]]
        previous = pins["previous_reference_run"]
        previous_post = inspect_pinned(Path(previous["root"]), previous["file"])[1]
        previous_post["path"] = "@previous_reference/" + previous_post["path"]
        post.append(previous_post)
        write_new(output / "INPUTS_AFTER.json", json_bytes(post))
        load_source_manifest(source, args.manifest_sha256)
        record["source_and_inputs_unchanged"] = post == identities
        record["rounding_environment_after"] = rounding_environment()
        core.require(record["rounding_environment_after"] == environment, "floating environment changed")
        core.require(WORK["batch_exact_head_evaluations"] <= protocol["max_batch_exact_head_evaluations"]
                     and WORK["batch_binary64_head_evaluations"] <= protocol["max_batch_binary64_head_evaluations"]
                     and WORK["batch_exact_head_evaluations"] + WORK["batch_binary64_head_evaluations"]
                     <= protocol["max_batch_total_head_evaluations"], "frozen head evaluation budget")
        core.require(WORK["batch_integer_quantizations"] <= 3 * 5249
                     and WORK["batch_integer_reconstructions"] <= 6 * 5249, "frozen integer codec budget")
        record["status"] = "completed"
        record["accepted"] = (len(controls) == 21 and oracle_report["failure_count"] == 0
                              and baseline_validation["accepted"]
                              and all(x["validation"]["accepted"] for x in outcomes)
                              and record["source_and_inputs_unchanged"])
        record["full_166_weights_unchanged"] = True
        record["range_population"] = "entire previously exposed 5249-row batch; not holdout"
        record["oracle_scope"] = "post-encoding-and-receiver-seal independent verification only"
    except Exception as error:
        record["status"] = "failed"
        record["accepted"] = False
        record["error"] = repr(error)
        record["traceback"] = traceback.format_exc()
        event({"stage": "failed", "error": repr(error)})
    finally:
        record["wall_ns"] = time.monotonic_ns() - wall
        record["cpu_ns"] = time.process_time_ns() - cpu
        record["maxrss_native"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        record["maxrss_unit"] = "bytes" if sys.platform == "darwin" else "KiB"
        record["work"] = dict(WORK)
        events.close()
        write_new(output / "RESULT.json", json_bytes(record))
        outputs = [{"path": p.name, "bytes": p.stat().st_size, "sha256": sha(p.read_bytes())}
                   for p in sorted(output.iterdir()) if p.is_file()]
        write_new(output / "OUTPUT_MANIFEST.json", json_bytes(outputs))
        print(json.dumps({"status": record["status"], "accepted": record["accepted"],
                          "work": record["work"], "wall_ns": record["wall_ns"],
                          "cpu_ns": record["cpu_ns"]}, sort_keys=True), flush=True)
    return 0 if record["accepted"] else 1


if __name__ == "__main__":
    sys.exit(main())
