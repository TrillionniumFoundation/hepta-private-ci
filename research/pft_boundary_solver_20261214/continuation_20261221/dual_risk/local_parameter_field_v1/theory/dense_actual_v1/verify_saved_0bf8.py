"""Independent complete saved-array readback; NumPy only, no model or sampler.

All acceptance gates retain their frozen thresholds. The 2e-12 tolerance only
compares independently calculated diagnostics with the original JSON values.
Inputs are read-only; the output JSON must be a new file outside the input tree.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import stat
import sys
import time

import numpy as np

PIN = {
    "public": "f13e051de1b2c5c335f91d02bfc0dc7586b7297551d6221c5668b4bcec9cb70f",
    "results": "008b1ff2a22e5e0258771057c9e234bbe4f6bd2fffbf59766a95a47180732835",
    "protocol": "5efdc17c2b24b018df55571fdc714054e94422689e8dcf0bc4d2fc9741c1722e",
    "candidate_file": "e6d46c38ec0a88f7f6240236b22f835b1ca46bf47fb6c852d24160758e4e2429",
    "candidate_array": "c1eb003c71960bb5da58512f1a02819f5f01017935ba2505a4f0e4ae451e37c9",
    "candidate_result": "f905a194c48b4695737f08a0361b55caa02833f93e6350a3f9c11e101701afc2",
    "field": "14938318a30aa5a770c27f25858fd2d60b8bb93ebe419d67b4603750185f516c",
}
PANELS = {"protection16": 16, "calibration64": 64, "transfer32": 32,
          "exposed_first64": 64, "exposed_second64": 64,
          "exposed_third64": 64, "future_iid64": 64}


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            h.update(block)
    return h.hexdigest()


def array_record(a):
    return {"shape": list(a.shape), "dtype": str(a.dtype),
            "sha256": hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()}


def words_equal(a, b):
    return (a.dtype == b.dtype and a.shape == b.shape and np.array_equal(
        np.ascontiguousarray(a).view(np.uint8), np.ascontiguousarray(b).view(np.uint8)))


def log_softmax(logits):
    shifted = logits.astype(np.float64)
    shifted -= shifted.max(axis=1, keepdims=True)
    return shifted - np.log(np.exp(shifted).sum(axis=1, dtype=np.float64))[:, None]


class CheckFailure(Exception):
    pass


class Audit:
    def __init__(self):
        self.counts, self.failed, self.files = {}, [], {}
        self.array_count, self.max_metric_difference = 0, 0.0

    def check(self, value, label):
        group = label.split(":", 1)[0]
        self.counts[group] = self.counts.get(group, 0) + 1
        if not bool(value):
            self.failed.append(label)
        return bool(value)

    def must(self, value, label):
        if not self.check(value, label):
            raise CheckFailure(label)

    def compare(self, actual, expected, label):
        a, b = np.asarray(actual), np.asarray(expected)
        self.must(a.shape == b.shape, "metric_shape:" + label)
        if a.dtype.kind in "biu":
            return self.check(np.array_equal(a, b), "metric_exact:" + label)
        difference = float(np.max(np.abs(a.astype(float) - b.astype(float))))
        self.max_metric_difference = max(self.max_metric_difference, difference)
        return self.check(np.allclose(a, b, rtol=2e-12, atol=2e-12, equal_nan=False),
                          "metric_numeric:" + label)

    def file(self, path, expected, label):
        self.must(not path.is_symlink() and stat.S_ISREG(path.stat().st_mode),
                  "regular_file:" + label)
        observed = {"bytes": path.stat().st_size, "sha256": digest(path)}
        if isinstance(expected, str):
            expected = {"sha256": expected}
        self.must(all(observed[k] == v for k, v in expected.items()), "file_hash:" + label)
        self.files[path] = (label, observed)
        return observed

    def npz(self, path, metadata, label):
        with np.load(path, allow_pickle=False) as archive:
            self.must(len(archive.files) == len(set(archive.files)), "array_keys:" + label)
            if metadata is not None:
                self.must(set(archive.files) == set(metadata), "array_keys:" + label)
            data = {key: archive[key] for key in archive.files}
        for key, value in data.items():
            if metadata is not None:
                self.must(value.dtype.kind in "biuf" and np.isfinite(value).all(),
                          "finite_array:" + label + "/" + key)
                self.must(array_record(value) == metadata[key], "array_hash:" + label + "/" + key)
                self.array_count += 1
            elif value.dtype.kind in "biuf":
                self.must(np.isfinite(value).all(), "finite_array:" + label + "/" + key)
        return data

    def token(self, a, shape, label):
        self.must(a.dtype == np.int64 and a.shape == shape
                  and np.all((a >= 0) & (a < 50304)), "token_contract:" + label)


def metrics(old, new, labels):
    p, q = log_softmax(old), log_softmax(new)
    index = np.arange(len(labels))
    a, b = -p[index, labels], -q[index, labels]
    delta, change = new.astype(np.float64) - old.astype(np.float64), b - a
    kl = np.sum(np.exp(p) * (p - q), axis=1, dtype=np.float64)
    drift = np.max(np.abs(delta), axis=1)
    return {"rows": len(labels), "parent_nll": a.tolist(), "candidate_nll": b.tolist(),
            "parent_mean_nll": float(a.mean()), "candidate_mean_nll": float(b.mean()),
            "nll_changes": change.tolist(), "mean_nll_change": float(change.mean()),
            "max_abs_nll_change": float(np.max(np.abs(change))), "forward_kl": kl.tolist(),
            "mean_forward_kl": float(kl.mean()), "row_max_logit_drift": drift.tolist(),
            "max_logit_drift": float(drift.max()), "parent_top1": old.argmax(1).tolist(),
            "candidate_top1": new.argmax(1).tolist(),
            "top1_changes": int(np.count_nonzero(old.argmax(1) != new.argmax(1)))}, delta


def prefixes(audit, data, prompt, sequence, label):
    flat, offsets = data["prefix_flat"], data["prefix_offsets"]
    n = len(sequence)
    audit.token(flat, (n * 128 + n * (n - 1) // 2,), label + "/flat")
    audit.must(offsets.dtype == np.int64 and offsets.shape == (n + 1,), "prefix:" + label + "/shape")
    wanted = np.concatenate(([0], np.cumsum(128 + np.arange(n))))
    audit.must(np.array_equal(offsets, wanted), "prefix:" + label + "/offsets")
    for row in range(n):
        audit.check(np.array_equal(flat[offsets[row]:offsets[row + 1]],
                                   np.concatenate((prompt, sequence[:row]))), "prefix:" + label + "/" + str(row))


def rollout(audit, data, record, prompt, targets, edited):
    label = "field_greedy" if edited else "baseline_greedy"
    generated = data["generated"]
    n = len(generated)
    audit.must(1 <= n <= 33, "rollout:" + label + "/length")
    audit.token(generated, (n,), label + "/generated")
    prefixes(audit, data, prompt, generated, label)
    logits = data["candidate_logits" if edited else "parent_logits"]
    audit.check(np.array_equal(logits.argmax(axis=1), generated), "rollout:" + label + "/argmax")
    audit.check(not np.any(generated[:-1] == 0), "rollout:" + label + "/no_early_eos")
    stop = "eos" if generated[-1] == 0 else "maximum_steps"
    audit.check(stop == "eos" or n == 33, "rollout:" + label + "/stop")
    audit.check(record["trace"]["stopped_on"] == stop and record["trace"]["steps"] == n
                and record["trace"]["maximum_steps"] == 33, "rollout:" + label + "/trace")
    exact = bool(np.array_equal(generated, targets))
    audit.check(record["generated_tokens"] == generated.tolist()
                and record["exact_sequence_including_eos"] == exact, "rollout:" + label + "/record")
    return {"steps": n, "stopped_on": stop, "exact_sequence_including_eos": exact,
            "saved_prefixes_replayed": n, "full_vocabulary_argmax_recomputed": n,
            "generated_tokens": generated.tolist()}


def verify(args, audit, out):
    inp, candidate_dir = args.input.resolve(), args.candidate_dir.resolve()
    family, study = inp.parents[2], inp.parents[3]
    audit.must(not args.output.resolve().is_relative_to(inp), "output:outside_input_tree")
    audit.file(inp / "PUBLIC_ARTIFACTS.json", PIN["public"], "PUBLIC_ARTIFACTS.json")
    public = json.loads((inp / "PUBLIC_ARTIFACTS.json").read_text())
    expected_names = set(public["files"]) | {"PUBLIC_ARTIFACTS.json"}
    audit.must({p.name for p in inp.iterdir()} == expected_names, "public:exact_allowlist")
    audit.must(len(public["files"]) == 16 and not public["unexpected_output_names"], "public:complete_16_files")
    for name, meta in public["files"].items():
        audit.must(Path(name).name == name, "public:relative_basename")
        audit.file(inp / name, meta, "public/" + name)
    audit.must(public["files"]["RESULTS.json"]["sha256"] == PIN["results"], "pin:results")
    r = json.loads((inp / "RESULTS.json").read_text())
    audit.file(inp.parent / "PROTOCOL.json", PIN["protocol"], "PROTOCOL.json")
    protocol = json.loads((inp.parent / "PROTOCOL.json").read_text())
    audit.must(r["protocol"] == protocol, "protocol:exact_identity")
    audit.must(protocol["path_floor"] == .95 and protocol["global_G"] == 18
               and protocol["candidate_array_sha256"] == PIN["candidate_array"], "protocol:frozen_gates")
    audit.must(set(r["panels"]) == set(PANELS), "public:seven_panel_names")
    for group in ("sources", "inputs"):
        for name, meta in r[group].items():
            audit.must(not Path(name).is_absolute() and ".." not in Path(name).parts, "relative_path:" + group)
            audit.file(study / name, meta, group + "/" + name)
    audit.file(candidate_dir / "RESULTS.json", PIN["candidate_result"], "candidate/RESULTS.json")
    audit.file(candidate_dir / "CANDIDATES.npz", PIN["candidate_file"], "candidate/CANDIDATES.npz")
    fit = json.loads((candidate_dir / "RESULTS.json").read_text())
    coeffs = audit.npz(candidate_dir / "CANDIDATES.npz", fit["candidate_artifact"]["arrays"], "candidate")
    coeff = coeffs["dense_mixed"]
    audit.must(array_record(coeff) == r["representation"]["array"]
               and array_record(coeff)["sha256"] == PIN["candidate_array"], "candidate:frozen_array")
    del coeffs
    field_path = family / "cloud_fit_v1/run_v1/FIELD.npz"
    audit.file(field_path, PIN["field"], "field/FIELD.npz")
    field = audit.npz(field_path, None, "geometry")
    centers, radii = field["centers"], field["radii2"]
    audit.must(centers.shape == (33, 128) and centers.dtype == np.float32
               and radii.shape == (33,) and radii.dtype == np.float64 and np.all(radii > 0), "geometry:contract")
    centers = centers.astype(np.float64)
    norms = np.sum(centers * centers, axis=1, dtype=np.float64)
    audit.must(np.all(norms > 0), "geometry:positive_norms")
    for key, value in (("centers", centers), ("radii2", radii), ("norms2", norms)):
        audit.check(array_record(value) == r["geometry_after"][key], "geometry:record_" + key)
    artifacts = {"EVALUATION_INPUTS.npz": r["evaluation_inputs"],
                 "FUTURE64_INPUTS.npz": r["future_panel_provenance"]["saved_inputs"]}
    observations = dict(r["panels"], teacher=r["teacher"], field_greedy=r["field_greedy"])
    artifacts.update({name + ".npz": record["arrays"] for name, record in observations.items()})
    artifacts["baseline_greedy.npz"] = r["baseline_greedy"]["arrays"]
    audit.must(set(artifacts) == {k for k in public["files"] if k.endswith(".npz")}, "public:all_12_npz")
    for name, record in artifacts.items():
        audit.must(record["path"] == name and all(record[k] == public["files"][name][k]
                   for k in ("bytes", "sha256")), "artifact_link:" + name)
    evaluation = audit.npz(inp / "EVALUATION_INPUTS.npz", r["evaluation_inputs"]["arrays"], "evaluation")
    prompt, targets, writable = (evaluation[k] for k in ("prompt", "targets", "original_writable"))
    for key, shape in (("prompt", (128,)), ("targets", (33,)), ("original_writable", (28,))):
        audit.token(evaluation[key], shape, key)
    audit.must(targets[-1] == 0 and not np.any(targets[:-1] == 0)
               and np.array_equal(writable, np.unique(writable)), "evaluation:eos_and_writable")
    audit.check(np.array_equal(prompt, field["prompt"]) and np.array_equal(targets, field["targets"])
                and np.array_equal(targets, field["labels"]), "evaluation:field_task_identity")
    future = audit.npz(inp / "FUTURE64_INPUTS.npz", artifacts["FUTURE64_INPUTS.npz"]["arrays"], "future_inputs")
    samples = json.loads((inp / "FUTURE64_SAMPLES.json").read_text())
    provenance = r["future_panel_provenance"]
    audit.check(all(provenance[k] == v for k, v in samples.items()), "future:provenance_matches_samples")
    positions = future["label_positions"]
    audit.must(positions.dtype == np.int64 and positions.shape == (64,), "future:positions_shape")
    audit.check(positions.tolist() == samples["positions"] and np.all(positions >= 128)
                and np.all(positions < samples["population_positions"] + 128), "future:ordered_positions")
    audit.check(len(np.unique(positions)) == provenance["unique_sampled_positions"], "future:duplicates_count")
    reference = {"future_iid64": (future["contexts"], future["labels"])}
    old = audit.npz(study / "fresh64/data/OLD_INPUTS.npz", None, "old_inputs")
    audit.check(np.array_equal(prompt, old["case_03_prompt"])
                and np.array_equal(targets, old["case_03_target"]), "evaluation:old_task_identity")
    reference["protection16"] = (old["protection_contexts"], old["protection_labels"])
    reference["calibration64"] = (old["holdout_contexts"], old["holdout_labels"])
    mapping = {"transfer32": ("fresh64/data/OLD_TRANSFER_INPUTS.npz", "contexts", "labels"),
               "exposed_first64": ("fresh64/actual_v1/PARENT_STATISTICS.npz", "fresh64_contexts", "fresh64_labels"),
               "exposed_second64": ("direct_nll_actual_v1/actual_v1/NEXT64_INPUTS.npz", "contexts", "labels"),
               "exposed_third64": ("local_parameter_field_v1/rog_actual_v1/run_v1/actual_results/THIRD64_INPUTS.npz", "contexts", "labels")}
    for name, (path, xkey, ykey) in mapping.items():
        source = audit.npz(study / path, None, "reference/" + name)
        reference[name] = (source[xkey], source[ykey])
        if name == "exposed_first64":
            audit.check(np.array_equal(writable, source["writable"]), "evaluation:original_writable")
    summaries, routes = {}, {}
    for name, original in observations.items():
        data = audit.npz(inp / (name + ".npz"), original["arrays"]["arrays"], name)
        n = PANELS.get(name, 33)
        audit.must(data["hidden"].dtype == np.float32 and data["hidden"].shape == (n, 128), "hidden:" + name)
        for key in ("parent_logits", "candidate_logits"):
            audit.must(data[key].dtype == np.float32 and data[key].shape == (n, 50304), "full_logits:" + name + "/" + key)
        audit.token(data["labels"], (n,), name + "/labels")
        if name in reference:
            audit.token(data["contexts"], (n, 128), name + "/contexts")
            audit.check(np.array_equal(data["contexts"], reference[name][0])
                        and np.array_equal(data["labels"], reference[name][1]), "context_identity:" + name)
        old, new = data["parent_logits"], data["candidate_logits"]
        h = data["hidden"].astype(np.float64)
        difference = h[:, None, :] - centers[None, :, :]
        distance = np.sum(difference * difference, axis=2, dtype=np.float64)
        active = distance < radii[None, :]
        gates = np.where(active, (1.0 - distance / radii[None, :]) ** 2, 0.0)
        dots = np.sum(h[:, None, :] * centers[None, :, :], axis=2, dtype=np.float64)
        gain = gates * (dots / norms[None, :])
        audit.must(np.all(active.sum(axis=1) <= 1), "disjoint_support:" + name)
        for key, value in (("active", active.astype(np.uint8)), ("gates", gates), ("gain", gain), ("distance2", distance)):
            audit.check(words_equal(data[key], value), "routing_bitwise:" + name + "/" + key)
        rebuilt = old.copy()
        rows, cells = np.nonzero(active)
        rebuilt[rows] = (old[rows].astype(np.float64) + gain[rows, cells, None] * coeff[cells]).astype(np.float32)
        audit.check(words_equal(rebuilt, new), "output_reconstruction:" + name)
        m, delta = metrics(old, new, data["labels"])
        zero = ~active.any(axis=1)
        changed = np.any(old.view(np.uint32) != new.view(np.uint32), axis=1)
        oscillation = delta.max(axis=1) - delta.min(axis=1)
        m.update(active_rows=int(np.count_nonzero(~zero)), active_cells=int(active.sum()),
                 zero_gate_rows=int(zero.sum()), zero_gate_bitwise_equal=words_equal(old[zero], new[zero]),
                 changed_rows=int(changed.sum()), changed_inactive_rows=int(np.count_nonzero(changed & zero)),
                 risk_half_mean_squared_full_logits=float(np.sum(delta * delta) / (2 * n)),
                 risk_half_mean_squared_original_28_columns=float(np.sum(delta[:, writable] ** 2) / (2 * n)),
                 row_effective_oscillation=oscillation.tolist(), maximum_effective_oscillation=float(oscillation.max()),
                 minimum_distance2_over_radius2=float(np.min(distance / radii[None, :])))
        for key, value in m.items():
            audit.compare(value, original[key], name + "/" + key)
        for key, array in (("full_logits", new), ("full_parent_logits", old)):
            audit.check(array_record(array) == original[key], "logit_metadata:" + name + "/" + key)
        summaries[name] = {k: v for k, v in m.items() if not isinstance(v, list)}
        routes[name] = {"rows": n, "active_rows": int((~zero).sum()), "inactive_rows": int(zero.sum()),
                        "routing_arrays_rebuilt": 4, "output_words_rebuilt": int(new.size)}
        if name == "teacher":
            audit.must(np.array_equal(data["labels"], targets), "teacher:labels")
            prefixes(audit, data, prompt, targets, "teacher")
            for key, logits, floor in (("path", new, .95), ("design_951_path", new, .951), ("parent_path", old, .95)):
                logs = log_softmax(logits)[np.arange(33), targets]
                logp = float(logs.sum())
                probability = math.exp(logp)
                value = {"teacher_target_log_probabilities": logs.tolist(), "teacher_path_log_probability": logp,
                         "teacher_path_probability": probability, "strict_path_floor_passed": logp >= math.log(floor) and probability >= floor,
                         "teacher_top1": logits.argmax(1).tolist(), "no_probability_tolerance_or_buffer": True}
                for metric, observed in value.items():
                    audit.compare(observed, original[key][metric], "teacher/" + key + "/" + metric)
                summaries[name][key] = value
            summaries[name]["all_target_top1"] = bool(np.array_equal(new.argmax(1), targets))
        elif name == "field_greedy":
            audit.check(np.array_equal(data["labels"], data["generated"]), "rollout:field_labels")
            out["field_greedy"] = rollout(audit, data, original, prompt, targets, True)
    baseline = audit.npz(inp / "baseline_greedy.npz", artifacts["baseline_greedy.npz"]["arrays"], "baseline_greedy")
    lb = len(baseline["generated"])
    audit.must(baseline["parent_logits"].dtype == np.float32 and baseline["parent_logits"].shape == (lb, 50304)
               and baseline["hidden"].dtype == np.float32 and baseline["hidden"].shape == (lb, 128), "baseline:full_contract")
    out["baseline_greedy"] = rollout(audit, baseline, r["baseline_greedy"], prompt, targets, False)
    bm, _ = metrics(baseline["parent_logits"], baseline["parent_logits"], baseline["generated"])
    for key, value in bm.items():
        audit.compare(value, r["baseline_greedy"]["metrics"][key], "baseline_greedy/" + key)
    out["panels_and_teacher"] = summaries
    out["complete_array_reconstruction"] = routes
    p, t = summaries["protection16"], summaries["teacher"]
    risk = {}
    for suffix in ("full_logits", "original_28_columns"):
        key = "risk_half_mean_squared_" + suffix
        risk[suffix] = (64 * summaries["calibration64"][key] + 32 * summaries["transfer32"][key]) / 96
        audit.compare(risk[suffix], r["old96_" + key], "old96/" + suffix)
    out["old96_risk"] = risk
    scientific = {"teacher_path_probability_at_least_original_floor": t["path"]["strict_path_floor_passed"],
        "teacher_target_is_full_vocabulary_top1": t["all_target_top1"],
        "protection_full_logit_drift": p["max_logit_drift"] <= protocol["protection_max_logit_drift"],
        "protection_max_abs_nll_change": p["max_abs_nll_change"] <= protocol["protection_max_abs_nll_change"],
        "protection_top1_unchanged": p["top1_changes"] == 0,
        "old96_original_28_column_risk": risk["original_28_columns"] <= protocol["old96_risk_half_mean_squared"],
        "old96_additional_full_vocabulary_risk": risk["full_logits"] <= protocol["old96_risk_half_mean_squared"],
        "all_zero_gate_rows_bitwise_equal": all(m["zero_gate_bitwise_equal"] for m in summaries.values()),
        "all_full_vocabulary_logits_retained": True,
        "observed_native_oscillation_within_frozen_G": all(m["maximum_effective_oscillation"] <= protocol["global_G"] for m in summaries.values()),
        "field_free_greedy_exact_including_eos": out["field_greedy"]["exact_sequence_including_eos"]}
    scientific.update({name + "_mean_nll_increase": summaries[name]["mean_nll_change"] <= protocol["panel_mean_nll_increase"] for name in PANELS})
    for key, value in scientific.items():
        audit.check(value, "scientific_gate:" + key)
        audit.check(value == r["checks"][key], "scientific_record:" + key)
    out["recomputed_scientific_gates"] = scientific
    lf = out["field_greedy"]["steps"]
    counts = {"model_and_head_calls": 116 + lb + lf, "model_prompts": 401 + lb + lf,
              "input_tokens": 51856 + 128 * lb + lb * (lb - 1) // 2 + 128 * lf + lf * (lf - 1) // 2,
              "field_calls": 8 + lf, "field_rows": 401 + lf,
              "future_model_batch_size": 1, "old_panel_model_batch_size": 16}
    audit.check(counts == r["expected_complete_counts"], "counts:formula_record")
    for key, value in r["model_counts"].items():
        expected = counts["input_tokens" if key.startswith("input_tokens") else "model_prompts" if key.startswith("prompts") else "model_and_head_calls"]
        audit.check(value == expected, "counts:" + key)
    for key, value in (("calls_started", 8 + lf), ("calls_completed", 8 + lf),
                       ("rows_started", 401 + lf), ("rows_completed", 401 + lf), ("failed_calls", 0)):
        audit.check(r["field_cost"][key] == value, "counts:field_" + key)
    out["saved_counter_consistency"] = counts
    out["reported_live_checks_not_reexecuted"] = {k: v for k, v in r["checks"].items() if k not in scientific}
    out["original_run_record"] = {k: r[k] for k in ("completed", "all_scientific_checks", "manifest_sha256", "wall_seconds", "cpu_seconds")}
    for path, (label, before) in audit.files.items():
        audit.check(path.stat().st_size == before["bytes"] and digest(path) == before["sha256"], "readback_unchanged:" + label)
    out["evidence"] = {"public_manifest_sha256": PIN["public"], "original_results_sha256": PIN["results"],
        "public_files": len(public["files"]), "public_npz": len(artifacts), "arrays_hash_checked": audit.array_count,
        "pinned_files_checked_before_and_after": len(audit.files), "public_bytes": sum(m["bytes"] for m in public["files"].values()),
        "dense_observation_rows": sum(v["rows"] for v in routes.values()), "baseline_rows": lb,
        "all_candidate_output_words_rebuilt": sum(v["output_words_rebuilt"] for v in routes.values())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--candidate-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    start, cpu = time.monotonic(), time.process_time()
    audit = Audit()
    out = {"schema": "pft.dense-actual.independent-complete-readback.0bf8.v1", "completed": False,
           "scope": "New complete saved-array recomputation, not a new model experiment or a fresh certification of original live process state.",
           "no_model_load": True, "no_fit": True, "no_sampling": True, "no_original_metric_imports": True,
           "limits": ["Saved prefixes and logits do not independently prove the original process avoided target access.",
                      "Counter consistency is verified against saved row counts; historical call events are not replayed.",
                      "No independent audit of entropy, corpus tokenization, original event timing or live model memory.",
                      "Observed oscillation is checked against frozen G=18; the global bound proof is not redone here.",
                      "No population guarantee, historical-weight recovery, decentralized speedup or full-model training claim."],
           "software": {"python": sys.version.split()[0], "numpy": np.__version__},
           "script_sha256": digest(Path(__file__)), "metric_comparison_rtol": 2e-12, "metric_comparison_atol": 2e-12,
           "acceptance_threshold_relaxation": 0}
    try:
        verify(args, audit, out)
        out["completed"] = True
    except Exception as exc:
        out["failure"] = {"type": type(exc).__name__, "check": str(exc) if isinstance(exc, CheckFailure) else "internal_verification_error"}
    out.update(all_independent_checks_passed=out["completed"] and not audit.failed,
               checks_by_group=audit.counts, failed_checks=audit.failed,
               maximum_diagnostic_difference=audit.max_metric_difference,
               wall_seconds=time.monotonic() - start, cpu_seconds=time.process_time() - cpu,
               maximum_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(out, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps({k: out[k] for k in ("completed", "all_independent_checks_passed", "failed_checks", "wall_seconds")}))
    return 0 if out["all_independent_checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
