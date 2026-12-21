"""Replay archived simulator rows through the existing native ridge JSON caller.

This is numerical interoperability, with no Memory Replay or installation grant.
The independent simulator verifier runs before any native fitting.
"""

import argparse
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import time

Q = 1 << 24
FEATURES = 5
MAX_BYTES = 2_000_000


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_training(directory, entry):
    name = entry["path"]
    require(Path(name).name == name, "training entry must be a local basename")
    stored = (directory / name).read_bytes()
    require(len(stored) <= MAX_BYTES, "oversized stored training evidence")
    with gzip.GzipFile(fileobj=io.BytesIO(stored)) as stream:
        raw = stream.read(MAX_BYTES + 1)
    require(len(raw) <= MAX_BYTES, "oversized expanded training evidence")
    require(hashlib.sha256(stored).hexdigest() == entry["stored_sha256"],
            "stored training bytes changed")
    require(hashlib.sha256(raw).hexdigest() == entry["raw_sha256"],
            "raw training bytes changed")
    rows = [{k: v if k == "role" else int(v) for k, v in row.items()}
            for row in csv.DictReader(io.StringIO(raw.decode()))]
    require(len(rows) == entry["rows"], "training row count changed")
    return rows


def source_key(row):
    """Identity is unchanged when a source row is repacked or repartitioned."""
    return ["hepta.closed-loop.synthetic-source-row.v1", row["seed"], row["role"],
            row["round"], row["episode"], row["step"]]


