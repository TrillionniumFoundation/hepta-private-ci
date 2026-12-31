"""Single predeclared exposed-batch execution. Source is reviewed before launch."""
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
    if manifest["schema"] != "hepta.feature-message.source-manifest.v1":
        raise ValueError("manifest schema")
    for item in manifest["files"]:
        inspect_pinned(source, item)
    return manifest


def load_core(source):
    spec = importlib.util.spec_from_file_location("hepta_frozen_feature_codec",
                                                 source / "codec_core.py")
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


def make_encoder(core, ranges, bits, delta, weights, bias):
    def encode(row):
        if bits is None:
            return 1, core.raw_payload(row.features), "infeasible_bit_budget"
        original = tuple(map(core.exact_f64, row.features))
        try:
            indices = core.quantize(original, ranges, bits)
        except core.OutOfRange:
            return 1, core.raw_payload(row.features), "out_of_range"
        reconstructed = core.reconstruct(indices, ranges, bits)
        scores = exact_head(core, reconstructed, weights, bias)
        _, _, passed = core.certified_choice(scores, delta)
        if passed:
            return 0, core.pack_indices(indices, bits), "strict_interval_gate"
        return 1, core.raw_payload(row.features), "margin_not_certified"
    return encode


def reference_oracle(core, blobs, rows, exact_weights, exact_bias, weights, bias, eta):
    """Called only after all encoded streams and their seal have been written."""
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
            oracle.append((original_exact, prediction))
    return oracle, {"rows": len(oracle), "failure_count": len(failures),
                    "failures": failures, "maximum_original_roundoff": core.frac_json(maximum_error),
                    "labels_parsed_or_used": False}


