"""One original Adam trajectory appended to support and frozen constants."""
from dataclasses import asdict, replace


def main():
    global PHASE
    save("PROTOCOL.json", FROZEN)
    save("WSP_FIXED_PATCH.json", WSP_PATCH)
    source_tree()
    budget()
    import numpy as np
    import torch
    from weightcode.baselines.instance_io import load_instance
    from weightcode.baselines.fit import seqgrad as SG, scanrefs as R, runner
    from weightcode.common.identity import params_sha256
    from weightcode.data import scan as S
    from weightcode.evalkit import scanskill as K
    from weightcode.evalkit.patch_check import predict, JointPatchCheckOracle
    from weightcode.examples.fetch import hf_files, checked_files, HF_REVISION, HF_SHA256SUMS_SHA256
    from weightcode.examples.scan import SCAN_RAW_URL
    if not torch.cuda.is_available() or "T4" not in torch.cuda.get_device_name(0):
        raise RuntimeError("requested Colab T4 is absent")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    runtime = {"python": sys.version, "numpy": np.__version__, "torch": torch.__version__,
               "platform": platform.platform(), "device": R.configure_device("cuda"),
               "cuda_version": torch.version.cuda, "cpu_threads": torch.get_num_threads()}
    torch.cuda.reset_peak_memory_stats()
    save("RUNTIME.json", runtime)
    downloads = WORK / "downloads"
    hf_files(["weights/instances/ncc5c260f/"], downloads / "hf")
    instance = load_instance(downloads / "hf/weights/instances/ncc5c260f")
    if (instance.params_sha256 != FROZEN["parent_sha256"]
            or params_sha256(instance.evidence) != FROZEN["experience_sha256"]
            or instance.forward_sha256 != FROZEN["forward_sha256"]
            or HF_REVISION != FROZEN["hf_revision"]
            or HF_SHA256SUMS_SHA256 != FROZEN["hf_manifest_sha256"]):
        raise ValueError("public input identities differ from frozen values")
    if instance.private["split_role"] != "dev" or instance.private["condition"] != "addprim_jump":
        raise ValueError("wrong original instance role or condition")
    base, raw_forward = instance.params, instance.forward
    def forward(params, x):
        budget()
        count_forward("numpy", len(x), False)
        out = raw_forward(params, x)
        count_forward("numpy", len(x), True)
        return out
    instance = replace(instance, forward=forward)
    active = {}
    def before_forward(_model, inputs):
        budget()
        count_forward("torch", len(inputs[0]), False)
    def after_forward(_model, inputs, _output):
        torch.cuda.synchronize()
        count_forward("torch", len(inputs[0]), True)
    original_rebuild = SG.rebuild
    def rebuild(params):
        model = original_rebuild(params)
        model.register_forward_pre_hook(before_forward)
        model.register_forward_hook(after_forward)
        active["model"] = model
        return model
    SG.rebuild = rebuild
    original_backward = torch.Tensor.backward
    def backward(self, *args, **kwargs):
        budget()
        COUNTS["backward_started"] += 1
        progress()
        result = original_backward(self, *args, **kwargs)
        torch.cuda.synchronize()
        COUNTS["backward_completed"] += 1
        progress()
        return result
    torch.Tensor.backward = backward
    PHASE = "evidence_and_parity"
    evidence = runner.load_scan_evidence(instance)
    if evidence.n_rand != 1 or evidence.n_replay != 64 or len(evidence.x) != 65:
        raise ValueError("the experience must be the original one plus 64 rows")
    method = FROZEN["method"]
    fit_set = R.rulegen_fit_set("addprim_jump", "full") if method == "rulegen_grad_full" else None
    x_fit, y_fit, fit_record = R.fit_rows(method, instance, evidence, fit_set)
    if len(x_fit) != FROZEN["fit_rows"]:
        raise ValueError("fit row count differs from original fixed recipe")
    save("FIT_IDENTITY.json", {"fit_record": fit_record,
         "xy_content_sha256": params_sha256({"x": x_fit, "y": y_fit}),
         "x_shape": list(x_fit.shape), "new_labels_from_grammar": fit_set is not None,
         "original_evidence_sha256": evidence.sha256})
    model = SG.rebuild(base)
    parity = R.device_parity(model, base, forward, x_fit, "cuda")
    x_t, y_t = (torch.from_numpy(np.ascontiguousarray(v)).to("cuda") for v in (x_fit, y_fit))
    with torch.no_grad():
        base_loss = float(SG.token_loss(model.to("cuda"), x_t, y_t))
    save("BASE_QUALIFICATION.json", {"parity": parity, "base_training_ce": base_loss,
         "parent_sha256": instance.params_sha256, "task_metadata_unchanged": True,
         "independent_driver": True, "archived_schema": instance.task["schema"]})
    del model
    if method == "same257":
        trainable = sorted(item["name"] for item in WSP_PATCH["changed_tensors"])
        masks = {name: np.zeros(base[name].shape, dtype=bool) for name in trainable}
        for item in WSP_PATCH["changed_tensors"]:
            masks[item["name"]].reshape(-1)[item["indices"]] = True
    else:
        trainable, masks = R.trainable_for(method, base), None
        if method == "seq_grad_new_row":
            masks = {R.EMBEDDING: np.zeros(base[R.EMBEDDING].shape, dtype=bool)}
            masks[R.EMBEDDING][S.TOKEN_ID["jump"]] = True
    permitted = sum(int(masks[k].sum()) if masks is not None and k in masks else base[k].size
                    for k in trainable)
    if permitted != FROZEN["permitted_coordinates"]:
        raise ValueError("frozen trainable coordinate count")
    immediate = {}
    original_step = torch.optim.Adam.step
    def step(self, *args, **kwargs):
        budget()
        COUNTS["optimizer_started"] += 1
        progress()
        result = original_step(self, *args, **kwargs)
        torch.cuda.synchronize()
        COUNTS["optimizer_completed"] += 1
        progress()
        n = COUNTS["optimizer_completed"]
        if n in FROZEN["checkpoints"]:
            child = SG.T.export_seq_params(active["model"])
            immediate[n] = save_child("step" + str(n), base, child, np, params_sha256)
            save("checkpoints/step" + str(n) + ".json", {
                "steps": n, "child": immediate[n], "loss_not_yet_evaluated": True,
                "counts": json.loads(json.dumps(COUNTS)), "wall_seconds": time.monotonic() - START})
        return result
    torch.optim.Adam.step = step
    PHASE = "train"
    training_start = time.monotonic()
    snapshots = SG.adam_checkpoints(base, x_t, y_t, trainable=trainable, lr=FROZEN["lr"],
        checkpoints=tuple(FROZEN["checkpoints"]), seed=0, masks=masks, device="cuda")
    training_seconds = time.monotonic() - training_start
    candidates, children = [], {}
    for index, (steps, child, loss) in enumerate(snapshots):
        R._check_frozen(base, child, trainable, masks)
        for key in base:
            legal = np.zeros(base[key].shape, dtype=bool)
            if key in trainable:
                legal[:] = True if masks is None or key not in masks else masks[key]
            if np.any((child[key].view(np.uint32) != base[key].view(np.uint32)) & ~legal):
                raise ValueError("bitwise change outside frozen support")
        rec = immediate[steps]
        if params_sha256(child) != rec["child_sha256"]:
            raise ValueError("immediate snapshot differs from original returned checkpoint")
        if method in R.LIMITED and rec["changed"] > int(.2 * sum(v.size for v in base.values())):
            raise ValueError("original SCAN limited edit count exceeded")
        delta2 = sum(float(np.square(child[k].astype(np.float64) - base[k]).sum()) for k in base)
        entry = {"patch_id": rec["name"], "steps": steps, "lr": FROZEN["lr"],
                 "grid_index": FROZEN["lr_index"] * 4 + index, "training_ce": loss,
                 "changed_bitwise": rec["changed"], "delta_l2": math.sqrt(delta2),
                 "child_sha256": rec["child_sha256"]}
        candidates.append(entry)
        children[rec["name"]] = child
    generated_pin = save("CANDIDATES_FROZEN.json", {"candidates": candidates,
         "training_seconds": training_seconds, "count": len(candidates),
         "dev_query_count": 0, "permitted_coordinates": permitted,
         "official_routines": True, "exact_child_value_serialization": True})
    PHASE = "construct_check_splits"
    if S.SCAN_COMMIT != FROZEN["scan_commit"]:
        raise ValueError("fixed SCAN raw revision")
    checked_files({p: SCAN_RAW_URL.format(commit=S.SCAN_COMMIT, path=p) for p in S.RAW_SHA256},
                  S.RAW_SHA256, downloads / "scan")
    built = S.build_condition_splits(downloads / "scan", "addprim_jump")
    S.check_disjoint(built)
    split_pins = {}
    for name, arrays in built.private.items():
        digest = params_sha256(arrays)
        if digest != instance.private[K.SPLIT_KEYS[name] + "_content_sha256"]:
            raise ValueError("original split content identity: " + name)
        split_pins[name] = {"rows": len(arrays["x"]), "sha256": digest}
    if params_sha256(built.sealed) != FROZEN["sealed_sha256"] or len(built.sealed["x"]) != 3568:
        raise ValueError("historical test identity")
    save("SPLIT_IDENTITY.json", {"splits": split_pins, "sealed_sha256": FROZEN["sealed_sha256"],
         "candidate_freeze": generated_pin, "no_test_selection": True,
         "builder_constructs_all_splits": True, "test_predictions_before_selection": 0})
    def save_predictions(tag, pred):
        p = EVIDENCE / "predictions" / (tag.replace("/", "_") + ".npz")
        p.parent.mkdir(exist_ok=True)
        with p.open("xb") as f:
            np.savez_compressed(f, predictions=pred)
    class CapturedOracle(JointPatchCheckOracle):
        def _predict_part(self, part, params):
            pred = super()._predict_part(part, params)
            save_predictions(PHASE + "_" + part, pred)
            return pred
    parts = K.check_parts(built.private["V_check"], built.private["old_check"])
    PHASE = "check/base"
    oracle = CapturedOracle(parts["x_new"], parts["y_new"], parts["x_old"], parts["y_old"],
                            forward, base, budget=4, batch_size=FROZEN["evaluation_batch"])
    for candidate in candidates:
        PHASE = "check/" + candidate["patch_id"]
        entry = oracle.query(children[candidate["patch_id"]], candidate["patch_id"])
        save("checks/" + candidate["patch_id"] + ".json", entry)
    chosen = oracle.final()
    selection = {"selected": asdict(chosen), "checks": oracle.log,
                 "method": method, "lr_index": FROZEN["lr_index"], "lr": FROZEN["lr"],
                 "selector": "official choose_final on S_joint, count, query order; include base",
                 "test_used": False, "candidates": candidates}
    selected_pin = save("SELECTION_FROZEN.json", selection)
    selected_child = base if chosen.patch_id is None else children[chosen.patch_id]
    PHASE = "historical_score/base"
    new_mask = built.sealed["part"] == S.PART_NEW
    old_mask = built.sealed["part"] == S.PART_OLD
    if int(new_mask.sum()) != 2568 or int(old_mask.sum()) != 1000 or not np.all(new_mask | old_mask):
        raise ValueError("historical test part counts")
    new = {k: v[new_mask] for k, v in built.sealed.items()}
    old = {k: v[old_mask] for k, v in built.sealed.items()}
    base_pred = {}
    for name, arrays in (("new", new), ("old", old)):
        base_pred[name] = predict(forward, base, arrays["x"], FROZEN["evaluation_batch"])
        save_predictions("historical_base_" + name, base_pred[name])
    original_predict = K.predict
    serial = [0]
    def captured_predict(*args, **kwargs):
        out = original_predict(*args, **kwargs)
        save_predictions(PHASE + "_" + str(serial[0]), out)
        serial[0] += 1
        return out
    K.predict = captured_predict
    scoring = [("selected", selected_child)]
    if FROZEN["score_fixed_wsp"]:
        fixed = {k: v.copy() for k, v in base.items()}
        for item in WSP_PATCH["changed_tensors"]:
            flat, index = fixed[item["name"]].reshape(-1), item["indices"]
            if flat[index].astype("<f4").tobytes().hex() != item["before_hex"]:
                raise ValueError("fixed WSP parent bytes")
            flat[index] = np.frombuffer(bytes.fromhex(item["after_hex"]), dtype="<f4")
        if params_sha256(fixed) != FROZEN["wsp_child_sha256"]:
            raise ValueError("fixed WSP child identity")
        scoring.append(("published_wsp", fixed))
    scores = {}
    for name, child in scoring:
        PHASE = "historical_score/" + name
        score_start = time.monotonic()
        scores[name] = K.scan_readout_arrays(new, old, forward, base, child,
            FROZEN["evaluation_batch"], base_pred=base_pred,
            fit_ids=None if fit_set is None else fit_set["ids"])
        scores[name].update(child_sha256=params_sha256(child), selection_sha256=selected_pin["sha256"],
                            wall_seconds=time.monotonic() - score_start)
        save("scores/" + name + ".json", scores[name])
    PHASE = "completed"
    return {"status": "completed", "method": method, "lr": FROZEN["lr"],
            "candidates": candidates, "selection": selection, "scores": scores,
            "training_seconds": training_seconds, "runtime": runtime,
            "peak_cuda_bytes": torch.cuda.max_memory_allocated(), "protocol": FROZEN}


def timed_out(_signum, _frame):
    raise TimeoutError("frozen computation deadline")


signal.signal(signal.SIGALRM, timed_out)
signal.setitimer(signal.ITIMER_REAL, max(.01, FROZEN["compute_wall_seconds"] - (time.monotonic() - START)))
try:
    OUTCOME = main()
except BaseException as error:
    OUTCOME = {"status": "failed_or_partial", "error_type": type(error).__name__,
               "error": str(error), "traceback": traceback.format_exc(), "protocol": FROZEN}
finally:
    signal.setitimer(signal.ITIMER_REAL, 0)
finish(OUTCOME)
