"""Independent stdlib-only readback of the frozen zero-residual qualification."""

import argparse
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import struct
import time
import traceback


def need(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def parse(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            need(key not in result, "unique JSON object keys")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def words(value):
    raw = bytes.fromhex(value)
    need(len(raw) % 4 == 0, "whole F32 words")
    numbers = struct.unpack("<" + "f" * (len(raw) // 4), raw)
    need(all(math.isfinite(x) for x in numbers), "finite F32 words")
    return numbers


def integer_counts(value):
    values = [Fraction.from_float(x) for x in words(value)]
    need(len(values) == 5 and all(x > 0 for x in values), "complete positive five-menu policy")
    quotas = [11 * x / sum(values) for x in values]
    floors = [q.numerator // q.denominator for q in quotas]
    order = sorted(range(5), key=lambda i: (-(quotas[i] - floors[i]), i))
    counts = [1 + x for x in floors]
    for index in order[:11 - sum(floors)]:
        counts[index] += 1
    return counts


def projected(record):
    value = dict(record)
    need(value["source_record_schema"] == "neural-media-actual-tree-text-memory-public-feedback-v1"
         and value.pop("actor_route") == "last-public-output-feedback-residual-v1"
         and value["markov_state"] == "persistent encoder c, public h and latest emitted-output feedback; actor reads h and public frame",
         "new explicit actor metadata")
    value["source_record_schema"] = "neural-media-actual-tree-text-initial-memory-v1"
    value["markov_state"] = "persistent encoder c plus current public h; actor uses original h only"
    return without_bundle_path(value)


def without_bundle_path(record):
    value = dict(record)
    value["payload_storage"] = dict(record["payload_storage"])
    value["payload_storage"]["bundle"] = {
        key: val for key, val in record["payload_storage"]["bundle"].items() if key != "name"}
    return value


def source_feedback(record, index):
    branch = record["first_branches"][index - 1]
    action = branch["first_action"]
    leaf = record["leaves"][branch["stop_leaf"]]
    payload = record["payloads"][leaf["payload_ids"][action]]
    numbers = struct.unpack("<16d", bytes.fromhex(payload["feedback_f64_hex"]))
    raw = struct.pack("<16f", *numbers)
    features = struct.pack("<4f", *(int(j == action) for j in range(4))) + raw
    return action, raw.hex(), features.hex()


def audit(args, report):
    root, assets = Path(args.originals), Path(args.assets)
    plan = parse((root / "deployment_plan.original.json").read_bytes())
    need(plan["science_git"] == args.frozen_commit, "externally fixed scientific Git declaration")
    contract = parse((root / "science/INPUT_CONTRACT.json").read_bytes())
    source_contract = parse((root / "science/SOURCE_INPUT_CONTRACT.json").read_bytes())
    report["source_files_checked"] = 0
    for name, pin in plan["source_files"].items():
        raw = (root / "science" / name).read_bytes()
        need(len(raw) == pin["bytes"] and digest(raw) == pin["sha256"], "all frozen science sources")
        report["source_files_checked"] += 1
    for name, pin in source_contract["assets"].items():
        raw = (assets / name).read_bytes()
        need(len(raw) == pin["bytes"] and digest(raw) == pin["sha256"], "all 212 original input assets")
    report["input_assets_checked"] = len(source_contract["assets"])
    out = root / "run_01"
    result = parse((out / "RESULT.json").read_bytes())
    manifest = parse((out / "ARTIFACT_MANIFEST.json").read_bytes())
    actual_names = {str(p.relative_to(out)) for p in out.rglob("*") if p.is_file()}
    need(actual_names == set(manifest["files"]) | {"ARTIFACT_MANIFEST.json"}, "complete scientific file coverage")
    for name, pin in manifest["files"].items():
        raw = (out / name).read_bytes()
        need(len(raw) == pin["bytes"] and digest(raw) == pin["sha256"], "all original scientific file bytes")
    report.update(scientific_files_checked=len(actual_names), scientific_decision=result["decision"],
                  scientific_complete=result["complete"])
    need(result["complete"] is True and result["decision"] == "ZERO_INIT_QUALIFIED", "complete zero qualification")
    need((out / "qualified_zero_residual.f32le").read_bytes() == bytes(400), "zero residual original")
    all_frames = parse((out / "public_frames.json").read_bytes())
    train_frames = parse((out / "zero_train/public_actor_frames.json").read_bytes())["rows"]
    dev_frames = parse((out / "zero_dev/public_actor_frames.json").read_bytes())["rows"]
    need(all_frames["actual_policy_calls"] == 148 and len(train_frames) == len(dev_frames) == 72
         and all_frames["rows"][:72] == train_frames and all_frames["rows"][76:] == dev_frames,
         "full recorded forward order and exact count")
    training, exact_nodes, payload_count = [], 0, 0
    for label, frames in (("train", train_frames), ("dev", dev_frames)):
        for i in range(8):
            new = parse((out / f"zero_{label}/tree_{i:02d}.json").read_bytes())
            old = parse((assets / f"{label}/current/tree_{i:02d}.json").read_bytes())
            need(projected(new) == without_bundle_path(old), "all tree fields after explicit metadata projection")
            raw = (out / f"zero_{label}/tree_{i:02d}.payloads.bin").read_bytes()
            need(raw == (assets / f"{label}/current/tree_{i:02d}.payloads.bin").read_bytes(), "all payload bundle bytes")
            for payload, offset in zip(new["payloads"], new["payload_storage"]["offsets"], strict=True):
                body = raw[offset:offset + payload["bytes"]]
                need(len(body) == payload["bytes"] and digest(body) == payload["sha256"], "each output payload original")
                payload_count += 1
            counts = []
            for j, node in enumerate(new["policy_nodes"]):
                frame = frames[9 * i + j]
                need(frame["state_f32_hex"] == node["state_f32_hex"]
                     and frame["policy_f32_hex"] == node["policy_f32_hex"], "frame/state/policy original words")
                count = integer_counts(node["policy_f32_hex"])
                need(count == node["integer_counts"], "independent exact Fraction Hamilton allocation")
                counts.append(count)
                if j == 0:
                    need(frame["kind"] == "root_legacy_route" and frame["last_action"] is None, "original root route")
                else:
                    action, feedback, features = source_feedback(old, j)
                    need(frame["last_action"] == action and frame["feedback_f32_hex"] == feedback
                         and frame["features_f32_hex"] == features
                         and all(x == 0 for x in words(frame["residual_f32_hex"])), "actual F32 public feature consumption")
                exact_nodes += 1
            for leaf in new["leaves"]:
                path = leaf["path"]
                if path == ["STOP"]:
                    mass = 64 * counts[0][4]
                else:
                    action, innovation = path[:2]
                    child = 1 + 2 * action + int(innovation == 1)
                    mass = counts[0][action] * counts[child][4 if path[2] == "STOP" else path[2]]
                    mass *= 2 if path[2] == "STOP" else 1
                need(mass == leaf["count"], "independent path-to-integer-law equality")
            if label == "train":
                training.append(new)
        for name in ("interval_input.json", "interval.json", "content.json"):
            need((out / f"zero_{label}" / name).read_bytes()
                 == (assets / f"{label}/current" / name).read_bytes(), "original law, strict CE and content bytes")
    report.update(complete_trees_checked=16, exact_probability_nodes_checked=exact_nodes,
                  payload_originals_checked=payload_count)
    floors = parse((assets / "train/floors.json").read_bytes())
    rows = []
    for tree, fixed in zip(training, floors["rows"], strict=True):
        need(tree["video_id"] == fixed["video_id"], "same context floor")
        for m in range(4):
            quality = sum(Fraction(leaf["count"], 1024) * Fraction(*map(int,
                tree["payloads"][leaf["payload_ids"][m]]["quality"])) for leaf in tree["leaves"])
            threshold = Fraction(*map(int, fixed["policy_law_quality_floor"][m]))
            need(quality >= threshold, "all original floors unchanged")
            rows.append({"video_id": tree["video_id"], "modality": m,
                         "slack": [str((quality-threshold).numerator), str((quality-threshold).denominator)]})
    report["independent_original_floor_rows"] = rows
    probes = parse((out / "gradient_probes.json").read_bytes())
    gradients = []
    for j, row in enumerate(probes["rows"]):
        node_index = (1, 3, 5, 7)[j]
        frame = all_frames["rows"][72 + j]
        need(row["node_index"] == node_index and row["video_id"] == contract["training_ids"][0]
             and row["last_action"] == j and row["features_f32_hex"] == frame["features_f32_hex"]
             and row["policy_f32_hex"] == frame["policy_f32_hex"]
             == training[0]["policy_nodes"][node_index]["policy_f32_hex"],
             "four predeclared training-only gradient inputs and baseline output words")
        raw = (out / row["gradient_original"]["name"]).read_bytes()
        need(raw.hex() == row["gradient_f32_hex"] and len(raw) == 400, "all actual gradient F32 originals")
        gradient, p, features, nonlinear = map(words, (
            raw.hex(), frame["policy_f32_hex"], frame["features_f32_hex"], frame["tanh_f32_hex"]))
        analytic = [p[0] * (int(r == 0)-p[r]) * 1.5 * (1-nonlinear[r]**2) * features[k]
                    for r in range(5) for k in range(20)]
        error = max(abs(a-b) for a, b in zip(gradient, analytic, strict=True))
        maximum = max(map(abs, gradient))
        need(maximum > contract["gradient_required_max_abs"]
             and error <= contract["gradient_absolute_tolerance"], "independent F64 analytic check of actual F32 backward")
        gradients.append({"node_index": node_index, "gradient_max_abs": maximum,
                          "independent_F64_formula_max_abs_error": error})
    need(len(gradients) == 4, "all four actual backward probes")
    report["independent_continuous_gradient_checks"] = gradients
    old_inputs, refined_inputs, public_histories, forward, backward = set(), set(), set(), {}, {}
    for i, tree in enumerate(training):
        for j, node in enumerate(tree["policy_nodes"]):
            frame = train_frames[9*i+j]
            remaining = node["remaining_refines"]
            x = node["state_f32_hex"] + struct.pack("<6f", remaining/2, (2-remaining)/2, 1, 1, 1, 1).hex()
            refined = (x, frame.get("features_f32_hex", bytes(80).hex()))
            public = node["public_history_sha256"]
            old_inputs.add(x)
            refined_inputs.add(refined)
            public_histories.add(public)
            need(forward.setdefault(refined, public) == public
                 and backward.setdefault(public, refined) == refined, "same fixed-domain public-history partition")
    need((len(old_inputs), len(refined_inputs), len(public_histories)) == (40, 64, 64), "actual F32 feature refinement")
    report.update(actual_train_input_classes=40, actual_train_refined_classes=64,
                  actual_train_public_history_classes=64, universal_Markov_sufficiency_claimed=False,
                  shared_parameter_realizability_claimed=False, Hamilton_gradient_claimed=False,
                  zero_component_only=True, parameter_updates=0, independent_complete=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--originals", required=True)
    parser.add_argument("--assets", required=True)
    parser.add_argument("--frozen-commit", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    started = time.monotonic()
    report = {"schema": "hepta.public-feedback-zero.independent-original-audit.v1",
              "independent_complete": False, "new_model_forward_calls": 0, "new_backward_calls": 0,
              "scientific_source_imports": 0, "audit_is_read_only_for_originals": True}
    code = 1
    try:
        audit(args, report)
        code = 0
    except BaseException as error:
        report["error"] = {"type": type(error).__name__, "message": str(error),
                           "traceback": traceback.format_exc(limit=12)}
    report.update(exit_code=code, audit_wall_seconds=time.monotonic()-started)
    with Path(args.output).open("x") as stream:
        json.dump(report, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"exit_code": code, "independent_complete": report["independent_complete"]}))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
