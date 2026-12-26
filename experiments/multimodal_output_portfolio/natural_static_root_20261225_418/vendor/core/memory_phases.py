"""Three fixed capacity-bounded phases of the unchanged scientific cohort."""
import hashlib
import json
import time
import torch
from memory_inputs import Bank, BANK_SHA
from memory_parameters import anchor, snapshot, proposal, HEAD_SHA
from memory_restore import admit_stage, restore
from memory_selection import NAMES, select
from memory_study import fixed_gradients, panel, soft_panel, check_anchor_pair
from memory_objective import actual_panel, copy_only_score


def prepare(args, engine, admission, store):
    bank = Bank(args.bank_root)
    parameters = anchor(args.head8, args.head8_layout, engine)
    original = snapshot(*parameters)
    if original[1]["sha256"] != "adf4fb14a59682863da9f2c594b85972fbc59e0ebea61eca83fbfa66b5325afe":
        raise ValueError("Complete original stateful anchor differs")
    store.write("checkpoints/anchor.words", original[0])
    store.json("checkpoints/anchor.json", original[1])
    observed = bank.observations("train")
    gradients, objectives = fixed_gradients(parameters, observed, lambda: bank.reward_targets("train"), store)
    identities = {NAMES[0]: {"bytes": len(original[0]), "sha256": original[1]["sha256"]},
                  NAMES[1]: {"bytes": len(original[0]), "sha256": original[1]["sha256"]}}
    for label, start in (("pooled", 2), ("conditional", 5)):
        for offset, step in enumerate((1/8, 1/32, 1/128)):
            name = NAMES[start+offset]
            store.check_time("independent proposal " + name)
            parameters_after, update = proposal(*parameters, gradients[label], step)
            raw, layout = snapshot(*parameters_after)
            identities[name] = store.write(f"checkpoints/{name}.words", raw)
            store.json(f"checkpoints/{name}.json", {**layout, "update": update})
    if snapshot(*parameters) != original:
        raise ValueError("A proposal changed any of the 22 anchor blocks")
    bank.postcheck()
    result = {"completed": True, "phase": "prepare", "candidate_order": list(NAMES),
              "candidate_parameters": identities, "bank_manifest_sha256": BANK_SHA,
              "head8_sha256": HEAD_SHA, "anchor_unchanged": True, "objectives": objectives,
              "new_gradients": 2, "new_proposals": 6, "actual_trees": 0, "eval_access": 0}
    store.json("INPUT_ACCESS.json", {"reads": bank.reads})
    store.json("PREPARATION.json", result)
    return result


def admitted_preparation(args, engine, admission):
    root, _, complete = admit_stage(args.preparation_root, args.preparation_manifest_sha256,
                                    "prepare", admission)
    prepared = json.loads((root/"PREPARATION.json").read_bytes())
    if (prepared != complete or prepared["candidate_order"] != list(NAMES)
            or tuple(prepared["candidate_parameters"]) != tuple(sorted(NAMES))
            or set(prepared["candidate_parameters"]) != set(NAMES)
            or prepared["bank_manifest_sha256"] != BANK_SHA or prepared["head8_sha256"] != HEAD_SHA
            or prepared["new_gradients"] != 2 or prepared["new_proposals"] != 6
            or not prepared["anchor_unchanged"]):
        raise ValueError("Complete fixed eight-candidate preparation required")
    models = {name: restore(root, name, prepared["candidate_parameters"][name], engine) for name in NAMES}
    return root, prepared, models