def validate_stream(core, directory, artifact, rows, oracle, ranges, bits, delta,
                    weights, bias, exact_weights, exact_bias):
    counts = {"rows": 0, "compressed": 0, "raw": 0, "decision_changes": 0,
              "bound_violations": 0, "identity_or_mode_changes": 0,
              "raw_payload_changes": 0, "compressed_gate_failures": 0}
    maximum_compressed_error = F(0)
    context_sha = artifact["context_sha256"]
    audit_path = directory / (artifact["path"] + ".audit.csv")
    with (directory / artifact["path"]).open("rb") as stream, audit_path.open("x", newline="") as audit:
        core.read_prefix(stream, artifact["context"])
        writer = csv.writer(audit)
        writer.writerow(["split", "sample", "mode", "reason", "packet_bytes",
                         "compressed_gate", "decision_matches", "uniform_error_bound",
                         "raw_payload_exact"])
        for row, original, expected in zip(rows, oracle, artifact["records"]):
            encoded = core.read_frame(stream)
            mode, payload = core.unframe(encoded, row.split, row.sample, context_sha)
            counts["rows"] += 1
            if mode != expected[0] or len(encoded) != expected[2]:
                counts["identity_or_mode_changes"] += 1
            raw_exact, gate, bounded = True, None, True
            if mode == 0:
                core.require(bits is not None and delta is not None, "compressed mode lacks plan")
                indices = core.unpack_indices(payload, bits)
                features = core.reconstruct(indices, ranges, bits)
                output = exact_head(core, features, exact_weights, exact_bias)
                prediction, _, gate = core.certified_choice(output, delta)
                if not gate:
                    counts["compressed_gate_failures"] += 1
                error = max(abs(x - y) for x, y in zip(output, original[0]))
                bounded = error <= delta
                maximum_compressed_error = max(maximum_compressed_error, error)
                if not bounded:
                    counts["bound_violations"] += 1
                counts["compressed"] += 1
            else:
                decoded = core.unpack_raw(payload)
                raw_exact = payload == core.raw_payload(row.features)
                if not raw_exact:
                    counts["raw_payload_changes"] += 1
                output = float_head(core, decoded, weights, bias)
                prediction = core.first_argmax(output)
                counts["raw"] += 1
            matches = prediction == original[1]
            if not matches:
                counts["decision_changes"] += 1
            writer.writerow([row.split, row.sample, mode, expected[1], len(encoded),
                             "" if gate is None else int(gate), int(matches),
                             int(bounded), int(raw_exact)])
        core.require(stream.read(1) == b"", "trailing frame or data")
        audit.flush()
        os.fsync(audit.fileno())
    if counts["rows"] != 5249 or counts["compressed"] + counts["raw"] != 5249:
        raise AssertionError("incomplete stream validation")
    if sha((directory / artifact["path"]).read_bytes()) != artifact["counts"]["wire_sha256"]:
        raise ValueError("wire changed during independent validation")
    counts["maximum_compressed_logit_error"] = core.frac_json(maximum_compressed_error)
    counts["accepted"] = all(counts[key] == 0 for key in (
        "decision_changes", "bound_violations", "identity_or_mode_changes",
        "raw_payload_changes", "compressed_gate_failures"))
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
    record = {"schema": "hepta.exposed-feature-message.result.v1", "status": "running",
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
            eta, per_class, magnitude = core.uniform_roundoff(exact_weights, exact_bias, ranges)
            amplitudes = core.coefficients(exact_weights, ranges)
            return (blobs, identities, rows, weights, bias, exact_weights, exact_bias,
                    ranges_float, ranges, eta, per_class, magnitude, amplitudes)
        prepared, timing = timed(prepare)
        record["phases"]["input_scan_ranges_and_bounds"] = timing
        (blobs, identities, rows, weights, bias, exact_weights, exact_bias,
         ranges_float, ranges, eta, per_class, magnitude, amplitudes) = prepared
        write_new(output / "INPUTS_BEFORE.json", json_bytes(identities))
        shared = {
            "schema": "hepta.exposed-feature-message.context.v1",
            "feature_profile": "hepta.hcsn.reflected-network.fixed-physics.8cell-166parameter.research.v1",
            "numeric_type": "eight finite binary64 source values",
            "features": [("upper_normalized_boundary_mean_" if i < 4 else
                          "upper_normalized_boundary_final_") + str(i % 4) for i in range(8)],
            "head_layout": "weights[76+i*10+c],bias[156+c],first-argmax",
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
        raw_context = dict(shared, codec="raw_binary64_little_endian_v1")
        baseline, timing = timed(lambda: write_stream(
            core, output / "baseline_raw.bin", raw_context, rows,
            lambda row: (1, core.raw_payload(row.features), "raw_baseline")))
        record["phases"]["baseline_pack"] = timing
        artifacts, plans = [], []
        for denominator in protocol["delta_denominators"]:
            delta = F(1, denominator)
            def plan():
                bits = core.allocate_bits(amplitudes, delta, eta)
                quantization = (None if bits is None else
                                sum((a / (1 << b) for a, b in zip(amplitudes, bits)), F(0)))
                context = dict(shared, codec="midpoint_bitpacked_exact_reconstruction_v1",
                               target_delta=core.frac_json(delta),
                               bits=None if bits is None else list(bits),
                               ranges=[{"low_hex": lo.hex(), "high_hex": hi.hex()}
                                       for lo, hi in ranges_float],
                               global_roundoff_bound=core.frac_json(eta),
                               quantization_bound=None if quantization is None else core.frac_json(quantization),
                               amplitudes=[core.frac_json(a) for a in amplitudes],
                               gate="exact approximate margin strictly greater than twice target delta",
                               out_of_range="raw 64-byte feature fallback")
                return bits, context, quantization
            planned, planning_time = timed(plan)
            bits, context, quantization = planned
            artifact, encoding_time = timed(lambda: write_stream(
                core, output / ("delta_" + str(denominator) + ".bin"), context, rows,
                make_encoder(core, ranges, bits, delta, exact_weights, exact_bias)))
            artifacts.append(artifact)
            plans.append({"denominator": denominator, "bits": bits, "delta": delta,
                          "quantization": quantization})
            record["phases"]["delta_" + str(denominator) + "_planning"] = planning_time
            record["phases"]["delta_" + str(denominator) + "_encoding"] = encoding_time
            event({"stage": "encoded", "denominator": denominator,
                   "wire_sha256": artifact["counts"]["wire_sha256"],
                   "counts": artifact["counts"], "oracle_columns_consulted": False})
        seal = {"schema": "hepta.feature-message.encoding-seal.v1",
                "all_streams_written_before_oracle": True, "labels_used": False,
                "artifacts": [{"path": a["path"], "context_sha256": a["context_sha256"],
                               "wire_sha256": a["counts"]["wire_sha256"],
                               "wire_bytes": a["counts"]["wire_bytes"]}
                              for a in [baseline] + artifacts]}
        write_new(output / "ENCODING_SEAL.json", json_bytes(seal))
        oracle_result, timing = timed(lambda: reference_oracle(
            core, blobs, rows, exact_weights, exact_bias, weights, bias, eta))
        oracle, oracle_report = oracle_result
        record["phases"]["independent_original_logit_validation"] = timing
        record["original_head_validation"] = oracle_report
        baseline_validation, timing = timed(lambda: validate_stream(
            core, output, baseline, rows, oracle, ranges, None, None,
            weights, bias, exact_weights, exact_bias))
        record["phases"]["baseline_unpack_and_head"] = timing
        record["baseline"] = {"bytes": baseline["counts"], "validation": baseline_validation}
        outcomes = []
        for artifact, plan in zip(artifacts, plans):
            validation, timing = timed(lambda: validate_stream(
                core, output, artifact, rows, oracle, ranges, plan["bits"], plan["delta"],
                weights, bias, exact_weights, exact_bias))
            record["phases"]["delta_" + str(plan["denominator"]) + "_unpack_and_head_validation"] = timing
            outcomes.append({"target_delta": core.frac_json(plan["delta"]),
                             "bits": plan["bits"],
                             "feasible_compressed_plan": plan["bits"] is not None,
                             "bytes": artifact["counts"], "validation": validation,
                             "net_bytes_minus_raw_baseline": artifact["counts"]["wire_bytes"] - baseline["counts"]["wire_bytes"],
                             "context": artifact["context"]})
        record["arms"] = outcomes
        record["global_roundoff_bound"] = core.frac_json(eta)
        record["per_class_roundoff_bounds"] = [core.frac_json(x) for x in per_class]
        record["uniform_head_magnitude_bounds"] = [core.frac_json(x) for x in magnitude]
        post = [inspect_pinned(input_root, item)[1] for item in pins["files"]]
        write_new(output / "INPUTS_AFTER.json", json_bytes(post))
        load_source_manifest(source, args.manifest_sha256)
        record["source_and_inputs_unchanged"] = post == identities
        record["rounding_environment_after"] = rounding_environment()
        core.require(record["rounding_environment_after"] == environment, "floating environment changed")
        record["status"] = "completed"
        record["accepted"] = (len(controls) == 12 and oracle_report["failure_count"] == 0
                              and baseline_validation["accepted"]
                              and all(x["validation"]["accepted"] for x in outcomes)
                              and record["source_and_inputs_unchanged"])
        core.require(WORK["batch_exact_head_evaluations"] <= protocol["max_batch_exact_head_evaluations"]
                     and WORK["batch_binary64_head_evaluations"] <= protocol["max_batch_binary64_head_evaluations"]
                     and WORK["batch_exact_head_evaluations"] + WORK["batch_binary64_head_evaluations"]
                     <= protocol["max_batch_total_head_evaluations"], "frozen head evaluation budget")
        record["full_166_weights_unchanged"] = True
        record["range_population"] = "entire previously exposed 5249-row batch; not holdout"
        record["oracle_scope"] = "post-seal independent verification only"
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
