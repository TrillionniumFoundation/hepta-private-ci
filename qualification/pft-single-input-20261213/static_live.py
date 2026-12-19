"""Run the frozen static-head protocol with actual FP32 parameter installation.

Only byte-pinned R1 training observations enter fitting. Calibration selects
once before new test forwards. The frozen R1 field replay never changes this fit.
"""

from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import time

import numpy as np
import torch
import torch.nn.functional as functional
from threadpoolctl import threadpool_info, threadpool_limits

from field import ConditionalField, digest_array
from live import (CALIBRATION, CODES, EXPECTED, KEYS, TEST, TRAIN, Observer,
                  file_sha, load_model, negative_panel, progress, rollout, save_json)
import static_head


NEW_TEST = [
    "Fill the registry value for identifier {key}. The stored pair of words is",
    "Which two words are linked to the archive entry named {key}? Code:",
    "Retrieve the registered phrase for {key}, with no explanation:",
    "Archive lookup request: {key}. Registered two-word response:",
]
RANKS = (0, 4, 16)
RHOS = (1e-6, 1e-3, 1e-1)
NEGATIVE_STEPS = 12
INPUT_SHA256 = {
    "fresh_training.npz": "7d4ea6b231b9a4e231609d6de5c98d31232913ea186f2c5d6d2860f729968b82",
    "r1_results.json": "cf436a6768d6327909137b4fbe057e758f3499bb7c194cace1b6e3883c04efd9",
    "r1_selection.json": "d0c4cec7ffabe9b287824fd7cd83c37756ff2aed2a568d428735f95f19f4cee7",
    "r1_task.json": "a1104fd2fa118af1c457d97798077f72163ed327e5b8404ecab1f587da32c4a1",
}
SOURCE_FILES = ("field.py", "live.py", "static_head.py", "static_live.py",
                "STATIC_HEAD_PROTOCOL.md")


def synchronize(model):
    if model.device.type == "cuda":
        torch.cuda.synchronize(model.device)


def words_equal(a, b):
    """Compare actual FP32 words, including signed zero."""
    a, b = np.ascontiguousarray(a), np.ascontiguousarray(b)
    return (a.dtype == np.float32 and b.dtype == np.float32 and a.shape == b.shape
            and np.array_equal(a.view(np.uint32), b.view(np.uint32)))


def head_sha(model):
    return hashlib.sha256(model.embed_out.weight.detach().cpu().numpy().tobytes()).hexdigest()


class SingleObserver(Observer):
    """Every physical backbone invocation receives exactly one sequence."""

    def __call__(self, sequences):
        hidden, logits = [], []
        for sequence in sequences:
            h, z = super().__call__([sequence])
            hidden.append(h)
            logits.append(z)
        return np.vstack(hidden), np.vstack(logits)


