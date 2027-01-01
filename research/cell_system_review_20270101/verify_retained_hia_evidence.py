"""Independently reconstruct retained replies; no native or cloud calls."""

import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import struct


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    raw = path.read_bytes()
    if path.suffix == ".gz":
        raw = gzip.decompress(raw)
    return json.loads(raw), raw


def reply(arguments):
    source, output, workspace = arguments
    invalid = (1 << 32) - 1
    if len(source) < 24 or workspace:
        return invalid, output
    version = int.from_bytes(source[:8], "little")
    count = int.from_bytes(source[8:16], "little")
    if version != 1 or not 1 <= count <= 4096 or len(source) != 24 + 16 * count:
        return invalid, output
    if len(output) < 32:
        return invalid - 1, output
    words = [int.from_bytes(source[j:j + 8], "little", signed=True)
             for j in range(16, len(source), 8)]
    scale, limit = 1 << 24, 8 << 24
    if not all(-limit <= word <= limit for word in words):
        return invalid, output
    total = words[0] * scale
    for feature, weight in zip(words[1:1 + count], words[1 + count:]):
        total += feature * weight
    result = (abs(total) // scale) * (-1 if total < 0 else 1)
    status = int(result < -limit or result > limit)
    return 32, struct.pack("<QQQq", 1, count, status, 0 if status else result) + output[32:]


def verify(directory):
    data = directory / "evidence" / "affine_native"
    workload, workload_bytes = read(data / "workload_full136.json.gz")
    expected, expected_bytes = read(data / "expected_full136.json.gz")
    compressed = (data / "native_full136_transcript.jsonl.gz").read_bytes()
    transcript_bytes = gzip.decompress(compressed)
    transcript = [json.loads(line) for line in transcript_bytes.splitlines()]
    result, _ = read(data / "native_full136_result.json")
    child = result["child_result"]
    assert result["returncode"] == 0 and not result["timed_out"]
    assert child["identities"] == child["after_identities"]
    identities = child["identities"]
    assert digest(workload_bytes) == identities["workload"]
    assert digest(expected_bytes) == identities["expected"]
    assert digest(transcript_bytes) == child["transcript_sha256"]
    assert digest(compressed) == result["compressed_transcript_sha256"]
    assert len(transcript_bytes) == child["transcript_bytes"]
    for filename, identity in [("prepare_affine_audit.py", "oracle"),
                               ("run_native_audit.py", "harness")]:
        assert digest((data / filename).read_bytes()) == identities[identity]
    source = directory.parents[1] / "hia" / "neuron_multimodal_affine.hepta"
    assert digest(source.read_bytes()) == identities["source"]
    assert len(workload["cases"]) == len(expected["cases"]) == len(transcript) == 136
    returns, statuses = Counter(), Counter()
    for index, (case, reference, observed) in enumerate(
            zip(workload["cases"], expected["cases"], transcript)):
        assert index == reference["index"] == observed["index"]
        assert reference["label"] == observed["label"]
        arguments = [bytes.fromhex(item["bytes_hex"]) for item in case["arguments"]]
        code, output = reply(arguments)
        assert code == observed["return_u32"] == reference["return_u32"]
        assert observed["raw_return_u64"] & 0xFFFFFFFF == code
        assert code == observed["expected_return_u32"] == case["expected"]["values"][0]
        assert output.hex() == reference["expected_output_hex"]
        assert len(observed["buffers"]) == 3
        for arg, (buffer, before_body, after_body) in enumerate(zip(
                observed["buffers"], arguments, [arguments[0], output, arguments[2]])):
            before = bytes.fromhex(buffer["before_complete_hex"])
            after = bytes.fromhex(buffer["after_complete_hex"])
            offset, size = buffer["body_offset"], buffer["body_bytes"]
            assert offset == 33 and size == len(before_body)
            assert len(before) == len(after) == offset + size + 49
            assert before[offset:offset + size] == before_body
            derived = before[:offset] + after_body + before[offset + size:]
            assert after == bytes.fromhex(buffer["expected_complete_hex"]) == derived
            assert buffer["matched"] is True
            snapshot = case["expected"]["buffers"][arg]
            assert snapshot["argument"] == arg and snapshot["byte_length"] == len(after_body)
            assert snapshot["sha256"] == digest(after_body)
        assert observed["matched"] is True
        returns[str(code)] += 1
        if code == 32:
            statuses[str(int.from_bytes(output[16:24], "little"))] += 1
    assert dict(returns) == {"32": 69, "4294967294": 16, "4294967295": 51}
    assert dict(statuses) == {"0": 63, "1": 6}

    canonical, _ = read(data / "canonical32_measurements.json")
    evaluation, _ = read(data / "canonical32_evaluation.json")
    small, _ = read(data / "workload_canonical32.json")
    selected = [case for case in workload["cases"]
                if len(case["arguments"][0]["bytes_hex"]) < 2500][:32]
    assert small["cases"] == selected and canonical["planned_cases"] == 32
    assert canonical["planned_workload_complete"] is True
    assert canonical["outcome"] == evaluation["outcome"] == "unchanged"
    assert canonical["baseline_value"] == canonical["candidate_value"] == "17920"
    assert canonical["improvement_ratio"] == 0.0
    for side in ("baseline", "candidate"):
        assert canonical[side + "_artifact"]["sha256"] == identities["native"]
        normal = canonical["native_runs"][side]["normal"]
        assert normal["returncode"] == 0 and normal["termination_confirmed"]
        report = normal["report"]
        assert report["complete"] and report["completed_cases"] == 32
        assert report["measured_calls"] == len(report["observations"]) == 32
        for case, observed in zip(selected, report["observations"]):
            for field in ("status", "values", "buffers"):
                assert observed[field] == case["expected"][field]
            assert observed["mismatch"] is False
    assert evaluation["report_complete"] and evaluation["termination_confirmed"]
    assert evaluation["adopted"] is False

    cloud, cloud_bytes = read(data / "projection_change_cloud_result.json")
    assert cloud_bytes == (data / "projection_change_local_result.json").read_bytes()
    observations, _ = read(data / "cloud_tool_observations.json")
    collect = next(row for row in observations["records"] if row["key"] == "emit_collect_v2_1")
    receipt = json.loads(collect["value"]["stdout"])["result"]
    assert receipt["state"] == "COLLECTED"
    assert receipt["effects"]["release"]["status"] == "confirmed"
    manifest = receipt["artifact_manifest"]["projection_change_result.json"]
    assert manifest["sha256"] == digest(cloud_bytes)
    assert manifest["size"] == len(cloud_bytes) == 568
    assert cloud["violations"] == cloud["native_calls"] == 0
    return {
        "schema": "hepta.cell.root-hia-retained-evidence-review.v1",
        "review_type": "read-only independent reconstruction of retained execution bytes",
        "additional_native_calls": 0, "additional_cloud_submissions": 0,
        "complete_transcript_cases": len(transcript),
        "all_three_buffer_bodies_and_guards_reconstructed": True,
        "return_counts": dict(returns), "semantic_status_counts": dict(statuses),
        "source_and_execution_identities": identities,
        "transcript_sha256": digest(transcript_bytes),
        "canonical_cases_per_side": 32, "canonical_baseline_equals_candidate": True,
        "canonical_outcome": "unchanged", "candidate_adopted": False,
        "cloud_result_sha256": digest(cloud_bytes), "cloud_matches_local_bytes": True,
        "cloud_state": receipt["state"], "cloud_owned_resource_release_confirmed": True,
        "product_qualification": False, "all_input_refinement_proved": False,
        "task_benefit_measured": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    review = verify(Path(__file__).resolve().parent)
    serialized = json.dumps(review, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(serialized)
    print(serialized, end="")
