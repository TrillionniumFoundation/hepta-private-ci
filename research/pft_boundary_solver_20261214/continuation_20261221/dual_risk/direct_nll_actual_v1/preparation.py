"""Sealed admission hashes raw bytes; only prepare_next64 creates new tokens."""
import importlib.metadata
import math
import os
from pathlib import Path
import platform
import re
import zipfile

DATA_SHA = "5ba72d210797276c7690b1f4d42b69d067016ffddd976c0b875a2d374338032f"
PROFILE_SHA = "6bc335e57e100ab6deafb70ac9414f6a8da227dddde320aea529877abb514a76"
ROLES = {"old_inputs", "old_transfer", "exposed_cache", "exposed_parent",
         "design951_reference", "corpus_slice", "candidate_archive", "primary_fit_result"}
ARM_SPECS = [("direct_nll", "direct_nll_update"), ("design951", "design951_update")]


def fit_identity(report, manifest, parent_sha):
    """One fixed all-gates receipt, tied to the exact update rather than any True field."""
    record = report.get("actual_admission", {})
    identity = record.get("update_array", {})
    if (record.get("all_cached_joint_gates_passed") is not True
            or record.get("next64_tokenization_or_evaluation_used") is not False
            or record.get("parent_statistics_sha256") != parent_sha
            or set(identity) != {"shape", "dtype", "sha256"}
            or identity.get("shape") != [128, 28] or identity.get("dtype") != "float64"
            or not re.fullmatch("[0-9a-f]{64}", identity.get("sha256", ""))
            or identity["sha256"] != manifest["candidates"][0]["update_array_sha256"]):
        raise ValueError("fixed cached all-gates acceptance and the same update/parent identity required")
    return identity


def preflight(here, manifest_path, model_path, manifest, admission):
    data = admission.read_json(here/"NEXT64_DATA_PROTOCOL.json")
    profile_path = here/"../fresh64/RUNTIME_PROFILE.json"
    profile = admission.read_json(profile_path)
    if admission.digest(here/"NEXT64_DATA_PROTOCOL.json") != DATA_SHA or admission.digest(profile_path) != PROFILE_SHA:
        raise ValueError("fixed data protocol/runtime profile changed")
    if (manifest.get("schema") != "pft.direct-nll.next64.sealed-candidates.v1"
            or manifest.get("status") != "SEALED"
            or manifest.get("scientific_gates_frozen") is not True
            or manifest.get("next64_read_for_fitting_or_selection") is not False
            or manifest.get("exposed_fresh64_used_for_fitting") is not True
            or manifest.get("cached_primary_joint_gates_passed") is not True
            or not re.fullmatch("[0-9a-f]{40}", manifest.get("source_commit", ""))):
        raise ValueError("published source, cached primary acceptance and sealed next64 exclusion required")
    specs = manifest.get("candidates", [])
    if ([(a.get("id"), a.get("update_key")) for a in specs] != ARM_SPECS
            or manifest.get("primary_candidate") != "direct_nll"):
        raise ValueError("exact two-arm order and primary are fixed")
    if manifest.get("scientific_gates") != data["scientific_gates"]:
        raise ValueError("every original gate and the fixed next64 gate must be unchanged")
    for value in manifest["scientific_gates"].values():
        if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            raise ValueError("finite numeric scientific gates required")
    if (profile["model_revision"] != data["model_revision"]
            or profile["model_files"]["model.safetensors"] != data["model_safetensors_sha256"]
            or profile["model_files"]["tokenizer.json"] != data["tokenizer_sha256"]
            or manifest.get("parent_state_sha256") != profile["parent_state_sha256"]):
        raise ValueError("original checkpoint/tokenizer/parent lineage differs")
    entries = manifest.get("data_files", {})
    if set(entries) != ROLES:
        raise ValueError("complete fixed input binding required")
    expected = dict(old_inputs=data["old_input_archive_sha256"],
        old_transfer=data["old_transfer_archive_sha256"], exposed_cache=data["exposed_cache_sha256"],
        exposed_parent=data["exposed_parent_statistics_sha256"],
        design951_reference=data["original_candidate_archive_sha256"],
        corpus_slice=data["source_slice_sha256"])
    paths, bound = {}, {}
    for role, item in entries.items():
        if (not isinstance(item.get("path"), str) or not item["path"]
                or not re.fullmatch("[0-9a-f]{64}", item.get("sha256", ""))
                or role in expected and item["sha256"] != expected[role]):
            raise ValueError("fixed input identity invalid: " + role)
        paths[role] = (manifest_path.parent/Path(item["path"])).resolve()
        bound[paths[role]] = item["sha256"]
    bound.update({model_path/name: sha for name, sha in profile["model_files"].items()})
    for path, sha in bound.items():
        if admission.digest(path) != sha:
            raise ValueError("bound file differs: " + str(path))
    if paths["corpus_slice"].stat().st_size != 65536:
        raise ValueError("exact second 64 KiB source required")
    if paths["candidate_archive"].stat().st_size > 4*1024**2:
        raise ValueError("candidate archive exceeds registered size")
    with zipfile.ZipFile(paths["candidate_archive"]) as archive:
        if sum(x.file_size for x in archive.infolist()) > 4*1024**2:
            raise ValueError("uncompressed candidate archive exceeds registered size")
    for arm in specs:
        if not re.fullmatch("[0-9a-f]{64}", arm.get("update_array_sha256", "")):
            raise ValueError("each numerical update requires a raw-array SHA binding")
    fit_identity(admission.read_json(paths["primary_fit_result"]), manifest,
                 data["exposed_parent_statistics_sha256"])
    if platform.python_version() != profile["python"] or platform.system() != "Linux":
        raise ValueError("pinned Python/Linux version differs")
    for name, version in profile["packages"].items():
        if importlib.metadata.version(name) != version:
            raise ValueError("pinned package version differs: " + name)
    if any(os.environ.get(k) != v for k, v in profile["environment_overrides"].items()):
        raise ValueError("pinned environment overrides differ")
    return data, profile, paths, bound