class HeadInstallation:
    def __init__(self, model, classes):
        self.model = model
        if model.embed_out.weight.dtype != torch.float32 or model.embed_out.bias is not None:
            raise ValueError("This protocol requires the parent FP32 bias-free output matrix")
        self.classes = np.asarray(classes, dtype=np.int64)
        self.indices = torch.as_tensor(self.classes, device=model.device, dtype=torch.long)
        self.parent_weight = model.embed_out.weight.detach().clone()
        self.parent_rows = self.parent_weight.index_select(0, self.indices).cpu().numpy().copy()
        self.parent_sha256 = head_sha(model)
        self.active = None
        self.events = []

    @torch.no_grad()
    def install(self, name, rows, context):
        if self.active is not None:
            raise RuntimeError("Candidate installation attempted without parent restoration")
        rows = np.ascontiguousarray(rows)
        if rows.dtype != np.float32 or rows.shape != self.parent_rows.shape or not np.isfinite(rows).all():
            raise ValueError("Invalid installed FP32 rows")
        synchronize(self.model)
        begin = time.perf_counter()
        values = torch.as_tensor(rows, device=self.model.device)
        self.active = name
        self.model.embed_out.weight.index_copy_(0, self.indices, values)
        synchronize(self.model)
        copy_seconds = time.perf_counter()-begin
        readback = self.model.embed_out.weight.index_select(0, self.indices).cpu().numpy().copy()
        if not words_equal(readback, rows):
            raise RuntimeError("Actual head rows differ from the proposed FP32 words")
        actual_sha = head_sha(self.model)
        self.events.append(dict(operation="install", candidate=name, context=context,
                                copy_seconds=copy_seconds, seconds=time.perf_counter()-begin,
                                exact_fp32_words=True, installed_rows_sha256=digest_array(readback),
                                full_head_sha256=actual_sha))
        return actual_sha

    @torch.no_grad()
    def restore(self, context):
        previous = self.active
        synchronize(self.model)
        begin = time.perf_counter()
        self.model.embed_out.weight.index_copy_(
            0, self.indices, self.parent_weight.index_select(0, self.indices))
        synchronize(self.model)
        copy_seconds = time.perf_counter()-begin
        readback = self.model.embed_out.weight.index_select(0, self.indices).cpu().numpy().copy()
        if not words_equal(readback, self.parent_rows):
            raise RuntimeError("Parent FP32 row restoration failed")
        self.active = None
        self.events.append(dict(operation="restore", candidate=previous, context=context,
                                copy_seconds=copy_seconds, seconds=time.perf_counter()-begin,
                                exact_fp32_words=True, restored_rows_sha256=digest_array(readback)))

    @contextmanager
    def using(self, name, rows, context):
        if self.active is not None:
            raise RuntimeError("Overlapping head contexts")
        if name == "parent":
            yield
            return
        try:
            self.install(name, rows, context)
            yield
        finally:
            if self.active is not None:
                self.restore(context)

    def verify_parent(self):
        if self.active is not None:
            raise RuntimeError("A static candidate remains installed")
        restored = head_sha(self.model)
        if restored != self.parent_sha256:
            raise RuntimeError("Full head hash did not return to the original parent")
        return restored


@torch.no_grad()
def scores_from_hidden(model, hidden, weight=None):
    """Actual FP32 output operations with the Observer's batch maximum of 16."""
    result = []
    for offset in range(0, len(hidden), 16):
        h = torch.as_tensor(np.ascontiguousarray(hidden[offset:offset+16]),
                            dtype=torch.float32, device=model.device)
        z = model.embed_out(h) if weight is None else functional.linear(h, weight)
        result.append(z.cpu().numpy().copy())
    return np.vstack(result)


def distribution_delta(parent, candidate):
    """All-vocabulary score change and KL(parent || candidate), per row."""
    parent = np.asarray(parent, dtype=np.float64)
    candidate = np.asarray(candidate, dtype=np.float64)
    if (parent.shape != candidate.shape or not np.isfinite(parent).all()
            or not np.isfinite(candidate).all()):
        raise ValueError("Invalid score comparison")
    lp = parent-parent.max(axis=1, keepdims=True)
    lp -= np.log(np.exp(lp).sum(axis=1, keepdims=True))
    lq = candidate-candidate.max(axis=1, keepdims=True)
    lq -= np.log(np.exp(lq).sum(axis=1, keepdims=True))
    raw_kl = np.sum(np.exp(lp)*(lp-lq), axis=1)
    kl = np.maximum(raw_kl, 0.0)
    maximum = np.max(np.abs(candidate-parent), axis=1)
    parent_top1, current_top1 = parent.argmax(axis=1), candidate.argmax(axis=1)
    return dict(n=len(parent), top1_changes=int(np.sum(parent_top1 != current_top1)),
                all_vocabulary_max_abs=float(maximum.max()), per_row_max_abs=maximum.tolist(),
                parent_top1=parent_top1.tolist(), candidate_top1=current_top1.tolist(),
                kl_direction="parent_to_candidate", mean_kl=float(kl.mean()),
                maximum_kl=float(kl.max()), per_row_kl=kl.tolist(),
                minimum_unclipped_kl=float(raw_kl.min()),
                comparison_physical_head_batch_maximum=16)


