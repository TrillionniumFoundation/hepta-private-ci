"""Actual CUDA backpropagation comparison from fixed public SCAN assets.

The generated standalone script prepends FROZEN, SOURCE_MANIFEST and WSP_PATCH.
Official Adam/checkpoint routines and the original NumPy scorer are unchanged.
This independent driver selects by experience training CE, never by test scores.
"""
from pathlib import Path
import datetime
import gzip
import hashlib
import io
import json
import math
import os
import platform
import resource
import signal
import sys
import tarfile
import time
import traceback
import urllib.request

WALL_START = time.monotonic()
CPU_START = time.process_time()
for THREAD_KEY in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[THREAD_KEY] = "1"
os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
os.environ["HF_ENDPOINT"] = "https://huggingface.co"
sys.dont_write_bytecode = True
WORK = Path.cwd() / "wsp_scan_bp_work"
WORK.mkdir(exist_ok=False)
EVIDENCE = WORK / "evidence"
EVIDENCE.mkdir()
PHASE = "setup"
COUNTS = {"optimizer_steps_started": 0, "optimizer_steps_completed": 0,
          "backward_started": 0, "backward_completed": 0, "torch_forwards": {}, "numpy_forwards": {}}
COUNTS["torch_forward_attempts"] = {}
COUNTS["numpy_forward_attempts"] = {}


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def save(name, value):
    path = EVIDENCE / name
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name("." + path.name + ".publishing")
    with temporary.open("xb") as stream:
        stream.write(json_bytes(value))
        stream.flush()
        os.fsync(stream.fileno())
    os.link(temporary, path)
    temporary.unlink()
    return pin(path.read_bytes())


def budget():
    if time.monotonic() - WALL_START > FROZEN["computation_wall_seconds"] - 20:
        raise TimeoutError("frozen computation wall cap, with evidence reserve")


def fetch_archive():
    url = "https://codeload.github.com/Gen-Verse/Weight-Intelligence/tar.gz/" + FROZEN["source_commit"]
    request = urllib.request.Request(url, headers={"User-Agent": "hepta-public-scan-reproduction"})
    with urllib.request.urlopen(request, timeout=45) as response:
        raw = response.read(32 * 1024 * 1024 + 1)
    if len(raw) > 32 * 1024 * 1024:
        raise ValueError("bounded public source archive")
    root = WORK / "upstream"
    root.mkdir()
    expected = {item["path"]: item for item in SOURCE_MANIFEST["files"]}
    seen = set()
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        for member in archive:
            if member.isdir():
                continue
            if not member.isfile():
                raise ValueError("nonregular source member")
            parts = Path(member.name).parts
            relative = str(Path(*parts[1:]))
            if relative not in expected or relative in seen or ".." in parts:
                raise ValueError("unexpected source member: " + relative)
            content = archive.extractfile(member).read()
            identity = hashlib.sha1(b"blob " + str(len(content)).encode() + b"\0" + content).hexdigest()
            if identity != expected[relative]["sha"]:
                raise ValueError("source Git blob mismatch: " + relative)
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
            seen.add(relative)
    if seen != set(expected):
        raise ValueError("incomplete fixed source tree")
    save("SOURCE_IDENTITY.json", {"repository": SOURCE_MANIFEST["repository"], "commit": FROZEN["source_commit"],
         "verified_files": len(seen), "archive": pin(raw), "files": SOURCE_MANIFEST["files"]})
    sys.path.insert(0, str(root))
    return root


def record_forward(kind, rows):
    group = COUNTS[kind].setdefault(PHASE, {"calls": 0, "rows": 0})
    group["calls"] += 1
    group["rows"] += rows


