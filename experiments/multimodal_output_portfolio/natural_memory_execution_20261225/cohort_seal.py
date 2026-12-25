"""Collect every retained candidate; select once on train and only report eval.

This module hashes opaque originals and reads numerical receipts. It does not
import a model, decode private media, recalculate gradients or regenerate trees.
"""
import argparse
import json
from pathlib import Path
from execution_binding import (BINDINGS, NAMES, checked_json, complete_stage, identity,
                               install_core, same_bindings, verify_execution)


def check_original_trees(root, manifest, split, candidate, order, parameter_identity):
    """Check complete retained law records without decoding any output payload."""
    for context in order:
        prefix = f"{split}/{candidate}/context_{context:02d}"
        required = {prefix+"/TREE.json", prefix+"/SCORE.json", prefix+"/GENERATION_TIMING.json"}
        if not required <= set(manifest["files"]):
            raise ValueError("Every context needs its complete original tree and score")
        tree = json.loads((root/(prefix+"/TREE.json")).read_bytes())
        if (tree["representation"] != "actual-count16"
                or tree["decoder"] != ("legacy" if candidate == "legacy_anchor" else "memory")
                or tree["model_parameter_sha256"] != parameter_identity["sha256"]
                or (len(tree["nodes"]), len(tree["payloads"]), len(tree["leaves"]), len(tree["continuations"])) != (9, 76, 73, 8)):
            raise ValueError("The complete original four-output control law differs")
        for index, payload in enumerate(tree["payloads"]):
            expected_name = prefix+f"/payload_{index:03d}.bin"
            if (payload["file"] != expected_name or payload["mode"] not in (0, 1, 2, 3)
                    or manifest["files"].get(expected_name) != {key: payload[key] for key in ("bytes", "sha256")}):
                raise ValueError("An original payload is omitted or differs from the tree record")
        if any(type(leaf["count"]) is not int or leaf["count"] <= 0 for leaf in tree["leaves"]):
            raise ValueError("Positive original integer law counts required")
        if sum(leaf["count"] for leaf in tree["leaves"]) != 1024:
            raise ValueError("The complete original law is not normalized")
        for leaf in tree["leaves"]:
            cache = leaf["cache"]
            if (len(cache) != 4 or any(type(index) is not int or not 0 <= index < 76 for index in cache)
                    or [tree["payloads"][index]["mode"] for index in cache] != [0, 1, 2, 3]):
                raise ValueError("Every terminal must retain four actual payloads")
        if candidate != "legacy_anchor":
            soft_name = f"{split}/{candidate}/soft_target_free/context_{context:02d}.json"
            if soft_name not in manifest["files"]:
                raise ValueError("Every declared soft report needs its original target-free receipt")


def collect(task_map, split):
    if set(task_map) != set(NAMES) or split not in ("train", "eval"):
        raise ValueError("The full fixed eight-candidate cohort is required")
    panels, records, summaries, signatures = {}, {}, {}, {}
    binding, link, copy_only, selection_sha = None, None, None, None
    for name in NAMES:
        task = task_map[name]
        root, manifest, admission, completed = complete_stage(task["root"], task["manifest_sha256"])
        if binding is None:
            binding = {key: admission[key] for key in BINDINGS}
        same_bindings(binding, admission)
        order = list(range(8, 16)) if split == "train" else list(range(8))
        if (admission.get("phase") != "candidate" or completed.get("phase") != "candidate" or completed.get("split") != split
                or completed.get("candidate") != name or completed.get("context_order") != order
                or completed.get("actual_trees") != 8
                or completed.get("soft_trees") != (0 if name == "legacy_anchor" else 8)
                or completed.get("new_gradients") != 0 or completed.get("new_proposals") != 0
                or completed.get("candidate_words_unchanged") is not True):
            raise ValueError("One complete unchanged eight-context candidate task required")
        required = {"PREPARATION_LINK.json", "SUMMARY.json", f"{split}/{name}/PANEL.json"}
        if not required <= set(manifest["files"]):
            raise ValueError("All candidate linkage and score originals must be retained")
        if json.loads((root/"SUMMARY.json").read_bytes()) != completed:
            raise ValueError("Candidate summary and completion disagree")
        current = json.loads((root/"PREPARATION_LINK.json").read_bytes())
        common = {key: current[key] for key in ("preparation_manifest_sha256",
                  "all_candidate_parameters", "bank_manifest_sha256")}
        if link is None:
            link = common
        if (common != link or set(common["all_candidate_parameters"]) != set(NAMES)
                or current["candidate"] != name
                or current["candidate_parameters"] != common["all_candidate_parameters"][name]
                or completed["candidate_parameters"] != current["candidate_parameters"]):
            raise ValueError("The complete cohort must use the same prepared model words")
        panel_name = f"{split}/{name}/PANEL.json"
        panel = json.loads((root/panel_name).read_bytes())
        if ([row["context_index"] for row in panel["contexts"]] != order
                or any(row["actual_mass_exact"] != ["1", "1"]
                       or row["all_four_payloads_per_leaf"] is not True for row in panel["contexts"])):
            raise ValueError("Complete context law and four-payload scoring required")
        aggregate = {key: value for key, value in panel.items() if key != "contexts"}
        if aggregate != completed["actual"]:
            raise ValueError("Aggregate score changed between original records")
        check_original_trees(root, manifest, split, name, order, completed["candidate_parameters"])
        panels[name], summaries[name] = aggregate, completed
        records[name] = {"manifest_sha256": task["manifest_sha256"],
                        "panel": manifest["files"][panel_name], "original_files_verified": len(manifest["files"])}
        if name in NAMES[:2]:
            if "ANCHOR_SIGNATURE.json" not in manifest["files"]:
                raise ValueError("Retained no-update anchor signatures required")
            signatures[name] = json.loads((root/"ANCHOR_SIGNATURE.json").read_bytes())
        if name == "legacy_anchor":
            if "INPUT_COPY_ONLY.json" not in manifest["files"]:
                raise ValueError("The separate genuinely charged copy-only reference is missing")
            copy_only = json.loads((root/"INPUT_COPY_ONLY.json").read_bytes())
            if (len(copy_only["contexts"]) != 8
                    or any(row["payloads"] != 4 or row["actors"] != 0 or row["carry_calls"] != 0
                           for row in copy_only["contexts"])
                    or any(f"input_copy_only/context_{context:02d}/mode_{mode}.bin" not in manifest["files"]
                           for context in order for mode in range(4))):
                raise ValueError("The complete independently charged copy-only reference is missing")
        if split == "eval":
            current_sha = completed["training_seal_sha256"]
            if selection_sha is None:
                selection_sha = current_sha
            if current_sha != selection_sha or not current_sha:
                raise ValueError("All eval tasks must bind one prior training seal")
    first, second = signatures[NAMES[0]], signatures[NAMES[1]]
    if first["context_order"] != second["context_order"] or first["signature"] != second["signature"]:
        raise ValueError("Same-anchor zero-projection physical/actor/head words differ")
    return {"admission_bindings": binding, **link, "panels": panels, "records": records,
            "summaries": summaries, "copy_only": copy_only, "training_seal_sha256": selection_sha,
            "same_anchor_nodes_and_heads_equal": True, "split": split}