def positive_panel(observe, encoded, templates, targets, eos, arm=None):
    rows = []
    for prompts, template in zip(encoded, templates):
        row = rollout(observe, prompts, targets, eos, arm=arm)
        if arm is None:
            for key in ("wrong_with_intervention", "intervention_steps", "intervention_counts"):
                row.pop(key, None)
        row.update(template=template, prompt_ids=prompts)
        rows.append(row)
    return rows


def exact_count(rows):
    return int(sum(row["exact_to_eos"] for row in rows))


def first_difference(a, b):
    for index in range(max(len(a), len(b))):
        if index >= len(a) or index >= len(b) or a[index] != b[index]:
            return index
    return None


def sequence_comparison(reference, current):
    if len(reference) != len(current):
        raise ValueError("Sequence panels are not aligned")
    difference = [first_difference(a, b) for a, b in zip(reference, current)]
    return dict(n=len(reference), changed_sequences=sum(x is not None for x in difference),
                identical_sequences=sum(x is None for x in difference),
                first_differing_step_zero_based=difference)


def panel_comparison(reference, current):
    return sequence_comparison([a for row in reference for a in row["answers"]],
                               [a for row in current for a in row["answers"]])


def full_negative(observe, prompts, eos, parent_weight, arm=None):
    """Generate on this arm's own path; compare parent at that same prefix."""
    begin = time.perf_counter()
    seq = [list(p) for p in prompts]
    answers, traces = [[] for _ in seq], [[] for _ in seq]
    active = list(range(len(seq)))
    for step in range(NEGATIVE_STEPS):
        if not active:
            break
        h, actual = observe([seq[i] for i in active])
        if arm is None:
            parent = scores_from_hidden(observe.model, h, weight=parent_weight)
        else:
            parent = actual
            actual, _ = arm.apply(h, actual, first=step == 0)
        difference = distribution_delta(parent, actual)
        again = []
        for row, index in enumerate(active):
            token = int(difference["candidate_top1"][row])
            answers[index].append(token)
            seq[index].append(token)
            traces[index].append(dict(
                step_zero_based=step, generated_token=token,
                parent_top1_at_same_prefix=int(difference["parent_top1"][row]),
                top1_changed_at_same_prefix=token != difference["parent_top1"][row],
                all_vocabulary_max_abs=difference["per_row_max_abs"][row],
                kl_parent_to_candidate=difference["per_row_kl"][row]))
            if token != eos:
                again.append(index)
        active = again
    flat = [row for trace in traces for row in trace]
    return dict(n=len(prompts), maximum_generated_tokens=NEGATIVE_STEPS,
                prompt_ids=prompts, answers=answers, step_traces=traces,
                eos_terminated=sum(bool(a) and a[-1] == eos for a in answers),
                generated_tokens=sum(map(len, answers)),
                top1_changes_at_same_prefix=sum(r["top1_changed_at_same_prefix"] for r in flat),
                all_vocabulary_max_abs=max(r["all_vocabulary_max_abs"] for r in flat),
                mean_step_kl_parent_to_candidate=float(np.mean(
                    [r["kl_parent_to_candidate"] for r in flat])),
                maximum_step_kl_parent_to_candidate=max(r["kl_parent_to_candidate"] for r in flat),
                comparison="counterfactual_parent_head_at_each_actual_current_prefix",
                physical_backbone_batch_maximum=16, seconds=time.perf_counter()-begin)


def installed_rows(weights, basis, parent_rows):
    # B has shape d x q. Q is symmetric: projecting B.T is exactly (Q B).T.
    delta = static_head.project(np.asarray(weights, dtype=np.float64).T, basis)
    return (parent_rows.astype(np.float64)+delta).astype(np.float32), delta