def evaluate(args, engine, admission, store, *, split):
    prep_root, prepared, models = admitted_preparation(args, engine, admission)
    source_link = {"preparation_manifest_sha256": args.preparation_manifest_sha256,
                   "candidate_parameters": prepared["candidate_parameters"], "bank_manifest_sha256": BANK_SHA}
    store.json("PREPARATION_LINK.json", source_link)
    if split == "eval":
        training_root, training_manifest, training_complete = admit_stage(args.training_root,
            args.training_manifest_sha256, "train", admission)
        if (json.loads((training_root/"PREPARATION_LINK.json").read_bytes()) != source_link
                or training_complete["candidate_order"] != list(NAMES)
                or training_complete["context_order"] != list(range(8, 16))
                or training_complete["actual_trees"] != 64 or training_complete["new_gradients"] != 0):
            raise ValueError("Complete same-parameter eight-candidate training predecessor")
        selected_bytes = (training_root/"TRAIN_SELECTION.json").read_bytes()
        if (hashlib.sha256(selected_bytes).hexdigest() != args.selection_sha256
                or training_manifest["files"]["TRAIN_SELECTION.json"]["sha256"] != args.selection_sha256):
            raise ValueError("Explicit immutable training-selection seal")
        selected = json.loads(selected_bytes)
        prior_panels = {name: json.loads((training_root/f"train/{name}/PANEL.json").read_bytes()) for name in NAMES}
        if selected["decision"] != select(prior_panels):
            raise ValueError("Stored training selection does not match its complete frozen panels")
        store.json("SELECTION_BINDING.json", {"selection_sha256": args.selection_sha256,
            "training_manifest_sha256": args.training_manifest_sha256, "selection": selected,
            "before_any_development_eval_observation": True})
    bank = Bank(args.bank_root)
    observations = bank.observations(split)
    results, soft_results, timings = {}, {}, {}
    targets, legacy_trees = None, None
    for name in NAMES:
        decoder = "legacy" if name == "legacy_anchor" else "memory"
        start = time.perf_counter()
        target_source = (lambda: bank.reward_targets(split)) if targets is None else targets
        result, trees, targets = panel(store, f"{split}/{name}", models[name], observations, target_source, decoder)
        results[name] = result
        timings[name] = {"actual_seconds": time.perf_counter()-start}
        if name == "legacy_anchor":
            legacy_trees = trees
        elif name == "memory_anchor":
            store.json(split+"/ANCHOR_PAIR.json", check_anchor_pair(legacy_trees, trees))
            del legacy_trees
        if decoder == "memory":
            store.check_time("soft report " + name)
            start = time.perf_counter()
            _, soft_results[name] = soft_panel(models[name], observations, targets, store,
                                               prefix=f"{split}/{name}/soft_target_free")
            timings[name]["soft_seconds"] = time.perf_counter()-start
            store.json(f"{split}/{name}/SOFT.json", soft_results[name])
        store.json(f"{split}/{name}/TIMING.json", timings[name])
    if split == "train":
        selected = {"decision": select(results), **source_link, "all_candidates_complete": True,
                    "context_order": list(range(8, 16)), "eval_access": 0}
        store.json("TRAIN_SELECTION.json", selected)
    copy_result = actual_panel([copy_only_score(o.memories, t) for o, t in zip(observations, targets)])
    store.json(split+"/input_copy_only/PANEL.json", copy_result)
    for observation in observations:
        for memory in observation.memories:
            store.write(f"{split}/input_copy_only/context_{observation.index:02d}/mode_{memory.mode}.bin", memory.raw)
    for name, parameters in models.items():
        if snapshot(*parameters)[1]["sha256"] != prepared["candidate_parameters"][name]["sha256"]:
            raise ValueError("Restored candidate changed during a read-only phase")
    bank.postcheck()
    store.json("INPUT_ACCESS.json", {"reads": bank.reads})
    result = {"completed": True, "phase": split, "candidate_order": list(NAMES),
        "context_order": [o.index for o in observations], "candidate_parameters": prepared["candidate_parameters"],
        "selection": selected, "actual_trees": 64, "soft_trees": 56,
        "new_gradients": 0, "new_proposals": 0, "candidate_words_unchanged": True,
        "actual": {name: {k: v for k, v in record.items() if k != "contexts"} for name, record in results.items()},
        "soft": soft_results, "actual_minus_soft_pooled_ce": {name: results[name]["pooled_ce"]-r["pooled_ce"]
                                                              for name, r in soft_results.items()},
        "copy_only": {k: v for k, v in copy_result.items() if k != "contexts"}, "timings": timings,
        "development_eval_only_report": split == "eval"}
    store.json("SUMMARY.json", result)
    return result
