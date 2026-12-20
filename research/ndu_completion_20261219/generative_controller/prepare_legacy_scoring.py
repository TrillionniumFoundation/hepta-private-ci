"""Open historical references only after a complete policy decision identity exists."""
import argparse
import hashlib
import json
from pathlib import Path


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def main(bank, arms, decisions, marker, out):
    raw = decisions.read_bytes()
    fixed = json.loads(marker.read_text())
    assert digest(raw) == fixed["decisions_sha256"]
    assert fixed["reference_targets_read"] is False
    assert fixed["packet_count"] == 16 and fixed["policy_count"] == 11
    assert not out.exists()
    # The first target open occurs below, after validating the existing marker.
    manifest_raw = (bank / "BANK_MANIFEST.json").read_bytes()
    bank_manifest = json.loads(manifest_raw)
    targets, identities = [], []
    for index, packet in enumerate(bank_manifest["packets"]):
        entry = packet["targets"][0]
        target = (bank / entry["name"]).read_bytes()
        assert len(target) == entry["bytes"] and digest(target) == entry["sha256"]
        targets.append({"packet_index": index, "target_text": target.decode("ascii")})
        identities.append(entry)
    numeric = {}
    arm_identities = []
    for path in sorted(arms.glob("*.json")):
        if path.name.endswith(".fit.json"):
            continue
        content = path.read_bytes()
        arm = json.loads(content)
        rows = {}
        for split in ("eval", "train"):
            score = arm["scores"][split]
            for index, qualities in zip(score["packet_indices"], score["quality_by_packet"], strict=True):
                rows[str(index)] = [f"{n}/{d}" for n, d in qualities[1:]]
        assert set(rows) == {str(i) for i in range(16)}
        numeric[arm["arm"]] = rows
        arm_identities.append({"name": path.name, "bytes": len(content), "sha256": digest(content)})
    assert len(numeric) == 15
    out.mkdir(parents=True)
    files = {"TARGETS.json": {"packets": targets}, "NUMERIC_QUALITIES.json": {"arms": numeric},
             "SOURCE_BINDING.json": {"decisions_sha256": digest(raw),
              "marker_sha256": digest(marker.read_bytes()),
              "bank_manifest_sha256": digest(manifest_raw), "target_identities": identities,
              "numeric_arm_identities": arm_identities,
              "cohort": "historical development bank, previously studied",
              "actor_received_reference_targets": False}}
    for name, value in files.items():
        (out / name).write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")
    print(json.dumps({"references": len(targets), "numeric_arms": len(numeric),
                      "decisions_sha256": digest(raw), "out": str(out)}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("bank", "arms", "decisions", "marker", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    main(args.bank, args.arms, args.decisions, args.marker, args.out)