def frozen_r1_field(observed, r1):
    """Reconstruct rank zero without fitting or recomputing its archived L."""
    report = r1["fields"]["field_r0"]
    candidate = ConditionalField.__new__(ConditionalField)
    candidate.rank = 0
    candidate.basis = np.empty((0, observed["hidden"].shape[1]), dtype=np.float64)
    candidate.labels = np.asarray(observed["labels"], dtype=np.int64)
    candidate.gaps = np.asarray(observed["gaps"], dtype=np.float64)
    candidate.classes = np.unique(candidate.labels)
    candidate.anchors = candidate.project(observed["hidden"])
    candidate.lipschitz = float(report["lipschitz"])
    candidate.report = dict(report)
    hashes = dict(basis_sha256=digest_array(candidate.basis),
                  anchors_sha256=digest_array(candidate.anchors),
                  targets_sha256=digest_array(np.column_stack([candidate.labels, candidate.gaps])))
    if report["rank"] != 0 or candidate.lipschitz <= 0 or not np.isfinite(candidate.lipschitz):
        raise ValueError("Invalid frozen R1 rank-zero definition")
    for name, actual in hashes.items():
        if actual != report[name]:
            raise ValueError("R1 frozen rank-zero identity mismatch: " + name)
    return candidate, dict(**hashes, lipschitz=candidate.lipschitz,
                           hashes_match_r1=True, refitted=False,
                           role="repeated_execution_check_not_new_generalization_evidence")