def sparse_artifact(name, base, child, np, params_sha256):
    """Serialize child values, not rounded parameter differences; restore exactly."""
    arrays = {}
    tensors = []
    restored = {key: value.copy() for key, value in base.items()}
    for ordinal, key in enumerate(sorted(base)):
        before, after = base[key], child[key]
        if before.shape != after.shape or after.dtype != np.float32:
            raise ValueError("fixed parameter schema")
        index = np.flatnonzero(before.reshape(-1).view(np.uint32) != after.reshape(-1).view(np.uint32))
        if not len(index):
            continue
        prefix = "tensor_" + str(ordinal)
        if len(index) > before.size // 2:
            arrays[prefix] = after
            restored[key] = after.copy()
            tensors.append({"name": key, "mode": "dense_values", "key": prefix, "changed": len(index)})
        else:
            arrays[prefix + "_index"] = index.astype(np.uint32)
            arrays[prefix + "_value"] = after.reshape(-1)[index]
            restored[key].reshape(-1)[index] = arrays[prefix + "_value"]
            tensors.append({"name": key, "mode": "sparse_values", "index": prefix + "_index",
                            "value": prefix + "_value", "changed": len(index)})
    digest = params_sha256(child)
    if params_sha256(restored) != digest:
        raise ValueError("exact sparse value restoration")
    target = EVIDENCE / "candidates" / (name + ".npz")
    target.parent.mkdir(exist_ok=True)
    np.savez_compressed(target, **arrays)
    save("candidates/" + name + ".json", {"parent_params_sha256": params_sha256(base), "child_params_sha256": digest,
         "tensors": tensors, "exact_restoration": True, "npz": pin(target.read_bytes())})
    return digest, sum(item["changed"] for item in tensors)


