"""Fixed-input admission and deterministic preparation; imports no model."""
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import platform
import re
import zipfile

DATA_SHA = "d8a585f9d4213bb8b02d8e0f4959bb5950ba44ff4cd63966bd79696e1d1e0f70"
CACHE_SHA = "a7b1ef8d1a6ecc1cfe53726ae21a72c85d99c92bf9ae2b9cf6e4317383511e01"
ROLES = {"old_inputs", "old_transfer", "exposed_cache", "corpus_prefix", "candidate_archive"}
GATES = {"rho", "protection_max_logit_drift", "protection_max_abs_nll_change",
         "protection_top1_changes_max", "exposed96_mean_nll_increase_max",
         "fresh64_mean_nll_increase_max", "effective_risk96_max", "actual_risk96_max"}


def digest(path):
    path = Path(path)
    if not path.is_file() or path.is_symlink():
        raise ValueError("regular bound file required: " + str(path))
    return hashlib.sha256(path.read_bytes()).hexdigest()


def unique_object(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate JSON member: " + key)
        result[key] = value
    return result


def read_json(path):
    return json.loads(Path(path).read_text(), object_pairs_hook=unique_object)


def validate_manifest(manifest):
    if (manifest.get("schema") != "pft.fresh64.sealed-candidates.v1"
            or manifest.get("status") != "SEALED"
            or manifest.get("scientific_gates_frozen") is not True
            or manifest.get("fresh64_used_for_fitting_or_selection") is not False
            or not re.fullmatch("[0-9a-f]{40}", manifest.get("source_commit", ""))):
        raise ValueError("published source and a sealed candidate/gate manifest required")
    arms = manifest.get("candidates", [])
    ids, keys = [a["id"] for a in arms], [a["update_key"] for a in arms]
    if (not 1 <= len(arms) <= 8 or len(set(ids)) != len(ids) or len(set(keys)) != len(keys)
            or any(not re.fullmatch("[a-z][a-z0-9_]{0,63}", x) for x in ids+keys)
            or manifest.get("primary_candidate") not in ids
            or set(keys) & {"parent_rows", "writable"}):
        raise ValueError("bounded unique fixed candidate order and primary required")
    gates = manifest.get("scientific_gates", {})
    if set(gates) != GATES or any(type(x) not in (int, float) or not math.isfinite(x)
                                 or x < 0 for x in gates.values()):
        raise ValueError("all fixed finite scientific gates required")
    if (gates["rho"] != .95 or gates["protection_top1_changes_max"] != 0
            or gates["protection_max_logit_drift"] > 1e-5
            or gates["protection_max_abs_nll_change"] > 2e-5):
        raise ValueError("original probability/protection gates must not be relaxed")


def preflight(source, manifest_path, model_path, manifest):
    validate_manifest(manifest)
    data, profile = read_json(source/"FRESH64_DATA_PROTOCOL.json"), read_json(source/"RUNTIME_PROFILE.json")
    if digest(source/"FRESH64_DATA_PROTOCOL.json") != DATA_SHA:
        raise ValueError("immutable new64 data protocol changed")
    if (profile["model_revision"] != data["model_revision"]
            or profile["model_files"]["model.safetensors"] != data["model_safetensors_sha256"]
            or profile["model_files"]["tokenizer.json"] != data["tokenizer_sha256"]
            or manifest.get("parent_state_sha256") != profile["parent_state_sha256"]):
        raise ValueError("model revision/checkpoint/tokenizer lineage differs")
    entries = manifest.get("data_files", {})
    if set(entries) != ROLES:
        raise ValueError("complete input binding required")
    expected = dict(old_inputs=data["old_input_archive_sha256"],
        old_transfer=data["old_transfer_archive_sha256"], exposed_cache=CACHE_SHA,
        corpus_prefix=data["corpus_prefix_sha256"])
    paths, bound = {}, {}
    for role, item in entries.items():
        path = manifest_path.parent/Path(item["path"])
        if role in expected and item["sha256"] != expected[role]:
            raise ValueError("registered input identity changed: " + role)
        if not re.fullmatch("[0-9a-f]{64}", item["sha256"]):
            raise ValueError("SHA256 binding required")
        paths[role], bound[path] = path, item["sha256"]
    bound.update({model_path/name: sha for name, sha in profile["model_files"].items()})
    for path, sha in bound.items():
        if digest(path) != sha:
            raise ValueError("bound file differs: " + str(path))
    if paths["candidate_archive"].stat().st_size > 4*1024**2:
        raise ValueError("candidate archive exceeds registered bounded size")
    with zipfile.ZipFile(paths["candidate_archive"]) as archive:
        if sum(x.file_size for x in archive.infolist()) > 4*1024**2:
            raise ValueError("uncompressed candidate archive exceeds bounded size")
    if platform.python_version() != profile["python"] or platform.system() != "Linux":
        raise ValueError("pinned Python version differs")
    for name, version in profile["packages"].items():
        if importlib.metadata.version(name) != version:
            raise ValueError("pinned package version differs: " + name)
    if any(os.environ.get(k) != v for k, v in profile["environment_overrides"].items()):
        raise ValueError("pinned environment overrides differ")
    return data, profile, paths, bound


def read_exposed(paths, manifest):
    import numpy as np
    from evidence import exact_words
    values = {}
    for role in ("old_inputs", "old_transfer", "exposed_cache", "candidate_archive"):
        with np.load(paths[role], allow_pickle=False) as archive:
            values[role] = {name: archive[name].copy() for name in archive.files}
    old, transfer, cache, candidates = (values[k] for k in
        ("old_inputs", "old_transfer", "exposed_cache", "candidate_archive"))
    required = {"protection_contexts", "protection_labels", "holdout_contexts", "holdout_labels"}
    required |= {f"case_{i:02d}_{kind}" for i in range(10) for kind in ("prompt", "target")}
    if set(old) != required or set(transfer) != {"contexts", "labels", "token_starts"}:
        raise ValueError("original complete input identities differ")
    for name, value in old.items():
        if value.dtype != np.int64 or np.any(value < 0) or np.any(value >= 50304):
            raise ValueError("original tokens invalid: " + name)
        if name.endswith("_prompt") and value.shape != (128,):
            raise ValueError("all original prompt rows must have length128")
    if (not np.array_equal(transfer["token_starts"], 4096+160*np.arange(32))
            or not np.array_equal(cache["prompt"], old["case_03_prompt"])
            or not np.array_equal(cache["targets"], old["case_03_target"])
            or cache["targets"].shape != (33,) or cache["targets"][-1] != 0
            or not np.array_equal(cache["writable"], np.unique(cache["targets"]))):
        raise ValueError("fixed case03/writable/old-transfer identity differs")
    if set(candidates) != {"parent_rows", "writable"} | {a["update_key"] for a in manifest["candidates"]}:
        raise ValueError("candidate NPZ must contain exactly registered updates and parent rows")
    if (not exact_words(candidates["parent_rows"], cache["parent_rows"])
            or candidates["parent_rows"].shape != (28, 128)
            or not np.array_equal(candidates["writable"], cache["writable"])):
        raise ValueError("candidate parent rows/writable vocabulary differ")
    for arm in manifest["candidates"]:
        update = candidates[arm["update_key"]]
        if update.shape != (128, 28) or update.dtype != np.float64 or not np.isfinite(update).all():
            raise ValueError("finite F64 128x28 update required: " + arm["id"])
    contexts = dict(protection=old["protection_contexts"], calibration=old["holdout_contexts"],
                    transfer=transfer["contexts"])
    labels = dict(teacher=cache["targets"], protection=old["protection_labels"],
                  calibration=old["holdout_labels"], transfer=transfer["labels"])
    for name, count in (("protection", 16), ("calibration", 64), ("transfer", 32)):
        if (contexts[name].shape != (count, 128) or contexts[name].dtype != np.int64
                or labels[name].shape != (count,) or labels[name].dtype != np.int64
                or np.any(contexts[name] < 0) or np.any(contexts[name] >= 50304)
                or np.any(labels[name] < 0) or np.any(labels[name] >= 50304)
                or not np.array_equal(labels[name], cache[name+"_labels"])):
            raise ValueError("exposed panel tokens/labels differ: " + name)
    previous = [old[f"case_{i:02d}_prompt"] for i in range(10)]
    previous += [row for panel in contexts.values() for row in panel]
    return cache, candidates, contexts, labels, previous


def prepare_fresh(paths, model_path, data, previous, progress):
    import numpy as np
    from tokenizers import Tokenizer
    corpus = paths["corpus_prefix"].read_bytes()
    if len(corpus) != 65536 or not corpus.isascii():
        raise ValueError("exact ASCII source prefix required")
    tokenizer = Tokenizer.from_file(str(model_path/"tokenizer.json"))
    progress["new64_tokenizations_started"] += 1
    tokens = np.asarray(tokenizer.encode(corpus.decode("ascii")).ids, dtype=np.int64)
    progress["new64_tokenizations_completed"] += 1
    progress["new64_tokenization_performed"] = True
    starts = np.asarray(data["token_starts"], dtype=np.int64)
    if (len(tokens) != 19876 or not np.array_equal(starts, 9472+160*np.arange(64))
            or starts[-1]+128 >= len(tokens)):
        raise ValueError("fixed token count/offsets differ; no replacement")
    contexts = np.stack([tokens[i:i+128] for i in starts])
    labels = tokens[starts+128]
    if np.any(contexts < 0) or np.any(contexts >= 50304) or np.any(labels < 0) or np.any(labels >= 50304):
        raise ValueError("new64 tokens outside fixed vocabulary")
    new_keys = [row.tobytes() for row in contexts]
    old_keys = {row.tobytes() for row in previous}
    overlap, duplicate = sum(key in old_keys for key in new_keys), 64-len(set(new_keys))
    return dict(contexts=contexts, labels=labels, token_starts=starts), dict(
        old_context_rows_compared=len(previous), exact_old_overlap=overlap,
        internal_duplicate_rows=duplicate, corpus_tokens=len(tokens),
        passed=overlap == duplicate == 0)