def main():
    started = time.perf_counter()
    initial_cwd = Path.cwd()
    source = Path(__file__).resolve().parent
    if Path("static_results.json").exists() or Path("static_selection.json").exists():
        raise RuntimeError("Static output already exists; refusing to mix executions")
    source_hashes = {name: file_sha(source/name) for name in SOURCE_FILES}
    input_hashes = {name: file_sha(source/name) for name in INPUT_SHA256}
    if input_hashes != INPUT_SHA256:
        raise RuntimeError("Pinned R1 input bytes differ")
    r1 = json.loads((source/"r1_results.json").read_text())
    r1_task = json.loads((source/"r1_task.json").read_text())
    for name in ("field.py", "live.py"):
        if source_hashes[name] != r1["source_sha256"][name]:
            raise RuntimeError("The original R1 implementation was changed: " + name)
    for name, expected in (("keys", KEYS), ("codes", CODES), ("train", TRAIN),
                           ("calibration", CALIBRATION), ("test", TEST)):
        if r1_task[name] != expected:
            raise RuntimeError("R1 task identity mismatch: " + name)
    for stage in ("train", "calibration", "test"):
        if r1_task["negatives"][stage] != negative_panel(stage):
            raise RuntimeError("R1 negative panel identity mismatch: " + stage)
    begin = time.perf_counter()
    with np.load(source/"fresh_training.npz", allow_pickle=False) as archive:
        observed = {name: archive[name].copy() for name in archive.files}
    training_load_seconds = time.perf_counter()-begin
    if len(observed["hidden"]) != 244 or len(observed["negative_hidden"]) != 24:
        raise ValueError("The protocol requires 244 positive and 24 negative training states")
    if not all(np.isfinite(value).all() for value in observed.values()):
        raise ValueError("Non-finite training observation")
    replay_field, replay_identity = frozen_r1_field(observed, r1)
    model, tokenizer, environment = load_model()
    if environment["model_files"] != EXPECTED or environment["model_files"] != r1["environment"]["model_files"]:
        raise RuntimeError("The checkpoint or tokenizer differs from R1")
    if environment["parent_head_sha256"] != r1["environment"]["parent_head_sha256"]:
        raise RuntimeError("The loaded parent head differs from R1")
    encode = lambda text: tokenizer.encode(text, add_special_tokens=False).ids
    targets = [encode(" "+code)+[model.config.eos_token_id] for code in CODES]
    if targets != r1_task["target_ids"]:
        raise RuntimeError("Target tokenization differs from R1")
    eos = int(model.config.eos_token_id)
    expected_labels = np.asarray([token for _ in TRAIN for goal in targets for token in goal])
    if not np.array_equal(observed["labels"], expected_labels):
        raise ValueError("Training label order differs from the frozen task")
    encode_panel = lambda templates: [[encode(t.format(key=key)) for key in KEYS]
                                      for t in templates]
    encoded_cal, encoded_test = encode_panel(CALIBRATION), encode_panel(NEW_TEST)
    encoded_r1_test = encode_panel(TEST)
    negative_cal = [encode(text) for text in negative_panel("calibration")]
    negative_test = [encode(text) for text in negative_panel("test")]
    task = dict(keys=KEYS, codes=CODES, target_ids=targets,
                training_templates=TRAIN, calibration_templates=CALIBRATION,
                new_test_templates=NEW_TEST, r1_replay_templates=TEST,
                negative_prompts={"calibration": negative_panel("calibration"),
                                  "test": negative_panel("test")},
                positive_generation_cap=max(map(len, targets))+2,
                negative_generation_cap=NEGATIVE_STEPS, decoding="greedy_including_eos")
    task_hash = hashlib.sha256(json.dumps(task, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    observe, single = Observer(model), SingleObserver(model)
    classes = np.unique(observed["labels"]).astype(np.int64)
    installation = HeadInstallation(model, classes)
    if installation.parent_sha256 != environment["parent_head_sha256"]:
        raise RuntimeError("Parent head changed before candidate fitting")
    candidates, reports, artifacts = {}, {}, {}
    timing = dict(reused_training_input_load_seconds=training_load_seconds,
                  current_feature_acquisition_seconds=0.0,
                  current_feature_acquisition="reused_exact_training_only_R1_observations",
                  model_download_and_load_seconds=environment["model_load_seconds"])
    progress("static_model_ready", environment=environment)
    try:
        with threadpool_limits(limits=1, user_api="blas"):
            numerical_threads = [{key: item.get(key) for key in
                                  ("user_api", "internal_api", "num_threads", "version", "prefix")}
                                 for item in threadpool_info()]
            if any(item["num_threads"] != 1 for item in numerical_threads if item["user_api"] == "blas"):
                raise RuntimeError("BLAS thread count is not one")
            begin = time.perf_counter()
            _, singular, basis_all = np.linalg.svd(observed["nuisance"].astype(np.float64),
                                                  full_matrices=False)
            timing["shared_nuisance_svd_seconds"] = time.perf_counter()-begin
            effective_rank = int(np.sum(singular > max(observed["nuisance"].shape)
                                         * np.finfo(float).eps * singular[0]))
            if max(RANKS) > effective_rank:
                raise ValueError("Predeclared nuisance rank exceeds training support")
            original_hidden = np.vstack([observed["hidden"], observed["negative_hidden"]]).astype(np.float64)
            for rank in RANKS:
                for rho in RHOS:
                    name = f"static_r{rank}_rho{rho:g}"
                    begin = time.perf_counter()
                    x, target, alpha, basis, candidate_classes = static_head.problem(
                        observed, rank, rho, basis_all=basis_all)
                    construction_seconds = time.perf_counter()-begin
                    if not np.array_equal(candidate_classes, classes):
                        raise RuntimeError("Candidate output dictionaries differ")
                    begin = time.perf_counter()
                    weights = static_head.direct(x, target, alpha)
                    solve_seconds = time.perf_counter()-begin
                    rows, delta = installed_rows(weights, basis, installation.parent_rows)
                    actual_delta = rows.astype(np.float64)-installation.parent_rows.astype(np.float64)
                    installed_error = original_hidden@actual_delta.T-target
                    artifact = name+".npz"
                    np.savez_compressed(artifact, classes=classes, installed_rows=rows)
                    artifacts[artifact] = file_sha(artifact)
                    report = dict(rank=rank, rho=rho, alpha=alpha,
                                  projected_shape=list(x.shape), target_shape=list(target.shape),
                                  observed_nuisance_rank=effective_rank,
                                  problem_construction_seconds=construction_seconds,
                                  direct_solve_seconds=solve_seconds,
                                  relative_residual=static_head.residual(x, target, alpha, weights),
                                  objective=static_head.objective(x, target, alpha, weights),
                                  correction_target_residual_frobenius=float(np.linalg.norm(x@weights-target)),
                                  ideal_delta_frobenius=float(np.linalg.norm(delta)),
                                  installed_delta_frobenius=float(np.linalg.norm(actual_delta)),
                                  installed_original_feature_target_error=float(np.linalg.norm(installed_error)),
                                  installed_original_feature_objective=float(
                                      (np.sum(installed_error**2)+alpha*np.sum(actual_delta**2))/2),
                                  installed_nuisance_leak_frobenius=float(np.linalg.norm(actual_delta@basis.T)),
                                  basis_sha256=digest_array(basis), weights_f64_sha256=digest_array(weights),
                                  ideal_delta_sha256=digest_array(delta), classes_sha256=digest_array(classes),
                                  installed_rows_sha256=digest_array(rows),
                                  artifact=artifact, artifact_sha256=artifacts[artifact])
                    candidates[name] = dict(rows=rows, weights=weights, basis=basis,
                                            x=x, target=target, alpha=alpha)
                    reports[name] = report
                    progress("static_candidate_fitted", candidate=name,
                             relative_residual=report["relative_residual"], objective=report["objective"])

            begin = time.perf_counter()
            parent_calibration = positive_panel(observe, encoded_cal, CALIBRATION, targets, eos)
            cal_hidden, cal_parent_logits = observe(negative_cal)
            parent_readback = distribution_delta(cal_parent_logits, scores_from_hidden(model, cal_hidden))
            calibration = {"parent": dict(generation=parent_calibration,
                                           exact_to_eos=exact_count(parent_calibration), negatives=parent_readback)}
            for name, candidate in candidates.items():
                with installation.using(name, candidate["rows"], "calibration"):
                    generation = positive_panel(observe, encoded_cal, CALIBRATION, targets, eos)
                    negative = distribution_delta(cal_parent_logits, scores_from_hidden(model, cal_hidden))
                    calibration[name] = dict(generation=generation,
                                              exact_to_eos=exact_count(generation), negatives=negative)
                    reports[name]["installed_full_head_sha256"] = installation.events[-1]["full_head_sha256"]
                progress("static_calibration", candidate=name,
                         exact=calibration[name]["exact_to_eos"], negative_top1_changes=negative["top1_changes"])
            timing["calibration_seconds_including_installation"] = time.perf_counter()-begin
            parent_exact = calibration["parent"]["exact_to_eos"]
            eligible = [name for name in candidates if calibration[name]["exact_to_eos"] > parent_exact
                        and calibration[name]["negatives"]["top1_changes"] == 0]
            selected = min(eligible, key=lambda name: (
                -calibration[name]["exact_to_eos"], reports[name]["installed_delta_frobenius"],
                reports[name]["rank"], -reports[name]["rho"])) if eligible else "parent"
            selection = dict(schema="hepta.pft.static-head.selection.v1", selected=selected,
                             eligible=eligible, parent_calibration_exact_to_eos=parent_exact,
                             rule="strict_parent_gain_and_zero_negative_top1_then_exact_norm_rank_larger_rho",
                             calibration=calibration, candidates=reports,
                             source_sha256=source_hashes, input_sha256=input_hashes,
                             candidate_artifact_sha256=dict(artifacts), task_sha256=task_hash,
                             parent_head_sha256=installation.parent_sha256,
                             frozen_unix=time.time(), observations_at_freeze=observe.counts(),
                             before_new_test_observations=True,
                             calibration_reused_from_r1_protocol=True,
                             calibration_is_success_evidence=False)
            save_json("static_selection.json", selection)
            selection_sha = file_sha("static_selection.json")
            progress("static_selection_frozen", selected=selected, sha256=selection_sha)

            first_new_test_unix = time.time()
            begin = time.perf_counter()
            results = {"new_test/parent": positive_panel(observe, encoded_test, NEW_TEST, targets, eos)}
            for name, candidate in candidates.items():
                with installation.using(name, candidate["rows"], "new_test_batched"):
                    results["new_test/"+name] = positive_panel(observe, encoded_test, NEW_TEST, targets, eos)
                progress("static_new_test", candidate=name,
                         exact=exact_count(results["new_test/"+name]), n=64)
            timing["all_candidate_new_test_seconds_including_installation"] = time.perf_counter()-begin

            physical_single = {}
            for label, name in (("parent", "parent"), ("selected", selected)):
                rows = None if name == "parent" else candidates[name]["rows"]
                before = single.counts()
                begin = time.perf_counter()
                with installation.using(name, rows, "physical_b1_"+label):
                    generation = positive_panel(single, encoded_test, NEW_TEST, targets, eos)
                counts = {key: single.counts()[key]-value for key, value in before.items()}
                if counts["batches"] != counts["prefixes"]:
                    raise RuntimeError("Physical single-input execution used a larger batch")
                physical_single[label] = dict(candidate=name, generation=generation,
                                              physical_backbone_batch_size=1, observations=counts,
                                              comparison_to_batched=panel_comparison(
                                                  results["new_test/"+name], generation),
                                              seconds_including_installation=time.perf_counter()-begin)

            full_negatives = {}
            for label, name in (("parent", "parent"), ("selected", selected)):
                rows = None if name == "parent" else candidates[name]["rows"]
                with installation.using(name, rows, "full_negative_"+label):
                    full_negatives[label] = full_negative(observe, negative_test, eos, installation.parent_weight)
                full_negatives[label]["candidate"] = name
            full_negatives["selected"]["sequence_comparison_to_parent"] = sequence_comparison(
                full_negatives["parent"]["answers"], full_negatives["selected"]["answers"])

            benchmark_name = selected if selected != "parent" else "static_r0_rho0.001"
            benchmark_candidate = candidates[benchmark_name]
            begin = time.perf_counter()
            timed_direct, cg_weights, numerical = static_head.compare_solvers(
                benchmark_candidate["x"], benchmark_candidate["target"],
                benchmark_candidate["alpha"], repeats=15)
            timing["paired_numerical_benchmark_seconds"] = time.perf_counter()-begin
            direct_rows, _ = installed_rows(timed_direct, benchmark_candidate["basis"], installation.parent_rows)
            cg_rows, _ = installed_rows(cg_weights, benchmark_candidate["basis"], installation.parent_rows)
            direct_same_as_fit = words_equal(direct_rows, benchmark_candidate["rows"])
            cg_artifact = "cg_"+benchmark_name+".npz"
            np.savez_compressed(cg_artifact, classes=classes, installed_rows=cg_rows)
            artifacts[cg_artifact] = file_sha(cg_artifact)
            with installation.using("cg_"+benchmark_name, cg_rows, "cg_new_test"):
                cg_generation = positive_panel(observe, encoded_test, NEW_TEST, targets, eos)
            if direct_same_as_fit:
                direct_generation = results["new_test/"+benchmark_name]
            else:
                with installation.using("timed_direct_"+benchmark_name, direct_rows, "timed_direct_new_test"):
                    direct_generation = positive_panel(observe, encoded_test, NEW_TEST, targets, eos)
            numerical.update(candidate=benchmark_name, fallback_because_parent_selected=selected == "parent",
                             blas_threads=numerical_threads, tolerance=1e-8, maximum_cg_iterations=4096,
                             shared_problem_construction_excluded=True,
                             timed_direct_matches_fitted_fp32_words=direct_same_as_fit,
                             cg_matches_timed_direct_fp32_words=words_equal(cg_rows, direct_rows),
                             differing_installed_fp32_words=int(np.sum(
                                 cg_rows.view(np.uint32) != direct_rows.view(np.uint32))),
                             maximum_installed_abs_difference=float(np.max(np.abs(
                                 cg_rows.astype(np.float64)-direct_rows.astype(np.float64)))),
                             cg_artifact=cg_artifact, cg_artifact_sha256=artifacts[cg_artifact],
                             cg_installed_rows_sha256=digest_array(cg_rows),
                             direct_installed_rows_sha256=digest_array(direct_rows),
                             cg_generation=cg_generation, direct_generation=direct_generation,
                             generation_comparison=panel_comparison(direct_generation, cg_generation),
                             whole_model_bp_comparison=False)

            # This old R1 panel is outside static fitting and calibration selection.
            before = single.counts()
            begin = time.perf_counter()
            replay_generation = positive_panel(single, encoded_r1_test, TEST, targets, eos, arm=replay_field)
            replay_single_counts = {key: single.counts()[key]-value for key, value in before.items()}
            if replay_single_counts["batches"] != replay_single_counts["prefixes"]:
                raise RuntimeError("R1 replay did not use physical batch one")
            replay_single_seconds = time.perf_counter()-begin
            replay_negative = full_negative(observe, negative_test, eos,
                                            installation.parent_weight, arm=replay_field)
            replay_negative["sequence_comparison_to_parent"] = sequence_comparison(
                full_negatives["parent"]["answers"], replay_negative["answers"])
            replay = dict(identity=replay_identity, physical_backbone_batch_size=1,
                          generation=replay_generation, observations=replay_single_counts,
                          physical_single_seconds=replay_single_seconds,
                          comparison_to_original_r1_batched=panel_comparison(
                              r1["results"]["test/field_r0"], replay_generation),
                          full_negatives=replay_negative, original_negative_prompts_reused=True,
                          fit_or_selection_changed=False, new_generalization_evidence=False)

        restored_sha = installation.verify_parent()
        if file_sha("static_selection.json") != selection_sha:
            raise RuntimeError("The frozen selection changed after test observation")
        if Path.cwd() != initial_cwd:
            raise RuntimeError("Worker changed provider artifact directory")
        timing.update(total_installation_seconds=sum(row["seconds"] for row in installation.events
                                                     if row["operation"] == "install"),
                      total_restoration_seconds=sum(row["seconds"] for row in installation.events
                                                    if row["operation"] == "restore"),
                      scope="stage totals include separately itemized installation where stated; do not sum overlaps")
        submitted_path = Path("submitted_source.json")
        submission = (dict(artifact="submitted_source.json", sha256=file_sha(submitted_path))
                      if submitted_path.exists() else None)
        report = dict(schema="hepta.pft.actual-static-head.v1", environment=environment,
                      task=task, task_sha256=task_hash, source_sha256=source_hashes,
                      input_sha256=input_hashes, submission_binding=submission,
                      selected=selected, selection_sha256=selection_sha,
                      first_new_test_unix=first_new_test_unix,
                      selected_before_new_test=selection["frozen_unix"] <= first_new_test_unix,
                      candidates=reports, calibration=calibration, results=results,
                      physical_single=physical_single, full_negatives=full_negatives,
                      matched_solver=numerical, frozen_r1_replay=replay,
                      candidate_artifact_sha256=artifacts, installation_events=installation.events,
                      parent_head_sha256=installation.parent_sha256,
                      restored_parent_head_sha256=restored_sha, exact_parent_restoration=True,
                      observations=dict(batched=observe.counts(), physical_single=single.counts()),
                      timing=timing, seconds=time.perf_counter()-started,
                      actual_static_parameter_installation=True,
                      conditional_logit_edit_used_for_static_candidates=False,
                      primary_new_test_exact_to_eos=exact_count(results["new_test/"+selected]),
                      parent_new_test_exact_to_eos=exact_count(results["new_test/parent"]),
                      whole_model_training=False, historical_weight_recovery=False,
                      production_adoption=False, actual_new_model_forward=True)
        save_json("static_results.json", report)
        progress("static_completed", selected=selected,
                 exact=report["primary_new_test_exact_to_eos"],
                 parent_exact=report["parent_new_test_exact_to_eos"], seconds=report["seconds"])
    finally:
        if installation.active is not None:
            installation.restore("final_exception_guard")
        installation.verify_parent()


if __name__ == "__main__":
    with threadpool_limits(limits=1, user_api="blas"):
        main()
