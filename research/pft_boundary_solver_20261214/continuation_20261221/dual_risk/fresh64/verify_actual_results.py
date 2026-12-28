"""Read-only terminal-artifact review with NumPy/stdlib and no model/helpers.

Scientific failures remain failures and do not imply incomplete execution.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import time
import zipfile
import numpy as np

PANELS = {"teacher": 33, "protection": 16, "calibration": 64,
          "transfer": 32, "fresh64": 64}
SOURCE_FILES = {"run_actual.py", "admission.py", "evidence.py", "runtime.py",
                "FRESH64_DATA_PROTOCOL.json", "RUNTIME_PROFILE.json"}
STAT_KEYS = {"hidden", "selected_logits", "frozen_logmass", "log_partition",
             "label_logits", "labels", "frozen_top1_token", "frozen_max_logit"}
ATOL, RTOL = 5e-12, 2e-12  # Comparison only; scientific gates have no tolerance.


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def unique_json(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate JSON member: " + key)
            result[key] = value
        return result
    def nonfinite(value):
        raise ValueError("nonfinite JSON number: " + value)
    return json.loads(Path(path).read_text(), object_pairs_hook=unique,
                      parse_constant=nonfinite)


def inside(root, relative):
    root, relative = Path(root).resolve(), Path(relative)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("relative contained artifact path required")
    result = root / relative
    if result.is_symlink() or root not in result.resolve().parents:
        raise ValueError("artifact path escapes its root")
    return result


def array_identity(value):
    return {"shape": list(value.shape), "dtype": str(value.dtype),
            "sha256": hashlib.sha256(np.ascontiguousarray(value).tobytes()).hexdigest()}


def same_words(left, right):
    return (left.shape == right.shape and left.dtype == right.dtype
            and left.tobytes(order="C") == right.tobytes(order="C"))


def logsumexp_rows(values):
    values = np.asarray(values, dtype=np.float64)
    if values.ndim != 2 or not values.shape[1] or not np.isfinite(values).all():
        raise ValueError("finite nonempty logit rows required")
    maxima = values.max(axis=1)
    return maxima + np.log(np.exp(values - maxima[:, None]).sum(axis=1))


def compressed_top1(selected, writable, frozen_maximum, frozen_token):
    """Resolve ties by original vocabulary token ID, never bucket position."""
    selected = np.asarray(selected)
    values = np.column_stack((selected, frozen_maximum))
    tokens = np.column_stack((np.broadcast_to(writable, selected.shape), frozen_token))
    maximum = values.max(axis=1)
    return np.where(values == maximum[:, None], tokens, np.iinfo(np.int64).max).min(axis=1)


def install_once(parent_rows, ideal_update):
    if parent_rows.dtype != np.float32 or ideal_update.dtype != np.float64:
        raise ValueError("F32 parent and F64 ideal update required")
    if parent_rows.shape != ideal_update.T.shape:
        raise ValueError("installation dimensions differ")
    if not np.isfinite(parent_rows).all() or not np.isfinite(ideal_update).all():
        raise ValueError("finite installation arrays required")
    with np.errstate(over="raise", invalid="raise"):
        planned = (parent_rows.astype(np.float64) + ideal_update.T).astype(np.float32)
    return planned, (planned.astype(np.float64) - parent_rows.astype(np.float64)).T


def compact_metrics(statistics, actual_selected, writable):
    """Exact mathematical grouping when every frozen logit is unchanged.

    Bucket rounding is checked against the archived full partition. KL is not
    clipped, so any small signed numerical residual remains visible.
    """
    old = np.asarray(statistics["selected_logits"], dtype=np.float64)
    new = np.asarray(actual_selected, dtype=np.float64)
    if old.shape != new.shape or old.ndim != 2 or not np.isfinite(new).all():
        raise ValueError("actual selected-logit dimensions/finiteness differ")
    labels, frozen = statistics["labels"], statistics["frozen_logmass"]
    old_partition = logsumexp_rows(np.column_stack((old, frozen)))
    new_partition = logsumexp_rows(np.column_stack((new, frozen)))
    old_label = statistics["label_logits"].astype(np.float64)
    new_label = old_label.copy()
    positions = {int(token): column for column, token in enumerate(writable)}
    for row, label in enumerate(labels):
        if int(label) in positions:
            new_label[row] = new[row, positions[int(label)]]
    old_nll, new_nll = old_partition-old_label, new_partition-new_label
    shift = new-old
    kl = new_partition-old_partition-np.sum(np.exp(old-old_partition[:, None])*shift, axis=1)
    drift = np.max(np.abs(shift), axis=1)
    old_top = compressed_top1(old, writable, statistics["frozen_max_logit"],
                             statistics["frozen_top1_token"])
    new_top = compressed_top1(new, writable, statistics["frozen_max_logit"],
                             statistics["frozen_top1_token"])
    changes = new_nll-old_nll
    return dict(rows=len(labels), parent_nll=old_nll.tolist(), candidate_nll=new_nll.tolist(),
        parent_mean_nll=float(old_nll.mean()), candidate_mean_nll=float(new_nll.mean()),
        nll_changes=changes.tolist(), mean_nll_change=float(changes.mean()),
        max_abs_nll_change=float(np.max(np.abs(changes))), forward_kl=kl.tolist(),
        mean_forward_kl=float(kl.mean()), row_max_logit_drift=drift.tolist(),
        max_logit_drift=float(drift.max()), parent_top1=old_top.tolist(),
        candidate_top1=new_top.tolist(), top1_changes=int(np.count_nonzero(old_top != new_top))), {
            "old_partition": old_partition, "new_partition": new_partition,
            "actual_selected": new, "selected_shift": shift}


def strict_path(metrics, rho):
    logs = -np.asarray(metrics["candidate_nll"], dtype=np.float64)
    total = float(logs.sum())
    probability = math.exp(total)
    return dict(teacher_target_log_probabilities=logs.tolist(),
        teacher_path_log_probability=total, teacher_path_probability=probability,
        strict_path_floor_passed=bool(total >= math.log(rho) and probability >= rho),
        teacher_top1=metrics["candidate_top1"], no_probability_tolerance_or_buffer=True)


def teacher_implied_greedy(statistics, selected, writable, targets):
    top = compressed_top1(selected, writable, statistics["frozen_max_logit"],
                          statistics["frozen_top1_token"])
    generated, margins = [], []
    for row, target in enumerate(targets):
        rivals = np.asarray(selected[row], dtype=np.float64).copy()
        position = np.flatnonzero(writable == target)
        if len(position) != 1:
            raise ValueError("teacher target must be a unique writable token")
        true_logit = rivals[position[0]]
        rivals[position[0]] = -np.inf
        maximum = max(float(rivals.max()), float(statistics["frozen_max_logit"][row]))
        generated.append(int(top[row]))
        margins.append(float(true_logit-maximum))
        if top[row] != target or top[row] == 0:
            break
    return dict(generated_tokens=generated, target_margins=margins,
                exact_sequence_including_eos=generated == targets.tolist())


class Review:
    def __init__(self):
        self.checks, self.limitations = [], []

    def check(self, name, passed, **details):
        self.checks.append(dict(name=name, passed=bool(passed), **details))
        return bool(passed)

    def numerical(self, name, actual, recorded):
        left, right = np.asarray(actual), np.asarray(recorded)
        if left.shape != right.shape or left.dtype.kind not in "biuf" or right.dtype.kind not in "biuf":
            return self.check(name, False, reason="numeric shape/type mismatch")
        if left.dtype.kind in "biu" and right.dtype.kind in "biu":
            return self.check(name, np.array_equal(left, right))
        if not np.isfinite(left).all() or not np.isfinite(right).all():
            return self.check(name, False, reason="nonfinite comparison")
        difference = np.abs(left.astype(float)-right.astype(float))
        return self.check(name, np.all(difference <= ATOL+RTOL*np.abs(right)),
                          max_abs_difference=float(difference.max()) if difference.size else 0.)

    def metrics(self, name, recomputed, recorded):
        for key, value in recomputed.items():
            if key not in recorded:
                self.check(name+"."+key, False, reason="missing recorded metric")
            else:
                self.numerical(name+"."+key, value, recorded[key])

    def load_npz(self, root, record):
        path = inside(root, record["path"])
        if not self.check(record["path"]+".file", path.is_file()
                and path.stat().st_size == record["bytes"] and sha256(path) == record["sha256"]):
            raise ValueError("NPZ file binding failed")
        with zipfile.ZipFile(path) as archive:
            if sum(item.file_size for item in archive.infolist()) > 536870912:
                raise ValueError("NPZ exceeds frozen study output budget")
        with np.load(path, allow_pickle=False) as archive:
            values = {key: archive[key].copy() for key in archive.files}
        if not self.check(record["path"]+".member_set", set(values) == set(record["arrays"])):
            raise ValueError("NPZ array records differ")
        for key, value in values.items():
            self.check(record["path"]+"."+key+".identity", array_identity(value) == record["arrays"][key])
            self.check(record["path"]+"."+key+".finite", value.dtype.kind in "biuf" and np.isfinite(value).all())
        return values


def bind_files(review, source, manifest_path, expected_sha, artifacts, public_sha=None):
    if not re.fullmatch("[0-9a-f]{64}", expected_sha) or sha256(manifest_path) != expected_sha:
        raise ValueError("external sealed manifest SHA differs")
    manifest = unique_json(manifest_path)
    if (manifest.get("schema") != "pft.fresh64.sealed-candidates.v1"
            or manifest.get("status") != "SEALED"
            or manifest.get("scientific_gates_frozen") is not True
            or manifest.get("fresh64_used_for_fitting_or_selection") is not False
            or set(manifest.get("source_files", {})) != SOURCE_FILES):
        raise ValueError("sealed immutable source/gate manifest required")
    review.check("sealed_manifest_external_sha", True)
    for name, digest in manifest["source_files"].items():
        if not review.check("source."+name, sha256(inside(source, name)) == digest):
            raise ValueError("frozen source binding differs")
    paths = {}
    for role, record in manifest["data_files"].items():
        paths[role] = inside(manifest_path.parent, record["path"])
        if not review.check("input."+role, sha256(paths[role]) == record["sha256"]):
            raise ValueError("frozen input binding differs")
    public_path = artifacts/"PUBLIC_ARTIFACTS.json"
    if public_sha is not None and sha256(public_path) != public_sha:
        raise ValueError("external PUBLIC_ARTIFACTS SHA differs")
    public = unique_json(public_path)
    if public.get("schema") != "pft.fresh64.public-artifacts.v1":
        raise ValueError("public artifact schema differs")
    names = set(public["files"])
    expected_names = {"PUBLIC_RESULTS.json"} | {
        str(path.relative_to(artifacts)) for path in artifacts.rglob("*.npz")}
    review.check("public_artifact_complete_npz_whitelist", names == expected_names)
    for name, record in public["files"].items():
        path = inside(artifacts, name)
        if not review.check("public."+name, path.is_file()
                and path.stat().st_size == record["bytes"] and sha256(path) == record["sha256"]):
            raise ValueError("published artifact hash/size differs")
    result = unique_json(artifacts/"PUBLIC_RESULTS.json")
    review.check("result_manifest_identity", result["manifest_sha256"] == expected_sha)
    review.check("result_source_commit", result.get("source_commit") == manifest["source_commit"])
    review.check("result_gates_unchanged", result.get("scientific_gates") == manifest["scientific_gates"])
    review.check("result_primary_unchanged", result.get("primary_candidate") == manifest["primary_candidate"])
    copy = artifacts/"SEALED_MANIFEST.json"
    if copy.exists():
        review.check("archived_sealed_manifest_identity", sha256(copy) == expected_sha)
    private = artifacts/"RESULTS.json"
    if private.exists():
        review.check("private_result_publication_binding", sha256(private) ==
                     result["publication_projection"]["private_result_sha256"])
        original = unique_json(private)
        review.check("private_public.complete_arm_order", [arm["id"] for arm in original.get("arms", [])]
                     == [arm["id"] for arm in result.get("arms", [])])
        for key in ("complete", "scientific_success", "primary_candidate", "scientific_gates"):
            review.check("private_public."+key, original.get(key) == result.get(key))
        for old, new in zip(original.get("arms", []), result.get("arms", [])):
            for key in ("id", "evaluated", "parent_restored", "gates", "scientific_success", "metrics"):
                review.check("private_public."+str(new["id"])+"."+key, old.get(key) == new.get(key))
    else:
        review.limitations.append("Private result bytes unavailable; their claimed SHA is retained but not rehashed.")
    return manifest, result, paths, unique_json(source/"RUNTIME_PROFILE.json"), public


def panel_statistics(review, parent, name, writable):
    stats = {key: parent[name+"_"+key] for key in STAT_KEYS}
    n, q = PANELS[name], len(writable)
    shapes = {"hidden": (n, 128), "selected_logits": (n, q)}
    float32 = {"hidden", "selected_logits", "label_logits", "frozen_max_logit"}
    for key, value in stats.items():
        dtype = np.dtype("float32" if key in float32 else
                         "int64" if key in {"labels", "frozen_top1_token"} else "float64")
        if not review.check("parent."+name+"."+key+".schema",
                value.shape == shapes.get(key, (n,)) and value.dtype == dtype):
            raise ValueError("parent sufficient-statistic schema differs")
    review.check("parent."+name+".label_range", np.all((stats["labels"] >= 0) & (stats["labels"] < 50304)))
    review.check("parent."+name+".frozen_argmax_identity",
                 np.all((stats["frozen_top1_token"] >= 0) & (stats["frozen_top1_token"] < 50304))
                 and not np.isin(stats["frozen_top1_token"], writable).any())
    positions = {int(token): column for column, token in enumerate(writable)}
    for row, label in enumerate(stats["labels"]):
        if int(label) in positions:
            review.check("parent."+name+".writable_label."+str(row),
                         stats["label_logits"][row] == stats["selected_logits"][row, positions[int(label)]])
        else:
            review.check("parent."+name+".frozen_label."+str(row),
                         stats["label_logits"][row] <= stats["frozen_max_logit"][row])
    metrics, geometry = compact_metrics(stats, stats["selected_logits"], writable)
    review.numerical("parent."+name+".group_partition", geometry["old_partition"], stats["log_partition"])
    return stats, metrics


def read_bound_npz(path):
    with np.load(path, allow_pickle=False) as archive:
        return {key: archive[key].copy() for key in archive.files}


def merge_stats(stats, names):
    return {key: np.concatenate([stats[name][key] for name in names]) for key in STAT_KEYS}


def full_metrics_partial(statistics, actual, writable):
    """Frozen-logit changes prevent an independent full KL from this parent sketch."""
    parent, _ = compact_metrics(statistics, statistics["selected_logits"], writable)
    normalizer = logsumexp_rows(actual)
    nll = normalizer-actual[np.arange(len(actual)), statistics["labels"]].astype(float)
    changes = nll-np.asarray(parent["parent_nll"])
    top = actual.argmax(axis=1)
    return {key: parent[key] for key in ("rows", "parent_nll", "parent_mean_nll", "parent_top1")} | dict(
        candidate_nll=nll.tolist(), candidate_mean_nll=float(nll.mean()),
        nll_changes=changes.tolist(), mean_nll_change=float(changes.mean()),
        max_abs_nll_change=float(np.abs(changes).max()), candidate_top1=top.tolist(),
        top1_changes=int(np.count_nonzero(top != parent["parent_top1"])))


def full_teacher_greedy(actual, targets):
    generated, margins = [], []
    for row, target in zip(actual, targets):
        token = int(row.argmax())
        rivals = row.astype(float)
        value = rivals[target]
        rivals[target] = -np.inf
        generated.append(token)
        margins.append(float(value-rivals.max()))
        if token != target or token == 0:
            break
    return dict(generated_tokens=generated, target_margins=margins,
                exact_sequence_including_eos=generated == targets.tolist())


def expected_complete_counts(greedy_length):
    calls = 33+greedy_length+1+4+2+4
    prompts = 33+greedy_length+16+64+32+64
    tokens = 33*128+33*32//2+greedy_length*128+greedy_length*(greedy_length-1)//2
    tokens += (16+64+32+64)*128
    return {key: value for base, value in (("backbone_calls", calls), ("head_calls", calls),
            ("prompts", prompts), ("input_tokens", tokens)) for key in (base, base+"_started")}


def verify_arm(review, artifacts, arm, specification, candidates, parent, stats, manifest):
    name, writable, targets = arm["id"], parent["writable"], parent["targets"]
    answer = dict(id=name, evaluated=bool(arm.get("evaluated")),
                  execution_errors=arm.get("errors", []), recomputation_complete=False)
    if "evidence" not in arm:
        review.check(name+".unstarted_or_failed_without_evidence", not arm.get("evaluated", False))
        answer["reason"] = "No evidence archive; no successful evaluation is inferred."
        return answer
    arrays = review.load_npz(artifacts, arm["evidence"])
    for key, expected in (("update", candidates[specification["update_key"]]),
                          ("parent_rows", parent["parent_rows"]), ("writable", writable)):
        review.check(name+"."+key+".bound_identity", same_words(arrays[key], expected))
    if "installed_rows" not in arrays or "effective_update" not in arrays:
        review.check(name+".partial_installation_record", not arm.get("evaluated", False))
        answer["reason"] = "Installation was not completed; partial arrays remain archived."
        return answer
    planned, effective = install_once(arrays["parent_rows"], arrays["update"])
    review.check(name+".one_rounding_installation", same_words(planned, arrays["installed_rows"]))
    review.check(name+".effective_update", same_words(effective, arrays["effective_update"]))
    observed = arrays.get("observed_rows_before_restore")
    review.check(name+".actual_row_readback", observed is not None and same_words(planned, observed))
    for key, value in (("ideal_energy", np.sum(arrays["update"]**2)/2),
                       ("effective_energy", np.sum(effective**2)/2),
                       ("F32_installation_error", np.linalg.norm(effective-arrays["update"]))):
        if key in arm:
            review.numerical(name+"."+key, value, arm[key])
    if not arm.get("evaluated", False):
        answer["reason"] = "Observation did not finish; no full scientific pass is inferred."
        return answer
    metrics, selected, full, feature = {}, {}, {}, {}
    complete_grouping = True
    for panel, count in PANELS.items():
        key = name+"."+panel
        encoding = arm["encoding"][panel]
        compact_key, full_key = panel+"_writable_logits", panel+"_full_logits"
        review.check(key+".encoding_exclusive", (compact_key in arrays) != (full_key in arrays))
        review.check(key+".full_array_identity_link", encoding["actual_full"] == arm["metrics"][panel]["full_logits"])
        if compact_key in arrays:
            selected[panel] = arrays[compact_key]
            review.check(key+".compact_exactness_record", encoding["exact_reconstruction"] is True
                         and encoding["actual_full"] == encoding["reconstructed"])
            metrics[panel], _ = compact_metrics(stats[panel], selected[panel], writable)
        else:
            complete_grouping = False
            full[panel] = arrays[full_key]
            review.check(key+".full_observation_schema", full[panel].shape == (count, 50304)
                         and full[panel].dtype == np.float32)
            review.check(key+".full_observation_identity", array_identity(full[panel]) == encoding["actual_full"])
            review.check(key+".frozen_failure_retained", encoding["exact_reconstruction"] is False)
            selected[panel] = full[panel][:, writable]
            metrics[panel] = full_metrics_partial(stats[panel], full[panel], writable)
            review.limitations.append(key+": frozen logits changed; the archived parent sketch cannot independently reconstruct full KL or full logit drift. NLL/top1 and selected-column risk were recomputed.")
        review.check(key+".actual_selected_schema", selected[panel].shape == (count, len(writable))
                     and selected[panel].dtype == np.float32)
        review.metrics(key+".metrics", metrics[panel], arm["metrics"][panel])
        feature[panel] = arm["feature_identity"][panel]
        changed = arrays.get(panel+"_changed_hidden")
        if changed is None:
            review.check(key+".feature_comparison_record", feature[panel] is True)
        else:
            review.check(key+".changed_feature_record", feature[panel] is False
                         and not same_words(changed, stats[panel]["hidden"]))
    exposure = ("calibration", "transfer")
    combined = merge_stats(stats, exposure)
    combined_selected = np.concatenate([selected[panel] for panel in exposure])
    if not set(exposure) & set(full):
        metrics["exposed96"], _ = compact_metrics(combined, combined_selected, writable)
        review.metrics(name+".exposed96.metrics", metrics["exposed96"], arm["metrics"]["exposed96"])
    else:
        metrics["exposed96"] = {"mean_nll_change": float(np.concatenate([
            metrics[panel]["nll_changes"] for panel in exposure]).mean())}
        review.numerical(name+".exposed96.mean_nll_change", metrics["exposed96"]["mean_nll_change"],
                         arm["metrics"]["exposed96"]["mean_nll_change"])
    observed96 = combined_selected.astype(float)-combined["selected_logits"].astype(float)
    risk96 = float(np.sum(observed96**2)/(2*96))
    effective96 = float(np.sum((combined["hidden"].astype(float)@effective)**2)/(2*96))
    fresh_shift = selected["fresh64"].astype(float)-stats["fresh64"]["selected_logits"].astype(float)
    fresh_risk = float(np.sum(fresh_shift**2)/(2*64))
    fresh_effective = float(np.sum((stats["fresh64"]["hidden"].astype(float)@effective)**2)/(2*64))
    review.numerical(name+".actual_risk96", risk96, arm["actual_risk96"])
    review.numerical(name+".effective_risk96", effective96, arm["effective_risk96"])
    path = strict_path(metrics["teacher"], manifest["scientific_gates"]["rho"])
    review.metrics(name+".teacher_path", path, arm["teacher_path"])
    greedy = (full_teacher_greedy(full["teacher"], targets) if "teacher" in full else
              teacher_implied_greedy(stats["teacher"], selected["teacher"], writable, targets))
    review.metrics(name+".greedy", greedy, arm["greedy"])
    for phase in ("installation", "teacher", "greedy", "protection", "calibration", "transfer", "fresh64",
                  "full_vocabulary_metrics", "complete_parent_restoration", "evidence_persistence"):
        review.check(name+".phase."+phase, arm["phases"].get(phase, {}).get("complete") is True)
    for key, value in expected_complete_counts(len(greedy["generated_tokens"])).items():
        review.numerical(name+".model_counts."+key, value, arm["model_counts"][key])
    limits, protection = manifest["scientific_gates"], metrics["protection"]
    gate = dict(path_probability=path["strict_path_floor_passed"],
        greedy_eos=greedy["exact_sequence_including_eos"],
        protection=(protection.get("max_logit_drift", math.inf) <= limits["protection_max_logit_drift"]
            and protection["max_abs_nll_change"] <= limits["protection_max_abs_nll_change"]
            and protection["top1_changes"] <= limits["protection_top1_changes_max"]),
        exposed96=metrics["exposed96"]["mean_nll_change"] <= limits["exposed96_mean_nll_increase_max"],
        fresh64=metrics["fresh64"]["mean_nll_change"] <= limits["fresh64_mean_nll_increase_max"],
        effective_risk96=effective96 <= limits["effective_risk96_max"],
        actual_risk96=risk96 <= limits["actual_risk96_max"], features=all(feature.values()),
        frozen_logits=all(item["exact_reconstruction"] for item in arm["encoding"].values()))
    for key, passed in gate.items():
        if key == "protection" and "protection" in full:
            review.limitations.append(name+": protection logit-drift gate cannot be fully remeasured from the saved parent sketch; a conservative false is reported.")
        else:
            review.check(name+".gate."+key, bool(arm["gates"][key]) == bool(passed))
    scientific = bool(arm["evaluated"] and arm["parent_restored"] and not arm["errors"] and all(gate.values()))
    if complete_grouping:
        review.check(name+".scientific_success", scientific == arm["scientific_success"])
    restoration = arm["phases"].get("complete_parent_restoration", {})
    review.check(name+".restoration_record", bool(arm["parent_restored"]) == bool(restoration.get("complete")))
    answer.update(metrics=metrics, teacher_path=path, greedy=greedy, gates=gate,
        failed_gates=[key for key, passed in gate.items() if not passed],
        actual_risk96=risk96, effective_risk96=effective96,
        actual_risk_fresh64=fresh_risk, effective_risk_fresh64=fresh_effective,
        parent_restored=arm["parent_restored"], scientific_success=scientific,
        recomputation_complete=complete_grouping,
        feature_identity_basis="Recorded exact F32 comparison; absent unchanged candidate hidden arrays are not independently remeasured.")
    return answer


def verify(manifest_path, expected_sha, artifacts, source, public_sha=None):
    started, review = time.monotonic(), Review()
    manifest_path, artifacts, source = (Path(path).resolve() for path in (manifest_path, artifacts, source))
    arms, result, manifest = [], {}, {}
    try:
        manifest, result, paths, profile, public = bind_files(
            review, source, manifest_path, expected_sha, artifacts, public_sha)
        review.check("original_probability_gate", manifest["scientific_gates"]["rho"] == .95)
        review.check("fixed_candidate_order", [a["id"] for a in result["arms"]] ==
                     [a["id"] for a in manifest["candidates"]])
        for key in ("candidate_fits", "reverse_ad_calls", "model_file_writes", "automatic_retries"):
            review.check("execution."+key, result.get(key) == 0)
        review.check("execution.no_fresh_selection", result.get("candidate_selection_from_fresh64") is False)
        for role in ("parent_evidence", "fresh64_inputs"):
            record = result.get(role)
            if record is None:
                review.check("missing."+role, result.get("complete") is False)
                raise ValueError("Terminal execution lacks required complete parent/input evidence")
            review.check(role+".publication_link", record["sha256"] == public["files"][record["path"]]["sha256"])
        parent = review.load_npz(artifacts, result["parent_evidence"])
        fresh = review.load_npz(artifacts, result["fresh64_inputs"])
        candidates, cache = read_bound_npz(paths["candidate_archive"]), read_bound_npz(paths["exposed_cache"])
        writable, targets = parent["writable"], parent["targets"]
        review.check("parent.writable_schema", writable.dtype == np.int64 and writable.shape == (28,)
                     and len(np.unique(writable)) == 28 and np.all((writable >= 0) & (writable < 50304)))
        review.check("parent.targets_schema", targets.dtype == np.int64 and targets.shape == (33,)
                     and targets[-1] == 0 and np.array_equal(np.unique(targets), writable))
        expected_keys = {"writable", "parent_rows"} | {a["update_key"] for a in manifest["candidates"]}
        review.check("candidate_archive_member_set", set(candidates) == expected_keys)
        for key in ("writable", "parent_rows"):
            review.check("parent.candidate."+key, same_words(parent[key], candidates[key]))
        for key in ("prompt", "targets", "writable", "parent_rows"):
            review.check("parent.exposed_cache."+key, same_words(parent[key], cache[key]))
        stats, parent_metrics = {}, {}
        for panel in PANELS:
            stats[panel], parent_metrics[panel] = panel_statistics(review, parent, panel, writable)
            review.metrics("parent."+panel+".metrics", parent_metrics[panel], result["parent_metrics"][panel])
            review.check("parent."+panel+".full_identity_link",
                         result["parent_compression"][panel]["full_logits"] == result["parent_metrics"][panel]["full_logits"])
            if panel != "fresh64":
                check = result["cache_identity"][panel]
                pairs = {"hidden": "hidden", "selected_logits": "writable_logits", "label_logits": "label_logit"}
                observed_matches = {}
                for field, cache_field in pairs.items():
                    observed_matches[field] = same_words(stats[panel][field], cache[panel+"_"+cache_field])
                    review.check("parent."+panel+".cache."+field, observed_matches[field])
                for field, cache_field in (("log_partition", "log_partition"), ("frozen_logmass", "frozen_logsumexp")):
                    error = float(np.max(np.abs(stats[panel][field]-cache[panel+"_"+cache_field])))
                    review.check("parent."+panel+".cache."+field, error <= 2e-13, max_abs_difference=error)
                review.check("parent."+panel+".cache_flags", check["passed"] is True
                             and check["hidden_words_equal"] is True and check["selected_logit_words_equal"] is True
                             and check["label_logit_words_equal"] is True)
        review.metrics("parent.teacher_path", strict_path(parent_metrics["teacher"], .95), result["parent_teacher_path"])
        review.metrics("parent.greedy", teacher_implied_greedy(stats["teacher"], stats["teacher"]["selected_logits"],
                       writable, targets), result["parent_greedy"])
        data = unique_json(source/"FRESH64_DATA_PROTOCOL.json")
        review.check("fresh.inputs_member_set", set(fresh) == {"contexts", "labels", "token_starts"})
        review.check("fresh.context_schema", fresh["contexts"].shape == (64, 128) and fresh["contexts"].dtype == np.int64)
        review.check("fresh.starts_frozen", np.array_equal(fresh["token_starts"], data["token_starts"])
                     and np.array_equal(fresh["token_starts"], 9472+160*np.arange(64)))
        review.check("fresh.parent_context_identity", same_words(fresh["contexts"], parent["fresh64_contexts"]))
        review.check("fresh.parent_label_identity", same_words(fresh["labels"], stats["fresh64"]["labels"]))
        old, transfer = read_bound_npz(paths["old_inputs"]), read_bound_npz(paths["old_transfer"])
        old_rows = [old[f"case_{i:02d}_prompt"] for i in range(10)]
        old_rows += [row for value in (old["protection_contexts"], old["holdout_contexts"], transfer["contexts"]) for row in value]
        old_words = {row.tobytes() for row in old_rows}
        fresh_words = [row.tobytes() for row in fresh["contexts"]]
        overlap, duplicate = sum(row in old_words for row in fresh_words), 64-len(set(fresh_words))
        observed_duplicate = dict(old_context_rows_compared=len(old_rows), exact_old_overlap=overlap,
                                 internal_duplicate_rows=duplicate, passed=overlap == duplicate == 0)
        for key, value in observed_duplicate.items():
            review.numerical("fresh.duplicate."+key, value, result["duplicate_check"][key])
        for key in ("new64_tokenizations_started", "new64_tokenizations_completed"):
            review.check("fresh."+key, result.get(key) == 1)
        review.check("fresh.parent_call_count", result.get("fresh64_parent_calls") == 4)
        for specification, arm in zip(manifest["candidates"], result["arms"]):
            try:
                arms.append(verify_arm(review, artifacts, arm, specification, candidates, parent, stats, manifest))
            except Exception as error:
                review.check(arm["id"]+".verification_exception", False, reason=type(error).__name__+": "+str(error))
                arms.append(dict(id=arm["id"], recomputation_complete=False,
                                 execution_errors=arm.get("errors", []), verification_error=type(error).__name__))
        within = result["wall_seconds"] <= profile["resource_limit"]["whole_process_seconds"]
        complete = bool(within and "error" not in result and not result["integrity_errors"]
            and result.get("final_parent_restored") and result["arms"]
            and all(a["evaluated"] and a["parent_restored"] and not a["errors"] for a in result["arms"]))
        review.check("execution.completeness_independent_of_scientific_gates", complete == result["complete"])
        review.check("restoration.outer_record", bool(result.get("final_parent_restored")) ==
                     bool(result["phases"].get("outer_complete_parent_restoration", {}).get("complete")))
        if result.get("final_parent_restored"):
            review.check("restoration.final_parameter_buffer_sha", result.get("final_parent_state_sha256") ==
                         manifest["parent_state_sha256"] == profile["parent_state_sha256"])
        primary = next((arm for arm in arms if arm["id"] == manifest["primary_candidate"]), {})
        if complete:
            totals = expected_complete_counts(len(result["parent_greedy"]["generated_tokens"]))
            for arm in result["arms"]:
                for key, value in expected_complete_counts(len(arm["greedy"]["generated_tokens"])).items():
                    totals[key] += value
            for key, value in totals.items():
                review.numerical("execution.total_model_counts."+key, value, result["model_counts"][key])
        scientific = bool(complete and primary.get("scientific_success", False))
        if primary.get("recomputation_complete"):
            review.check("primary.scientific_success", scientific == result["scientific_success"])
    except Exception as error:
        review.check("verification_exception", False, reason=type(error).__name__+": "+str(error))
        complete, scientific = False, False
    review.limitations.extend([
        "Compression equivalence depends on the frozen runner's recorded whole-F32-array reconstruction check; archived parent full logits are intentionally absent.",
        "Unchanged candidate hidden arrays are not archived. Parent feature hashes and any changed arrays are independently checked; equality flags are execution records.",
        "Restoration parameter/buffer digest and completion records are checked. Runtime gradient slots, requires-grad flags and module evaluation flags are not separately archived for post-hoc memory remeasurement.",
        "Fresh token arrays and protocol identities are checked without re-tokenizing the corpus or making model calls."])
    return dict(schema="pft.fresh64.independent-review.v1",
        verifier_sha256=sha256(Path(__file__)), sealed_manifest_sha256=expected_sha,
        public_artifacts_sha256=sha256(artifacts/"PUBLIC_ARTIFACTS.json") if (artifacts/"PUBLIC_ARTIFACTS.json").is_file() else None,
        verification_passed=all(check["passed"] for check in review.checks),
        all_panel_metrics_recomputed=bool(arms)
            and [arm["id"] for arm in arms] == [arm["id"] for arm in manifest.get("candidates", [])]
            and all(arm.get("recomputation_complete", False) for arm in arms),
        execution_complete=complete, primary_scientific_success=scientific,
        reported_execution_complete=result.get("complete"), reported_primary_scientific_success=result.get("scientific_success"),
        fixed_primary=manifest.get("primary_candidate"), arms=arms, checks=review.checks,
        failed_checks=[check for check in review.checks if not check["passed"]], limitations=review.limitations,
        comparison_only_atol=ATOL, comparison_only_rtol=RTOL, scientific_gate_tolerance=0,
        model_calls=0, candidate_fits=0, helper_imports=0, wall_seconds=time.monotonic()-started)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--expected-manifest-sha256", required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--expected-public-artifacts-sha256")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("fresh verifier output path required")
    report = verify(args.manifest, args.expected_manifest_sha256, args.artifacts,
                    args.source, args.expected_public_artifacts_sha256)
    with args.output.open("x") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({key: report[key] for key in ("verification_passed", "all_panel_metrics_recomputed",
        "execution_complete", "primary_scientific_success", "wall_seconds")}, indent=2))
    return 0 if report["verification_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
