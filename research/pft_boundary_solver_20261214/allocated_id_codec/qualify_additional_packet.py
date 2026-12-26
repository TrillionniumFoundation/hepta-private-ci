"""Thin readback adapter: qualify only the newly collected actual Colab packet.

The original frozen codec/check_actual implementation is reused unchanged.
Do not repeat the first ROG case or its nine already recorded controls.
"""
import argparse
import json
from pathlib import Path
import platform
import sys

from qualify_codec import checked_file, check_actual, load_baseline, sha


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline-dir", type=Path,
                        default=Path(__file__).resolve().parent.parent / "peer_round")
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    supplement_bytes = (root / "additional_source_manifest.json").read_bytes()
    supplement = json.loads(supplement_bytes)
    for name, record in supplement["frozen_files"].items():
        checked_file(root / name, record)
    original_bytes = (root / "source_manifest.json").read_bytes()
    original = json.loads(original_bytes)
    for name, record in original["frozen_files"].items():
        checked_file(root / name, record)
    for name, record in original["baseline_files"].items():
        checked_file(args.baseline_dir / name, record)
    extra_bytes = (root / "additional_colab_input_manifest.json").read_bytes()
    extra = json.loads(extra_bytes)
    packet = checked_file(root / "inputs/colab_packet.json", extra)
    if extra["role"] != "colab" or json.loads(packet)["body"]["role"] != "colab":
        raise ValueError("new actual input must be Colab")
    peer = load_baseline(args.baseline_dir)
    common = json.loads((root / "inputs/common.json").read_bytes())
    args.output_dir.mkdir(parents=True, exist_ok=False)
    actual, _ = check_actual(peer, common, original["trusted_common_sha256"],
                             packet, "colab", args.output_dir)
    result = {
        "protocol": "allocated-id-codec-v1",
        "passed": True,
        "actual_packets": [actual],
        "original_source_manifest_sha256": sha(original_bytes),
        "additional_source_manifest_sha256": sha(supplement_bytes),
        "additional_input_manifest_sha256": sha(extra_bytes),
        "previous_rog_and_refusal_controls_repeated": False,
        "scope": "actual Colab packet only; original frozen codec and check_actual unchanged; no cloud codec execution",
        "timing_scope": "single full function calls, includes source hashing and original validation; excludes imports, input read and output write",
        "execution": {"python": sys.version, "platform": platform.platform()},
    }
    with (args.output_dir / "results.json").open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps({"passed": True, "role": actual["role"],
                      "bytes": [actual["full_packet_bytes"], actual["compact_bytes"]]}))


if __name__ == "__main__":
    main()