def encode_sources(sources):
    rows, manifest, seen = [], [], set()
    for entry, observations in sources:
        for ordinal, observation in enumerate(observations):
            key = source_key(observation)
            identifier = digest(key)
            require(identifier not in seen, "duplicate underlying source row")
            seen.add(identifier)
            position, recovery = observation["position"], observation["recovery"]
            label = observation["label"]
            require(0 <= position < 16 and recovery in (0, 1) and label in (0, 1),
                    "invalid source observation")
            features = [0] * FEATURES
            features[4 if recovery else position // 4] = Q
            target = [0, 0]
            target[label] = Q
            encoded = {"sample_id": identifier, "features_q24": features,
                       "targets_q24": target}
            rows.append(encoded)
            manifest.append({"sample_id": identifier, "source_key": key,
                             "raw_source_sha256": entry["raw_sha256"],
                             "source_row_ordinal": ordinal,
                             "source_row_digest": digest(observation),
                             "numerical_row_digest": digest(encoded)})
    require(rows, "empty source set")
    return rows, manifest


def native_request(prior, rows):
    weights = prior["weights_q24"]
    require(len(weights) == 6 and all(len(row) == 2 for row in weights),
            "simulator affine parameter shape")
    require(type(prior["generation"]) is int and prior["generation"] >= 0,
            "invalid simulator generation")
    # Native rows are action-major, then unchanged value and uncertainty rows.
    action_weights = [weights[feature][action]
                      for action in range(2) for feature in range(FEATURES)]
    return {
        "cell_id": "closed-loop.native-research.cell",
        # The offline fitter retains its source generation. This mapping does
        # not claim that a new artifact generation was published or installed.
        "generation": prior["generation"] + 1,
        "encoder_digest": digest("closed-loop.five-bin-fixed-encoder.v1"),
        "feature_schema_digest": digest(["main-position-bins-0..3", "recovery-bin-4"]),
        "normalization_digest": digest("one-hot-0-or-Q24;bias-Q24-one"),
        "target_units_digest": digest("one-hot-observed-expert-action-0-or-1"),
        "action_ids": ["action-0", "action-1"], "feature_width": FEATURES,
        "prior_weights_q24": action_weights + [0] * (2 * FEATURES),
        "prior_bias_q24": list(weights[-1]) + [0, 0],
        "abstain_threshold_q24": Q // 2,
        "regularization_q24": Q, "shards": [rows],
    }


def call_native(binary, request):
    started = time.perf_counter()
    result = subprocess.run([str(binary)], input=canonical(request),
                            capture_output=True, timeout=60, check=False)
    wall = time.perf_counter() - started
    require(len(result.stdout) <= MAX_BYTES and len(result.stderr) <= MAX_BYTES,
            "oversized native output")
    return result, wall


def write_gzip(path, value):
    raw = canonical(value)
    stored = gzip.compress(raw, mtime=0)
    require(len(stored) <= 512_000, "evidence blob exceeds repository bound")
    path.write_bytes(stored)
    return {"path": path.name, "raw_sha256": hashlib.sha256(raw).hexdigest(),
            "stored_sha256": hashlib.sha256(stored).hexdigest()}


def action_table(weights):
    return [int(row[1] + weights[-1][1] > row[0] + weights[-1][0])
            for row in weights[:-1]]


def check_native_fit(request, actual, archived):
    require(actual["profile"] == "hepta.head-ridge.offline-research.v1",
            "unexpected native profile")
    require(actual["training_or_publication_permission"] is False,
            "unexpected native permission")
    rows = [row for shard in request["shards"] for row in shard]
    require(actual["sample_count"] == len(rows), "native sample count")
    w, b = actual["weights_q24"], actual["bias_q24"]
    require(len(w) == 20 and len(b) == 4, "native output shape")
    require(w[10:] == request["prior_weights_q24"][10:] and
            b[2:] == request["prior_bias_q24"][2:], "non-action rows changed")
    coefficients = [[w[action * FEATURES + feature] for action in range(2)]
                    for feature in range(FEATURES)] + [b[:2]]
    # The archived solution has an independent rational-optimum check. Exact
    # parameter equality transfers that check without a floating tolerance.
    require(coefficients == archived["weights_q24"],
            "native and archived Q24 parameters differ; retain and investigate")
    residual = []
    for action in range(2):
        old = request["prior_weights_q24"][action * FEATURES:(action + 1) * FEATURES]
        old = old + [request["prior_bias_q24"][action]]
        current = [row[action] for row in coefficients]
        for coordinate in range(FEATURES + 1):
            value = Q * Q * (current[coordinate] - old[coordinate])
            for row in rows:
                features = row["features_q24"] + [Q]
                predicted_q48 = sum(x * weight for x, weight in zip(features, current))
                value += features[coordinate] * (predicted_q48 - Q * row["targets_q24"][action])
            residual.append(str(value))
    require(actual["exact_normal_residual_q72"] == residual, "native Q72 residual mismatch")
    require(action_table(coefficients) == action_table(archived["weights_q24"]),
            "native action table changed")
    return {"parameters_equal": True, "exact_residual_equal": True,
            "action_table": action_table(coefficients), "nonaction_rows_preserved": True,
            "head_digest": actual["head_digest"], "samples": len(rows)}


def fits(directory, study):
    base = study["base"]
    source = (base["training"], read_training(directory, base["training"]))
    zero = {"weights_q24": [[0, 0] for _ in range(6)], "generation": 0}
    yield "base", [source], zero, base["policy"]
    for method in ("extra_expert", "learner_visited"):
        sources = [source]
        for trial in study["methods"][method]["trials"]:
            entry = trial["training"]
            sources.append((entry, read_training(directory, entry)))
            yield f"{method}_{trial['round']}", list(sources), trial["parent"], trial["candidate"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    bridge_started = time.perf_counter()
    require(__debug__, "verification must run without Python -O")
    binary = args.binary.resolve(strict=True)
    verifier = Path(__file__).with_name("verify.py").resolve(strict=True)
    args.output.mkdir(parents=True, exist_ok=False)
    verification_started = time.perf_counter()
    verified = subprocess.run([sys.executable, str(verifier), str(args.directory)],
                              capture_output=True, timeout=300, check=False)
    verification_wall = time.perf_counter() - verification_started
    (args.output / "simulator-verification.log").write_bytes(verified.stdout + verified.stderr)
    require(verified.returncode == 0, "independent simulator verification failed")
    protocol = json.loads((args.directory / "protocol.json").read_text())
    require(protocol["seeds"] == list(range(620190, 620210)), "unexpected simulator seeds")
    manifest = {"schema": "hepta.closed-loop.native-interoperability.v1",
                "binary_sha256": hashlib.sha256(binary.read_bytes()).hexdigest(),
                "bridge_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                "verifier_sha256": hashlib.sha256(verifier.read_bytes()).hexdigest(),
                "source_protocol_sha256": hashlib.sha256((args.directory / "protocol.json").read_bytes()).hexdigest(),
                "source_generation_mapping": "native_source = simulator_parent + 1",
                "native_fitter_creates_successor_generation": False,
                "independent_verification_wall_seconds": verification_wall,
                "timing_scope": {
                    "native_call": "JSON serialization, cold process startup, native parsing/moments/solve/output, transport and exit",
                    "input_preparation": "study/source loading, source hash checks, CSV decoding, row encoding and input archive writes",
                    "excluded_from_native_call": "build, transfer, input preparation, independent verification and output checks",
                    "build_and_transfer": "external; recorded separately in build provenance, not included in bridge wall time"},
                "raw_trace_replay_permission": False, "installation_authority": False,
                "reward_authority": False, "seeds": protocol["seeds"]}
    (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    results, control_request, source_loads = [], None, []
    for seed in protocol["seeds"]:
        source_started = time.perf_counter()
        source_directory = args.directory / str(seed)
        study_bytes = (source_directory / "study.json").read_bytes()
        study = json.loads(study_bytes)
        fit_inputs = list(fits(source_directory, study))
        source_loads.append({"seed": seed, "wall_seconds": time.perf_counter() - source_started})
        for name, sources, prior, candidate in fit_inputs:
            preparation_started = time.perf_counter()
            rows, row_manifest = encode_sources(sources)
            request = native_request(prior, rows)
            stem = f"{seed}_{name}"
            input_record = write_gzip(args.output / f"{stem}.input.json.gz",
                                     {"request": request, "row_manifest": row_manifest})
            preparation_wall = time.perf_counter() - preparation_started
            native, wall = call_native(binary, request)
            record = {"seed": seed, "fit": name, "input": input_record,
                      "input_encoding_archive_wall_seconds": preparation_wall,
                      "study_sha256": hashlib.sha256(study_bytes).hexdigest(),
                      "pooled_exit_code": native.returncode, "pooled_wall_seconds": wall,
                      "pooled_stdout": native.stdout.decode(), "pooled_stderr": native.stderr.decode()}
            record_path = args.output / f"{stem}.result.json"
            record_path.write_text(json.dumps(record, indent=2) + "\n")
            require(native.returncode == 0, "native pooled fit failed")
            actual = json.loads(native.stdout)
            checked = check_native_fit(request, actual, candidate)
            sharded_request = {**request, "shards": [rows[i::4] for i in range(4)]}
            sharded, shard_wall = call_native(binary, sharded_request)
            record.update({"sharded_exit_code": sharded.returncode,
                           "sharded_wall_seconds": shard_wall,
                           "sharded_stdout": sharded.stdout.decode(),
                           "sharded_stderr": sharded.stderr.decode()})
            record_path.write_text(json.dumps(record, indent=2) + "\n")
            require(sharded.returncode == 0, "native disjoint-shard fit failed")
            require(json.loads(sharded.stdout) == actual, "native pooled/sharded outputs differ")
            record["checks"] = {**checked, "pooled_sharded_equal": True}
            record_path.write_text(json.dumps(record, indent=2) + "\n")
            results.append({"seed": seed, "fit": name, **record["checks"],
                            "input_encoding_archive_wall_seconds": preparation_wall,
                            "pooled_wall_seconds": wall, "sharded_wall_seconds": shard_wall})
            control_request = request
    require(len(results) == 100, "incomplete native fit matrix")
    controls = {}
    first = control_request["shards"][0][0]
    malformed = {**first, "targets_q24": [8 * Q + 1, 0]}
    for name, request in {
        "duplicate_source_row": {**control_request, "shards": control_request["shards"] + [[first]]},
        "out_of_range_target": {**control_request, "shards": [[malformed]]},
    }.items():
        result, wall = call_native(binary, request)
        controls[name] = {"exit_code": result.returncode, "stdout": result.stdout.decode(),
                          "stderr": result.stderr.decode(), "wall_seconds": wall}
        (args.output / "controls.json").write_text(json.dumps(controls, indent=2) + "\n")
        require(result.returncode != 0, f"native control accepted: {name}")
    summary = {"result": "PASS", "fits": len(results), "native_calls": 202,
               "bridge_wall_seconds": time.perf_counter() - bridge_started,
               "independent_verification_wall_seconds": verification_wall,
               "source_loading": source_loads,
               "input_preparation_wall_seconds": sum(item["wall_seconds"] for item in source_loads) +
                   sum(item["input_encoding_archive_wall_seconds"] for item in results),
               "source_rows_across_fit_inputs": sum(item["samples"] for item in results),
               "controls_rejected": len(controls), "fits_detail": results,
               "raw_trace_replay_permission": False, "installation_authority": False,
               "reward_authority": False}
    (args.output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({key: value for key, value in summary.items() if key != "fits_detail"}))


if __name__ == "__main__":
    main()
