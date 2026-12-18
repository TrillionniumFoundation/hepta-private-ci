"""Replay the exposed 3072D router pair through the real HCHPOL01 codec.

No behavior probabilities, holdout evidence or new task outcomes are generated.
The frozen source cohort is already exposed development data.
"""

import argparse
import hashlib
import json
import struct
import subprocess
import time
from pathlib import Path


REQUEST_SHA = "dd8bf07ba4bb99589b93f9fcf9ad8b4739e505e207535a5414bab096a74f06e1"
NATIVE_RESULT_SHA = "b5e319ef19e05e2c9c06c24213efe8823965e50de30e16dea750cdee27e83e35"
PARENT_HEAD = "1242aaf5a09b2320b6bf7892f57fb5b645b7d89003213eb1d334e039bbfddd6c"
CANDIDATE_HEAD = "0946d32269323c1ca0244f8ae58ddf2b9c1006d506e02d27c0a82cd4b5e664bd"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pinned(path, expected=None):
    data = path.read_bytes()
    if expected is not None and digest(data) != expected:
        raise ValueError(f"source identity changed: {path}")
    return data


def encode(head, generation, encoder, actions):
    """Transport encoder only; the Rust consumer validates and re-encodes it."""
    def identifier(text):
        raw = text.encode("utf8")
        return struct.pack(">H", len(raw)) + raw

    output = bytearray(b"HCHPOL01")
    output += identifier(head["cell_id"])
    output += struct.pack(">Q", generation)
    output += bytes.fromhex(encoder)
    output += bytes.fromhex(head["expected_head_digest"])
    output += struct.pack(">IIqq", head["input_width"], head["action_width"],
                          head["abstain_threshold_q24"], 0)
    for action in actions:
        output += identifier(action)
    output += identifier("native:abstain")
    for value in head["weights_q24"] + head["bias_q24"]:
        output += struct.pack(">q", value)
    return bytes(output)


def run(binary, output, name, args):
    started = time.monotonic()
    process = subprocess.run([str(binary), *map(str, args)], capture_output=True,
                             timeout=60, check=False)
    (output / f"{name}.stdout").write_bytes(process.stdout)
    (output / f"{name}.stderr").write_bytes(process.stderr)
    result = {"name": name, "argv": [str(binary), *map(str, args)],
              "exit_code": process.returncode,
              "wall_seconds": time.monotonic() - started}
    if process.returncode:
        raise RuntimeError(json.dumps(result) + process.stderr.decode(errors="replace"))
    return result


def read_replay(path):
    lines = path.read_text().splitlines()
    if lines[0] != "hepta.cell-head-policy.replay.v1":
        raise ValueError("wrong Rust output schema")
    metadata = dict(line.split("\t", 1) for line in lines[1:5])
    if metadata["authority_claimed"] != "false" or metadata["fresh_encoder_forwards"] != "0":
        raise ValueError("unsupported claim in replay")
    header = lines[5].split("\t")
    rows = [dict(zip(header, line.split("\t"), strict=True)) for line in lines[6:]]
    if len({row["request_id"] for row in rows}) != len(rows):
        raise ValueError("duplicate replay row")
    return metadata, rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--binary-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    request_raw = pinned(args.source_root / "inputs/REQUEST.json", REQUEST_SHA)
    result_raw = pinned(args.source_root / "lp-native-v1/RESULT.json", NATIVE_RESULT_SHA)
    candidate_raw = pinned(args.source_root / "lp-native-v1/candidate.json")
    pinned(args.binary, args.binary_sha256)
    request, native, candidate = map(json.loads, (request_raw, result_raw, candidate_raw))
    if (request["parent"]["expected_head_digest"] != PARENT_HEAD
            or candidate["head"]["expected_head_digest"] != CANDIDATE_HEAD
            or candidate["source_request_digest"] != REQUEST_SHA
            or candidate["encoder_digest"] != request["encoder_digest"]
            or candidate["generation"] != request["generation"]):
        raise ValueError("source head or derivation binding mismatch")
    rows = request["guards"] + request["targets"]
    if len(rows) != 16 or any(len(row["features_q24"]) != 3072 for row in rows):
        raise ValueError("wrong frozen cohort shape")
    args.output.mkdir(exist_ok=False)
    features = "hepta.recorded-features.tsv.v1\n" + "".join(
        row["request_id"] + "\t" + ",".join(map(str, row["features_q24"])) + "\n"
        for row in rows)
    feature_path = args.output / "recorded-features.tsv"
    feature_path.write_text(features)
    processes, artifacts, comparisons = [], {}, {}
    expected = {row["request_id"]: row for row in native["comparisons"]}
    for name, head in [("parent", request["parent"]), ("candidate", candidate["head"])]:
        original = args.output / f"{name}.input.policy"
        canonical = args.output / f"{name}.canonical.policy"
        replay = args.output / f"{name}.replay.tsv"
        original.write_bytes(encode(head, request["generation"], request["encoder_digest"], native["route_order"]))
        processes.append(run(args.binary, args.output, f"{name}-canonicalize",
                             ["canonicalize", original, canonical]))
        if original.read_bytes() != canonical.read_bytes():
            raise ValueError("actual Rust canonical encoding changed the input")
        processes.append(run(args.binary, args.output, f"{name}-replay",
                             ["replay", canonical, feature_path, replay]))
        metadata, actual = read_replay(replay)
        if metadata["artifact_sha256"] != digest(canonical.read_bytes()):
            raise ValueError("artifact output identity mismatch")
        if metadata["recorded_features_sha256"] != digest(feature_path.read_bytes()):
            raise ValueError("feature output identity mismatch")
        if set(expected) != {row["request_id"] for row in actual}:
            raise ValueError("replay cohort identity mismatch")
        for row in actual:
            old = expected[row["request_id"]][name]
            observed = {"action_logits_q24": list(map(int, row["logits_q24"].split(","))),
                        "value_q24": int(row["value_q24"]),
                        "uncertainty_q24": int(row["uncertainty_q24"]),
                        "abstain": row["abstain"] == "true"}
            if observed != old["router"] or row["selected_action"] != old["route_edge"]:
                raise ValueError("head execution differs from frozen Circuit replay")
            if observed["action_logits_q24"][0] == observed["action_logits_q24"][1]:
                raise ValueError("tie semantics require separate qualification")
            if row["head_digest"] != head["expected_head_digest"]:
                raise ValueError("wrong executed head")
        artifacts[name] = {"sha256": digest(canonical.read_bytes()), "bytes": canonical.stat().st_size,
                           "head_digest": head["expected_head_digest"]}
        comparisons[name] = len(actual)
    report = {"schema": "hepta.exposed-cell-head-policy-artifact-replay.v1", "status": "completed",
              "source_request_sha256": REQUEST_SHA, "source_native_result_sha256": NATIVE_RESULT_SHA,
              "source_candidate_json_sha256": digest(candidate_raw), "binary_sha256": args.binary_sha256,
              "artifacts": artifacts, "matched_native_rows": comparisons, "actual_head_forwards": 32,
              "fresh_encoder_forwards": 0, "new_task_episodes": 0, "known_teacher_distribution": False,
              "ope_claimed": False, "generalization_claimed": False, "authority_claimed": False,
              "profile_difference": "HCHPOL01 abstains on ties; native router selects first maximum. All 16 frozen rows have unique maxima.",
              "processes": processes}
    (args.output / "RESULT.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
