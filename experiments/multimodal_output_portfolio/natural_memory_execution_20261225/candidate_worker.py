"""One exact candidate, eight complete contexts, no new gradient or proposal."""
import time
from execution_binding import NAMES
from checkpoint_slice import admit


def signature(trees):
    from memory_rollout import tensor_bytes
    return [{"nodes": [{"physical_words": tensor_bytes(node.state.physical).hex(),
                        "policy_words": node.policy_words.hex()} for node in tree.nodes],
             "head_sha256": [output.head_sha256 for output in tree.outputs]}
            for tree in trees]


def run(args, engine, admission, store):
    from memory_inputs import Bank, BANK_SHA
    from memory_restore import restore
    from memory_parameters import snapshot
    from memory_study import panel, soft_panel
    from memory_objective import actual_panel, copy_only_score
    from cohort_seal import admit_training_seal

    name, split = args.candidate, args.split
    if name not in NAMES or split not in ("train", "eval"):
        raise ValueError("One fixed candidate and one complete development split required")
    parent, preparation, descriptor = admit(args.preparation_slice,
        args.preparation_slice_sha256, name, admission)
    if preparation["bank_manifest_sha256"] != BANK_SHA:
        raise ValueError("Original complete bank identity changed")
    store.json("PREPARATION_LINK.json", {"preparation_manifest_sha256": descriptor["preparation_manifest_sha256"],
        "candidate": name, "candidate_parameters": preparation["candidate_parameters"][name],
        "all_candidate_parameters": preparation["candidate_parameters"], "bank_manifest_sha256": BANK_SHA,
        "slice_sha256": args.preparation_slice_sha256,
        "worker_rechecks_only_transported_parent_files": True})
    if split == "eval":
        seal = admit_training_seal(args.training_seal, args.training_seal_sha256,
                                  descriptor["preparation_manifest_sha256"], preparation, admission)
        store.json("SELECTION_BINDING.json", {"training_seal_sha256": args.training_seal_sha256,
            "decision": seal["decision"], "before_any_development_eval_observation": True})
    # Even construction of the eval Bank is after the full fixed selection seal.
    bank = Bank(args.bank_root)
    observed = bank.observations(split)
    parameters = restore(parent, name, preparation["candidate_parameters"][name], engine)
    decoder = "legacy" if name == "legacy_anchor" else "memory"
    started = time.perf_counter()
    actual, trees, targets = panel(store, split+"/"+name, parameters, observed,
                                   lambda: bank.reward_targets(split), decoder)
    timings = {"actual_panel_seconds": time.perf_counter()-started}
    if name in NAMES[:2]:
        store.json("ANCHOR_SIGNATURE.json", {"context_order": [o.index for o in observed],
            "candidate": name, "signature": signature(trees)})
    del trees
    soft = None
    if decoder == "memory":
        store.check_time("fixed soft report")
        started = time.perf_counter()
        _, soft = soft_panel(parameters, observed, targets, store, prefix=split+"/"+name+"/soft_target_free")
        timings["soft_panel_seconds"] = time.perf_counter()-started
        store.json("SOFT.json", soft)
    if name == "legacy_anchor":
        copy_only = actual_panel([copy_only_score(o.memories, t) for o, t in zip(observed, targets)])
        store.json("INPUT_COPY_ONLY.json", copy_only)
        for observation in observed:
            for memory in observation.memories:
                store.write(f"input_copy_only/context_{observation.index:02d}/mode_{memory.mode}.bin", memory.raw)
    after = snapshot(*parameters)[1]["sha256"]
    if after != preparation["candidate_parameters"][name]["sha256"]:
        raise ValueError("The restored candidate changed during read-only evaluation")
    bank.postcheck()
    store.json("INPUT_ACCESS.json", {"reads": bank.reads, "both_splits_are_development": True})
    result = {"completed": True, "phase": "candidate", "split": split, "candidate": name,
        "candidate_parameters": preparation["candidate_parameters"][name],
        "context_order": [o.index for o in observed], "actual_trees": 8,
        "soft_trees": 0 if decoder == "legacy" else 8, "new_gradients": 0, "new_proposals": 0,
        "candidate_words_unchanged": True, "actual": {k: v for k, v in actual.items() if k != "contexts"},
        "soft": soft, "timings": timings, "development_eval_only_report": split == "eval",
        "training_seal_sha256": args.training_seal_sha256 if split == "eval" else None,
        "actual_minus_soft_pooled_ce": None if soft is None else actual["pooled_ce"]-soft["pooled_ce"]}
    store.json("SUMMARY.json", result)
    return result