def read_exposed(paths, manifest, admission, evidence):
    import numpy as np
    cache, candidates, contexts, labels, previous = admission.read_exposed(paths, manifest)
    with np.load(paths["exposed_parent"], allow_pickle=False) as archive:
        exposed = {key: archive[key].copy() for key in archive.files}
    with np.load(paths["design951_reference"], allow_pickle=False) as archive:
        original_design = archive["design951_update"].copy()
    if (not np.array_equal(candidates["design951_update"].view(np.uint64), original_design.view(np.uint64))
            or not evidence.exact_words(exposed["parent_rows"], candidates["parent_rows"])
            or not np.array_equal(exposed["writable"], cache["writable"])
            or not np.array_equal(exposed["prompt"], cache["prompt"])
            or not np.array_equal(exposed["targets"], cache["targets"])):
        raise ValueError("original design951 or exposed parent identity changed")
    for arm in manifest["candidates"]:
        if evidence.array_record(candidates[arm["update_key"]])["sha256"] != arm["update_array_sha256"]:
            raise ValueError("sealed update array bytes differ: " + arm["id"])
    accepted_update = fit_identity(admission.read_json(paths["primary_fit_result"]), manifest,
                                  manifest["data_files"]["exposed_parent"]["sha256"])
    if evidence.array_record(candidates["direct_nll_update"]) != accepted_update:
        raise ValueError("candidate archive is not the update accepted by the cached joint gate")
    contexts["fresh64"], labels["fresh64"] = exposed["fresh64_contexts"], exposed["fresh64_labels"]
    if (contexts["fresh64"].shape != (64, 128) or contexts["fresh64"].dtype != np.int64
            or labels["fresh64"].shape != (64,) or labels["fresh64"].dtype != np.int64
            or np.any(contexts["fresh64"] < 0) or np.any(contexts["fresh64"] >= 50304)
            or np.any(labels["fresh64"] < 0) or np.any(labels["fresh64"] >= 50304)):
        raise ValueError("exposed fresh64 tokens/labels differ")
    previous += list(contexts["fresh64"])
    if len(previous) != 186:
        raise ValueError("all original 122 and exposed 64 contexts required")
    return cache, candidates, contexts, labels, previous, exposed


def prepare_next64(paths, model_path, data, previous, progress):
    import numpy as np
    from tokenizers import Tokenizer
    corpus = paths["corpus_slice"].read_bytes()
    if len(corpus) != 65536 or not corpus.isascii():
        raise ValueError("exact ASCII second source slice required")
    tokenizer = Tokenizer.from_file(str(model_path/"tokenizer.json"))
    progress["next64_tokenizations_started"] += 1
    tokens = np.asarray(tokenizer.encode(corpus.decode("ascii")).ids, dtype=np.int64)
    progress["next64_tokenizations_completed"] += 1
    progress["next64_tokenization_performed"] = True
    progress["next64_corpus_tokens"] = int(len(tokens))
    starts = np.asarray(data["token_starts"], dtype=np.int64)
    if not np.array_equal(starts, 160*np.arange(64)) or len(tokens) <= 10208:
        raise ValueError("insufficient tokens or changed fixed offsets; no replacement")
    contexts = np.stack([tokens[i:i+128] for i in starts])
    labels = tokens[starts+128]
    if np.any(contexts < 0) or np.any(contexts >= 50304) or np.any(labels < 0) or np.any(labels >= 50304):
        raise ValueError("next64 tokens outside fixed vocabulary")
    keys, old = [row.tobytes() for row in contexts], {row.tobytes() for row in previous}
    overlap, duplicate = sum(k in old for k in keys), 64-len(set(keys))
    return dict(contexts=contexts, labels=labels, token_starts=starts), dict(
        reference_context_rows=len(previous), exact_reference_overlap=overlap,
        internal_duplicate_rows=duplicate, corpus_tokens=len(tokens),
        passed=len(previous) == 186 and overlap == duplicate == 0)


def exposed_parent_check(parent, exposed, labels, writable, evidence):
    import numpy as np
    checks = {}
    for name in ("teacher", "protection", "calibration", "transfer", "fresh64"):
        stats, _ = evidence.parent_statistics(*parent[name], labels[name], writable)
        checks[name] = dict(words={key: evidence.exact_words(stats[key], exposed[name+"_"+key])
            for key in ("hidden", "selected_logits", "label_logits", "frozen_max_logit")},
            labels=np.array_equal(stats["labels"], exposed[name+"_labels"]),
            frozen_top1=np.array_equal(stats["frozen_top1_token"], exposed[name+"_frozen_top1_token"]),
            max_partition_error=float(np.max(np.abs(stats["log_partition"]-exposed[name+"_log_partition"]))),
            max_frozen_mass_error=float(np.max(np.abs(stats["frozen_logmass"]-exposed[name+"_frozen_logmass"]))))
        c = checks[name]
        c["passed"] = bool(all(c["words"].values()) and c["labels"] and c["frozen_top1"]
                           and c["max_partition_error"] <= 2e-13 and c["max_frozen_mass_error"] <= 2e-13)
    return checks
