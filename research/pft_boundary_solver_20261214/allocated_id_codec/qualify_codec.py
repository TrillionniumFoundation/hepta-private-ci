"""One frozen actual-input qualification; no cloud submission or seed replay."""

import argparse
import copy
from fractions import Fraction
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import sys
import time

from allocated_id_codec import decode_allocated_ids_v1, encode_allocated_ids_v1


def sha(data):
    return hashlib.sha256(data).hexdigest()


def checked_file(path, record):
    data = path.read_bytes()
    if len(data) != record["bytes"] or sha(data) != record["sha256"]:
        raise ValueError(f"frozen file mismatch: {path.name}")
    return data


def load_baseline(path):
    path = path.resolve()
    sys.path.insert(0, str(path))
    spec = importlib.util.spec_from_file_location("allocated_id_peer_baseline", path / "peer_round.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def timed_call(call):
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    result = call()
    return result, {"wall_ns": time.perf_counter_ns() - wall,
                    "cpu_ns": time.process_time_ns() - cpu}


def check_actual(peer, common, pin, packet_bytes, label, output):
    packet = json.loads(packet_bytes)
    before = peer.validate_packet(common, packet)
    compact, encode_time = timed_call(
        lambda: encode_allocated_ids_v1(peer, common, pin, packet_bytes))
    restored, decode_time = timed_call(
        lambda: decode_allocated_ids_v1(peer, common, pin, compact))
    if restored != packet_bytes:
        raise AssertionError("complete canonical packet bytes changed")
    after = peer.validate_packet(common, json.loads(restored))
    if after != before:
        raise AssertionError("original validator output changed")
    if encode_allocated_ids_v1(peer, common, pin, packet_bytes) != compact:
        raise AssertionError("codec is nondeterministic")
    compact_path = output / f"{label}.compact.json"
    with compact_path.open("xb") as stream:
        stream.write(compact)
    saved = len(packet_bytes) - len(compact)
    ratio = Fraction(len(compact), len(packet_bytes))
    saved_ratio = Fraction(saved, len(packet_bytes))
    return {
        "role": before[0], "actual_input_sha256": sha(packet_bytes),
        "full_packet_bytes": len(packet_bytes), "compact_bytes": len(compact),
        "compact_sha256": sha(compact), "bytes_removed": saved,
        "compact_over_full_exact": str(ratio), "fraction_removed_exact": str(saved_ratio),
        "sample_count": len(packet["body"]["sample_ids"]),
        "ids_array_json_bytes": len(peer.canonical(packet["body"]["sample_ids"])),
        "roundtrip_complete_bytes_equal": True,
        "original_validator_role_and_all_moments_equal": True,
        "deterministic_compact_bytes": True,
        "encode_once": encode_time, "decode_once": decode_time,
    }, compact


def fixed_controls(peer, common, pin, packet_bytes, compact_bytes):
    packet = json.loads(packet_bytes)
    compact = json.loads(compact_bytes)
    results = {}

    def reject(name, call):
        try:
            call()
        except ValueError as error:
            results[name] = {"rejected": True, "reason": str(error)}
        else:
            raise AssertionError(f"control accepted: {name}")

    outside = copy.deepcopy(packet)
    outside["body"]["sample_ids"][0] = "f" * 64
    outside["body_sha256"] = peer.digest(outside["body"])
    reject("nonallocated_id_rehashed", lambda: encode_allocated_ids_v1(
        peer, common, pin, peer.canonical(outside)))
    bad_body_hash = copy.deepcopy(packet)
    bad_body_hash["body_sha256"] = "0" * 64
    reject("invalid_original_body_digest", lambda: encode_allocated_ids_v1(
        peer, common, pin, peer.canonical(bad_body_hash)))
    reject("noncanonical_full_bytes", lambda: encode_allocated_ids_v1(
        peer, common, pin, packet_bytes + b"\n"))
    reject("noncanonical_compact_bytes", lambda: decode_allocated_ids_v1(
        peer, common, pin, compact_bytes + b"\n"))
    ambiguous = copy.deepcopy(compact)
    ambiguous["body"]["sample_ids"] = packet["body"]["sample_ids"]
    reject("explicit_ids_in_compact_body", lambda: decode_allocated_ids_v1(
        peer, common, pin, peer.canonical(ambiguous)))
    changed = copy.deepcopy(compact)
    entry = Fraction(changed["body"]["gram"][0][0]) + 1
    changed["body"]["gram"][0][0] = f"{entry.numerator}/{entry.denominator}"
    reject("altered_gram_unchanged_original_digest", lambda: decode_allocated_ids_v1(
        peer, common, pin, peer.canonical(changed)))
    changed_digest = copy.deepcopy(compact)
    changed_digest["original_packet_sha256"] = "0" * 64
    reject("wrong_original_packet_digest", lambda: decode_allocated_ids_v1(
        peer, common, pin, peer.canonical(changed_digest)))
    changed_common = copy.deepcopy(common)
    changed_common["epoch"] += "-another-allocation"
    reject("different_trusted_epoch", lambda: decode_allocated_ids_v1(
        peer, changed_common, peer.digest(changed_common), compact_bytes))
    reject("wrong_external_common_pin", lambda: decode_allocated_ids_v1(
        peer, common, "0" * 64, compact_bytes))
    if len(results) != 9:
        raise AssertionError("frozen refusal count")

    forged = copy.deepcopy(packet)
    forged["body"]["gram"][0][0] = f"{entry.numerator}/{entry.denominator}"
    forged["body_sha256"] = peer.digest(forged["body"])
    forged_bytes = peer.canonical(forged)
    original_moments = peer.validate_packet(common, packet)
    forged_moments = peer.validate_packet(common, forged)
    forged_compact = encode_allocated_ids_v1(peer, common, pin, forged_bytes)
    forged_restored = decode_allocated_ids_v1(peer, common, pin, forged_compact)
    if forged_restored != forged_bytes or forged_moments == original_moments:
        raise AssertionError("semantic-forgery counterexample did not survive")
    return {
        "refusals": results, "refusal_count": len(results),
        "semantic_forgery": {
            "original_validator_accepted": True, "codec_roundtrip_accepted": True,
            "complete_forged_bytes_preserved": True, "canonical_moments_changed": True,
            "forged_full_sha256": sha(forged_bytes),
            "meaning": "content binding preserves, but does not strengthen, original statistical truth assumptions",
        },
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline-dir", type=Path,
                        default=Path(__file__).resolve().parent.parent / "peer_round")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--additional-packet", type=Path)
    parser.add_argument("--additional-manifest", type=Path)
    args = parser.parse_args()
    if bool(args.additional_packet) != bool(args.additional_manifest):
        raise ValueError("additional actual packet needs its prior input manifest")
    root = Path(__file__).resolve().parent
    manifest_bytes = (root / "source_manifest.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    for name, record in manifest["frozen_files"].items():
        checked_file(root / name, record)
    for name, record in manifest["baseline_files"].items():
        checked_file(args.baseline_dir / name, record)
    common_bytes = (root / "inputs" / "common.json").read_bytes()
    common = json.loads(common_bytes)
    pin = manifest["trusted_common_sha256"]
    peer = load_baseline(args.baseline_dir)
    if common_bytes != peer.canonical(common) or peer.digest(common) != pin:
        raise ValueError("frozen canonical common mismatch")
    peer.check_common(common)
    packet_bytes = (root / "inputs" / "rog_packet.json").read_bytes()
    if json.loads(packet_bytes)["body"]["role"] != "rog":
        raise ValueError("frozen actual input is not ROG")
    args.output_dir.mkdir(parents=True, exist_ok=False)
    begin, cpu = time.perf_counter_ns(), time.process_time_ns()
    actual, compact = check_actual(peer, common, pin, packet_bytes, "rog", args.output_dir)
    result = {
        "protocol": "allocated-id-codec-v1", "source_manifest_sha256": sha(manifest_bytes),
        "trusted_common_sha256": pin, "actual_packets": [actual],
        "controls": fixed_controls(peer, common, pin, packet_bytes, compact),
        "timing_scope": "single full function call, includes source hashing and original validation; excludes imports, input read and output write",
        "claim_scope": "lossless canonical transport for preallocated IDs only; no statistical honesty, privacy or total training speed claim",
    }
    if args.additional_packet:
        extra_manifest_bytes = args.additional_manifest.read_bytes()
        extra_manifest = json.loads(extra_manifest_bytes)
        extra = checked_file(args.additional_packet, extra_manifest)
        if extra_manifest["role"] != "colab" or json.loads(extra)["body"]["role"] != "colab":
            raise ValueError("optional actual input must be Colab role")
        extra_result, _ = check_actual(peer, common, pin, extra, "colab", args.output_dir)
        extra_result["additional_input_manifest_sha256"] = sha(extra_manifest_bytes)
        result["actual_packets"].append(extra_result)
    result["execution"] = {
        "python": sys.version, "platform": platform.platform(),
        "qualification_wall_ns_before_result_write": time.perf_counter_ns() - begin,
        "qualification_cpu_ns_before_result_write": time.process_time_ns() - cpu,
    }
    result["passed"] = True
    with (args.output_dir / "results.json").open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps({"passed": True, "actual_roles": [x["role"] for x in result["actual_packets"]],
                      "refusals": result["controls"]["refusal_count"],
                      "bytes": [[x["full_packet_bytes"], x["compact_bytes"]]
                                for x in result["actual_packets"]]}))


if __name__ == "__main__":
    main()