def training_seal(collected):
    from memory_selection import select
    if collected["split"] != "train":
        raise ValueError("Selection uses only the complete training cohort")
    return {"schema": "natural-memory-eight-candidate-training-seal-v1",
        "completed": True, "candidate_order": list(NAMES), "context_order": list(range(8, 16)),
        "preparation_manifest_sha256": collected["preparation_manifest_sha256"],
        "candidate_parameters": collected["all_candidate_parameters"],
        "bank_manifest_sha256": collected["bank_manifest_sha256"],
        "admission_bindings": collected["admission_bindings"],
        "panels": collected["panels"], "candidate_originals": collected["records"],
        "decision": select(collected["panels"]), "actual_trees": 64, "soft_trees": 56,
        "new_gradients": 0, "new_proposals": 0, "development_eval_access": 0,
        "same_anchor_nodes_and_heads_equal": True,
        "collector_verified_every_original_file": True}


def admit_training_seal(path, digest, preparation_sha256, prepared, admission):
    from memory_selection import select
    seal = checked_json(path, digest)
    if (seal["schema"] != "natural-memory-eight-candidate-training-seal-v1"
            or seal["completed"] is not True or seal["candidate_order"] != list(NAMES)
            or seal["context_order"] != list(range(8, 16))
            or seal["preparation_manifest_sha256"] != preparation_sha256
            or seal["candidate_parameters"] != prepared["candidate_parameters"]
            or seal["bank_manifest_sha256"] != prepared["bank_manifest_sha256"]
            or set(seal["panels"]) != set(NAMES) or set(seal["candidate_originals"]) != set(NAMES)
            or seal["actual_trees"] != 64 or seal["soft_trees"] != 56
            or seal["new_gradients"] != 0 or seal["new_proposals"] != 0
            or seal["development_eval_access"] != 0 or seal["same_anchor_nodes_and_heads_equal"] is not True
            or seal["collector_verified_every_original_file"] is not True):
        raise ValueError("Complete source-bound training seal required before eval observations")
    same_bindings(seal["admission_bindings"], admission)
    # JSON object order is not the scientific candidate order. The collector
    # writes sorted keys, while the unchanged selector intentionally requires
    # the frozen NAMES order. The complete key set was checked above.
    ordered_panels = {name: seal["panels"][name] for name in NAMES}
    if seal["decision"] != select(ordered_panels):
        raise ValueError("Frozen training decision differs from its complete original panel aggregates")
    return seal


def main(args):
    verify_execution(args)
    install_core(args.core_root)
    task_map = checked_json(args.task_map, args.task_map_sha256)
    collected = collect(task_map, args.split)
    if args.split == "train":
        result = training_seal(collected)
    else:
        if not args.training_seal or not args.training_seal_sha256:
            raise ValueError("Eval collection requires the existing explicit training seal")
        prepared = {"candidate_parameters": collected["all_candidate_parameters"],
                    "bank_manifest_sha256": collected["bank_manifest_sha256"]}
        seal = admit_training_seal(args.training_seal, args.training_seal_sha256,
            collected["preparation_manifest_sha256"], prepared, collected["admission_bindings"])
        if collected["training_seal_sha256"] != args.training_seal_sha256:
            raise ValueError("Eval workers used a different training decision")
        result = {"schema": "natural-memory-eight-candidate-eval-report-v1", "completed": True,
            "training_seal_sha256": args.training_seal_sha256, "decision": seal["decision"],
            "candidate_order": list(NAMES), "context_order": list(range(8)),
            "all_candidates_reported_without_reselection": True, **collected}
    output = Path(args.output)
    raw = (json.dumps(result, indent=2, sort_keys=True, allow_nan=False)+"\n").encode()
    with output.open("xb") as stream:
        stream.write(raw)
    return identity(raw)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("core-root", "execution-manifest-sha256", "execution-freeze-commit",
                 "task-map", "task-map-sha256", "output"):
        parser.add_argument("--"+name, required=True)
    parser.add_argument("--split", choices=("train", "eval"), required=True)
    parser.add_argument("--training-seal")
    parser.add_argument("--training-seal-sha256")
    print(json.dumps(main(parser.parse_args()), sort_keys=True))
