"""Export frozen moment NPZ words and continuation identities to HCSNC001.

This exports all supplied candidates without fitting, selection or data access.
Only the separate observed-only synthetic request helper creates probe inputs.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

import numpy as np

from export_qvi_output_model import export as export_model
from export_qvi_output_model import f64_words, probe_request, synthetic_observations
from infer_qvi_policy import load_policy

DEPTHS = (0, 16, 32, 64)
RIDGES = (0.1, 1.0, 10.0)
HEADER_BYTES = 160
POLICY_WORDS = 6232


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def export(model_checkpoint, arm, policy_checkpoint):
    # Python execution and native export admit the same frozen NPZ contract.
    _, admitted_policy_sha = load_policy(policy_checkpoint, model_checkpoint)
    model_blob, model_manifest = export_model(model_checkpoint, arm)
    model_sha = model_manifest["checkpoint_sha256"]
    policy_sha = sha(Path(policy_checkpoint).read_bytes())
    if policy_sha != admitted_policy_sha:
        raise ValueError("policy checkpoint changed after admission")
    with np.load(policy_checkpoint, allow_pickle=False) as data:
        profile = (str(data["schema"].item()), str(data["model_checkpoint_sha256"].item()),
                   tuple(data["depths"].tolist()), float(data["eta"]),
                   float(data["reward_low"]), float(data["reward_high"]),
                   data["budget_cap"].item(), data["maximum_steps"].item())
        if profile != ("hepta.visible-moment-policy.v1", model_sha, DEPTHS, 4., -.0355, 1., 71, 64):
            raise ValueError("policy profile or original model identity differs")
        ridge = float(data["ridge"])
        if ridge not in RIDGES:
            raise ValueError("unregistered frozen ridge candidate")
        blob = b"HCSNC001" + struct.pack(">II", 1, RIDGES.index(ridge))
        blob += bytes.fromhex(sha(model_blob)) + bytes.fromhex(model_sha) + bytes.fromhex(policy_sha)
        blob += struct.pack("<ddd", 4., -.0355, 1.) + struct.pack(">II", 71, 64)
        blob += struct.pack("<d", .0005) + struct.pack(">II", 1, 4)
        assert len(blob) == HEADER_BYTES
        stages, previous = [], None
        for depth in reversed(DEPTHS):
            names = ("Emit",) if depth == 64 else ("Emit", "Continue")
            if tuple(data[f"action_names_d{depth}"].tolist()) != names:
                raise ValueError("action names or order differ from frozen profile")
            target = str(data[f"target_policy_id_d{depth}"].item())
            expected = f"model:{model_sha};depth:{depth};ridge:{ridge};child:{previous or 'terminal-Emit'}"
            if target != expected:
                raise ValueError("backward target-policy identity chain differs")
            encoded = target.encode("utf-8")
            if not 1 <= len(encoded) <= 512:
                raise ValueError("target identity length out of bounds")
            fields, payload = [], b""
            for name, shape in (("center", (415,)), ("scale", (415,)),
                                ("coefficients", (416, len(names)))):
                value = data[f"{name}_d{depth}"]
                if value.shape != shape or (name == "scale" and np.any(value <= 0)):
                    raise ValueError(f"invalid stage {depth} {name}")
                raw = f64_words(value)
                fields.append({"name": name, "shape": shape, "bytes": len(raw),
                               "f64le_sha256": sha(raw)})
                payload += raw
            previous = sha(encoded + payload)
            stage_blob = struct.pack(">III", depth, len(names), len(encoded)) + encoded + payload
            stages.append((stage_blob, {"depth": depth, "action_names": names,
                "target_policy_id": target, "critic_sha256": previous, "fields": fields}))
    stage_records = []
    for stage_blob, record in reversed(stages):
        record["offset"] = len(blob)
        record["bytes"] = len(stage_blob)
        blob += stage_blob
        stage_records.append(record)
    assert sum(field["bytes"] for record in stage_records for field in record["fields"]) == POLICY_WORDS * 8
    assert len(blob) <= 65536
    manifest = {"schema": "hepta.hcsn.qvi.moment-export.v1", "arm": arm,
        "model_sha256": sha(model_blob), "model_checkpoint_sha256": model_sha,
        "policy_checkpoint_sha256": policy_sha, "policy_sha256": sha(blob),
        "policy_bytes": len(blob), "f64_words": POLICY_WORDS, "ridge": ridge,
        "stages": stage_records, "all_original_f64_words_preserved": True,
        "authority": "deny_all", "selection_or_effect_claim": None,
        "cost_profile": {"budget": 71, "controller_per_visit": 1, "emit": 2,
                         "continue": [16, 16, 32], "reserve_after_continue": 3,
                         "unit_price": .0005, "moment_targets_include_all_path_costs": True}}
    return model_blob, blob, manifest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-checkpoint", type=Path, required=True)
    parser.add_argument("--arm", choices=("fixed", "conditioned"), required=True)
    parser.add_argument("--policy-checkpoint", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    model_blob, policy_blob, manifest = export(args.model_checkpoint, args.arm, args.policy_checkpoint)
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "model.hcsno").write_bytes(model_blob)
    (args.output / "policy.hcsnc").write_bytes(policy_blob)
    (args.output / "requests").mkdir()
    requests = []
    for index, pixels in enumerate(synthetic_observations()):
        name = f"case{index:02d}.hcsni"
        raw = probe_request(pixels, 0, .37)
        (args.output / "requests" / name).write_bytes(raw)
        requests.append({"name": name, "bytes": len(raw), "sha256": sha(raw)})
    manifest["synthetic_requests"] = requests
    manifest["qualification_inputs"] = "four synthetic observed-only rows; no dataset targets"
    manifest["source_sha256"] = {name: sha(Path(__file__).with_name(name).read_bytes())
                              for name in ("export_qvi_moment_policy.py", "export_qvi_output_model.py")}
    (args.output / "EXPORT_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({"policy_sha256": manifest["policy_sha256"], "requests": len(requests)}))


if __name__ == "__main__":
    main()