def main():
    global PHASE
    save("PROTOCOL.json", FROZEN)
    save("WSP_FIXED_PATCH.json", WSP_PATCH)
    source = fetch_archive()
    budget()
    import numpy as np
    import torch
    from weightcode.baselines.instance_io import load_instance
    from weightcode.baselines.fit import seqgrad as SG
    from weightcode.baselines.fit import scanrefs as R
    from weightcode.common.identity import params_sha256
    from weightcode.data import scan as S
    from weightcode.evalkit import scanskill as K
    from weightcode.evalkit.patch_check import predict
    from weightcode.examples.fetch import hf_files, checked_files, HF_REVISION, HF_SHA256SUMS_SHA256
    from weightcode.examples.scan import SCAN_RAW_URL
    from weightcode.patch import Limits
    if not torch.cuda.is_available():
        raise RuntimeError("requested CUDA accelerator absent")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    device = "cuda"
    device_settings = R.configure_device(device)
    if "T4" not in torch.cuda.get_device_name(0):
        raise RuntimeError("actual GPU is not requested T4")
    torch.cuda.reset_peak_memory_stats()
    runtime = {"python": sys.version, "numpy": np.__version__, "torch": torch.__version__, "platform": platform.platform(),
               "device": device_settings, "cuda_version": torch.version.cuda, "gpu_capability": list(torch.cuda.get_device_capability(0)),
               "gpu_name": torch.cuda.get_device_name(0), "cpu_threads": torch.get_num_threads(),
               "thread_environment": {k: os.environ.get(k) for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")}}
    save("RUNTIME.json", runtime)
    downloads = WORK / "downloads"
    hf_files(["weights/instances/ncc5c260f/"], downloads / "hf")
    checked_files({path: SCAN_RAW_URL.format(commit=S.SCAN_COMMIT, path=path) for path in S.RAW_SHA256}, S.RAW_SHA256, downloads / "scan")
    instance = load_instance(downloads / "hf/weights/instances/ncc5c260f")
    if instance.params_sha256 != FROZEN["parent_params_sha256"] or params_sha256(instance.evidence) != FROZEN["experience_sha256"]:
        raise ValueError("original parent or experience identity")
    if instance.private["split_role"] != "dev":
        raise ValueError("frozen public dev instance role")
    base = instance.params
    x_fit = np.concatenate([instance.evidence["x_prim"], instance.evidence["x_old"]])
    y_fit = np.concatenate([instance.evidence["y_prim"], instance.evidence["y_old"]])
    if len(x_fit) != 65:
        raise ValueError("exact original65 experience rows")
    old_forward = instance.forward
    def forward(params, x):
        budget()
        record_forward("numpy_forward_attempts", len(x))
        result = old_forward(params, x)
        record_forward("numpy_forwards", len(x))
        return result
    old_rebuild = SG.rebuild
    def counted_rebuild(params):
        model = old_rebuild(params)
        model.register_forward_pre_hook(lambda _model, inputs: record_forward("torch_forward_attempts", int(inputs[0].shape[0])))
        model.register_forward_hook(lambda _model, inputs, _output: record_forward("torch_forwards", int(inputs[0].shape[0])))
        return model
    SG.rebuild = counted_rebuild
    old_step = torch.optim.Adam.step
    def counted_step(self, *args, **kwargs):
        budget()
        COUNTS["optimizer_steps_started"] += 1
        result = old_step(self, *args, **kwargs)
        COUNTS["optimizer_steps_completed"] += 1
        return result
    torch.optim.Adam.step = counted_step
    old_backward = torch.Tensor.backward
    def counted_backward(self, *args, **kwargs):
        COUNTS["backward_started"] += 1
        result = old_backward(self, *args, **kwargs)
        COUNTS["backward_completed"] += 1
        return result
    torch.Tensor.backward = counted_backward
    PHASE = "evidence_verification_and_parity"
    base_predictions = K.seq_predictions(forward, base, x_fit, y_fit, 256)
    stored = np.concatenate([instance.evidence["pred_prim"], instance.evidence["pred_old"]])
    if not np.array_equal(base_predictions, stored):
        raise ValueError("stored original experience predictions")
    model = SG.rebuild(base)
    parity = R.device_parity(model, base, forward, x_fit, device)
    model = model.to(device)
    x_t = torch.from_numpy(np.ascontiguousarray(x_fit)).to(device)
    y_t = torch.from_numpy(np.ascontiguousarray(y_fit)).to(device)
    with torch.no_grad():
        base_loss = float(SG.token_loss(model, x_t, y_t))
    torch.cuda.synchronize()
    save("BASE_QUALIFICATION.json", {"parent_params_sha256": instance.params_sha256, "experience_sha256": params_sha256(instance.evidence),
         "fit_rows": 65, "base_training_ce": base_loss, "parity": parity, "HF_revision": HF_REVISION,
         "HF_manifest_sha256": HF_SHA256SUMS_SHA256, "SCAN_commit": S.SCAN_COMMIT,
         "task_metadata_unchanged": True, "independent_driver": True,
         "archived_schema": instance.task["schema"], "current_builder_schema": K.build_scan_task("addprim_jump", Limits())["schema"]})
    del model
    candidates = []
    winners = {}
    families = FROZEN["families"]
    for family in families:
        budget()
        family_start = time.monotonic()
        method = family["name"]
        if family["official"]:
            trainable, masks = SG.trainable_and_masks(method, base, S.TOKEN_ID["jump"])
        else:
            trainable = sorted(item["name"] for item in WSP_PATCH["changed_tensors"])
            masks = {name: np.zeros(base[name].shape, dtype=bool) for name in trainable}
            for item in WSP_PATCH["changed_tensors"]:
                masks[item["name"]].reshape(-1)[item["indices"]] = True
        permitted = sum(int(masks[key].sum()) if masks and key in masks else base[key].size for key in trainable)
        best = {"name": "base", "training_ce": base_loss, "changed_coordinates": 0, "grid_index": -1,
                "steps": 0, "lr": None, "child_params_sha256": instance.params_sha256}
        best_params = base
        family_rows = []
        for lr_index, lr in enumerate(FROZEN["learning_rates"]):
            PHASE = "train/" + method + "/lr" + str(lr_index)
            trajectory_wall, trajectory_cpu = time.monotonic(), time.process_time()
            count_before = json.loads(json.dumps(COUNTS))
            snapshots = SG.adam_checkpoints(base, x_t, y_t, trainable=trainable, lr=lr,
                checkpoints=tuple(FROZEN["step_checkpoints"]), seed=FROZEN["run_seed"], masks=masks, device=device)
            torch.cuda.synchronize()
            trajectory = {"family": method, "lr": lr, "steps": max(FROZEN["step_checkpoints"]),
                          "wall_seconds": time.monotonic() - trajectory_wall,
                          "cpu_seconds": time.process_time() - trajectory_cpu,
                          "counts_before": count_before, "counts_after": json.loads(json.dumps(COUNTS))}
            save("trajectories/" + method + "_lr" + str(lr_index) + ".json", trajectory)
            for step_index, (steps, child, loss) in enumerate(snapshots):
                if not math.isfinite(loss) or not all(np.all(np.isfinite(value)) for value in child.values()):
                    raise ValueError("nonfinite checkpoint")
                SG._check_frozen_entries(base, child, trainable, masks)
                grid_index = lr_index * len(FROZEN["step_checkpoints"]) + step_index
                name = method + "_lr" + str(lr_index) + "_step" + str(steps)
                digest, changed = sparse_artifact(name, base, child, np, params_sha256)
                if not 0 <= changed <= permitted:
                    raise ValueError("changed support exceeded fixed trainable coordinates")
                row = {"name": name, "family": method, "official_support": family["official"],
                       "training_ce": loss, "changed_coordinates": changed, "permitted_coordinates": permitted,
                       "grid_index": grid_index, "steps": steps, "lr": lr, "child_params_sha256": digest}
                candidates.append(row)
                family_rows.append(row)
                if (loss, changed, grid_index) < (best["training_ce"], best["changed_coordinates"], best["grid_index"]):
                    best, best_params = row, child
            del snapshots
        winners[method] = {"selected": best, "params": best_params}
        save("families/" + method + ".json", {"candidates": family_rows, "selected": best,
             "selector": FROZEN["selector"], "wall_seconds": time.monotonic() - family_start,
             "base_candidate_training_ce": base_loss, "test_arrays_constructed": False})
        print(json.dumps({"event": "family_frozen", "family": method, "selected": best, "elapsed_seconds": time.monotonic() - WALL_START}), flush=True)
    selection = {"schema": "scan-experience-ce-selection-v1", "candidates": candidates,
                 "selected": {name: row["selected"] for name, row in winners.items()},
                 "all_family_selections_frozen_before_test_construction": True,
                 "selector": FROZEN["selector"], "test_labels_used_for_fitting_or_selection": False,
                 "elapsed_seconds": time.monotonic() - WALL_START, "counts": json.loads(json.dumps(COUNTS))}
    selection_pin = save("SELECTION_FROZEN.json", selection)
    PHASE = "split_construction_after_selection"
    built = S.build_condition_splits(downloads / "scan", "addprim_jump")
    S.check_disjoint(built)
    split_pins = {}
    for name, arrays in built.private.items():
        digest = params_sha256(arrays)
        prefix = K.SPLIT_KEYS[name]
        if digest != instance.private[prefix + "_content_sha256"]:
            raise ValueError("original split identity: " + name)
        split_pins[name] = {"rows": len(arrays["x"]), "content_sha256": digest,
                            "recorded_container_sha256": instance.private[prefix + "_sha256"]}
    if params_sha256(built.sealed) != FROZEN["historical_sealed_content_sha256"]:
        raise ValueError("original historical sealed identity")
    if len(built.sealed["x"]) != 3568:
        raise ValueError("original final test size")
    new_mask = built.sealed["part"] == S.PART_NEW
    old_mask = built.sealed["part"] == S.PART_OLD
    if int(new_mask.sum()) != 2568 or int(old_mask.sum()) != 1000 or not np.all(new_mask | old_mask):
        raise ValueError("original final test parts")
    new = {key: value[new_mask] for key, value in built.sealed.items()}
    old = {key: value[old_mask] for key, value in built.sealed.items()}
    save("SPLIT_IDENTITY.json", {"split_pins": split_pins, "historical_sealed_content_sha256": params_sha256(built.sealed),
         "sealed_new_rows": int(new_mask.sum()), "sealed_old_rows": int(old_mask.sum()), "original_split_record": built.record,
         "selection_file": selection_pin, "strict_unseen_inputs_claimed": False})
    PHASE = "final_score/base"
    base_pred = {name: predict(forward, base, arrays["x"], FROZEN["evaluation_batch"])
                 for name, arrays in (("new", new), ("old", old))}
    fixed_wsp = {name: value.copy() for name, value in base.items()}
    for item in WSP_PATCH["changed_tensors"]:
        indices = np.asarray(item["indices"], dtype=np.int64)
        if fixed_wsp[item["name"]].reshape(-1)[indices].astype("<f4").tobytes().hex() != item["before_hex"]:
            raise ValueError("fixed published WSP parent bytes")
        fixed_wsp[item["name"]].reshape(-1)[indices] = np.frombuffer(bytes.fromhex(item["after_hex"]), dtype="<f4")
    if params_sha256(fixed_wsp) != FROZEN["published_wsp_child_params_sha256"]:
        raise ValueError("fixed published WSP child identity")
    score_params = [("published_wsp_257", fixed_wsp), *[(name, row["params"]) for name, row in winners.items()]]
    scores = {}
    for name, child in score_params:
        PHASE = "final_score/" + name
        score_start = time.monotonic()
        score = K.scan_readout_arrays(new, old, forward, base, child, FROZEN["evaluation_batch"], base_pred=base_pred)
        score.update({"name": name, "child_params_sha256": params_sha256(child),
                      "score_wall_seconds": time.monotonic() - score_start, "scorer": "original forward.py + original scan_readout_arrays",
                      "selection_file_sha256": selection_pin["sha256"], "selection_changed_after_test": False})
        save("scores/" + name + ".json", score)
        scores[name] = score
        print(json.dumps({"event": "final_score", "name": name, "new": score["new"], "old": score["old"], "elapsed_seconds": time.monotonic() - WALL_START}), flush=True)
    PHASE = "completed"
    return {"completed": True, "all_candidate_count": len(candidates), "selection": selection,
            "scores": scores, "base_qualification": {"training_ce": base_loss, "parity": parity},
            "runtime": runtime, "cuda_max_memory_allocated_bytes": torch.cuda.max_memory_allocated(),
            "source_commit": FROZEN["source_commit"], "parent_params_sha256": instance.params_sha256,
            "test_content_sha256": FROZEN["historical_sealed_content_sha256"],
            "scope": "Official full-batch Adam routines and support families; independent CE-selected driver; no original CLI reproduction claim",
            "training_comparison_is_actual_backpropagation": True, "fixed_wsp_program_rerun_here": False}


def finish(result):
    result.update({"last_phase": PHASE, "counts": COUNTS, "wall_seconds_before_archive": time.monotonic() - WALL_START,
                   "cpu_seconds_before_archive": time.process_time() - CPU_START,
                   "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                   "utc_finished": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                   "protocol_sha256": pin(json_bytes(FROZEN))["sha256"]})
    save("RUN_RESULT.json", result)
    files = [{"path": str(path.relative_to(EVIDENCE)), **pin(path.read_bytes())}
             for path in sorted(EVIDENCE.rglob("*")) if path.is_file()]
    save("EVIDENCE_MANIFEST.json", {"files": files})
    archive_path = Path.cwd() / "evidence.tar.gz"
    with tarfile.open(archive_path, "x:gz", compresslevel=6) as archive:
        archive.add(EVIDENCE, arcname="evidence")
    result["evidence_archive"] = pin(archive_path.read_bytes())
    result["wall_seconds_including_archive"] = time.monotonic() - WALL_START
    result["cpu_seconds_including_archive"] = time.process_time() - CPU_START
    with (Path.cwd() / "result.json").open("xb") as stream:
        stream.write(json_bytes(result))
    print(json.dumps({"event": "finished", "completed": result["completed"], "last_phase": PHASE,
                      "wall_seconds": result["wall_seconds_including_archive"], "evidence_archive": result["evidence_archive"]}), flush=True)
    if result["evidence_archive"]["bytes"] > FROZEN["artifact_bytes_limit"] - len(json_bytes(result)):
        raise ValueError("frozen total artifact budget exceeded")


if __name__ == "__main__":
    def alarm_handler(_signal, _frame):
        raise TimeoutError("frozen computation wall signal")
    signal.signal(signal.SIGALRM, alarm_handler)
    signal.alarm(FROZEN["computation_wall_seconds"] - 20)
    try:
        result = main()
    except BaseException as error:
        result = {"completed": False, "exception_type": type(error).__name__, "error": str(error), "traceback": traceback.format_exc()}
    signal.alarm(0)
    finish(result)
    if not result["completed"]:
        raise SystemExit(1)
