"""Execute the frozen token-choice field protocol without changing model weights."""

import hashlib
import json
from pathlib import Path
import time

import numpy as np
from threadpoolctl import threadpool_limits

from field import digest_array
from live import (CALIBRATION, CODES, EXPECTED, KEYS, TEST, TRAIN, Observer,
                  file_sha, load_model, negative_panel, progress, save_json)
from token_field import TokenField


RANKS = (0, 16, 64, 128, 183)
THRESHOLDS = (0.0, 0.5)
NEGATIVE_STEPS = 12
NEW_TEST = [
    "Complete this database lookup: key = {key}; two-word value =",
    "The registry entry identified by {key} stores which code? Reply:",
    "Provide the archived word pair associated with record {key}. Value:",
    "Consulting the archive for {key}, I find that its code reads",
]
INPUT_SHA256 = {
    "fresh_training.npz": "7d4ea6b231b9a4e231609d6de5c98d31232913ea186f2c5d6d2860f729968b82",
    "r1_results.json": "cf436a6768d6327909137b4fbe057e758f3499bb7c194cace1b6e3883c04efd9",
    "r1_task.json": "a1104fd2fa118af1c457d97798077f72163ed327e5b8404ecab1f587da32c4a1",
}
SOURCE_FILES = ("field.py", "live.py", "token_field.py", "token_live.py",
                "TOKEN_FIELD_PROTOCOL.md")
ADDITIVE_COUNTERS = ("calls", "rows", "accepted_rows", "changed_rows",
                     "rejected_nonfinite", "margin_failures", "routing_seconds")


def new_negative_panel():
    prompts = []
    for j, key in enumerate(KEYS):
        prompts.extend([
            f"Complete this database lookup: key = PX-{3601+19*j:04d}-Q; two-word value =",
            f"The string {key} labels a train carriage. Explain the journey:",
            f"Paragraph {j+501} describes the sound of rain on the",
            f"def count_letters_{j+500}(text):\n    answer = 0\n    for letter in text:\n        answer",
        ])
    for j, key in enumerate(KEYS):
        prompts.extend([
            f"The registry entry identified by PX-{4601+23*j:04d}-Q stores which code? Reply:",
            f"Write about brackets and hyphens using {key} as a typographic example:",
            f"A careful baker measured {j+3} cups of flour before",
            f"def safe_index_{j+500}(items, index):\n    if index < len(items):\n        return",
        ])
    if len(prompts) != 128 or len(set(prompts)) != 128:
        raise ValueError("The frozen negative panel must contain 128 distinct prompts")
    return prompts


def head_sha(model):
    return hashlib.sha256(model.embed_out.weight.detach().cpu().numpy().tobytes()).hexdigest()


class TimedObserver(Observer):
    def __init__(self, model):
        super().__init__(model)
        self.parent_forward_seconds = 0.0

    def __call__(self, sequences):
        begin = time.perf_counter()
        result = super().__call__(sequences)
        self.parent_forward_seconds += time.perf_counter()-begin
        return result

    def counts(self):
        return dict(**super().counts(), parent_forward_seconds=self.parent_forward_seconds)


class SingleObserver(TimedObserver):
    """Each underlying model call physically receives one sequence."""

    def __call__(self, sequences):
        hidden, logits = [], []
        for sequence in sequences:
            h, z = super().__call__([sequence])
            hidden.append(h)
            logits.append(z)
        return np.vstack(hidden), np.vstack(logits)


class ScoreRecorder:
    """Record already-computed scores without evaluating the field twice."""

    def __init__(self, field):
        self.base = field
        self.last_scores = None

    def corrections(self, hidden):
        result = self.base.corrections(hidden)
        self.last_scores = result
        return result

    def __getattr__(self, name):
        return getattr(self.base, name)


def make_arm(field, threshold):
    arm = TokenField.__new__(TokenField)
    arm.field = ScoreRecorder(field)
    arm.threshold = float(threshold)
    if arm.threshold not in THRESHOLDS:
        raise ValueError("An undeclared threshold cannot enter this protocol")
    arm.reset_counts()
    return arm


def finite_float(value):
    value = float(value)
    return value if np.isfinite(value) else None


def delta_counts(after, before):
    return {key: after[key]-before[key] for key in before}


def counter_delta(arm, before, records):
    if arm is None:
        return None
    after = arm.counters()
    result = {key: after[key]-before[key] for key in ADDITIVE_COUNTERS}
    margins = [row["actual_accepted_logit_margin"] for row in records if row["accepted"]]
    result["minimum_accepted_margin"] = min(margins) if margins else None
    result["abstained_rows"] = result["rows"]-result["accepted_rows"]
    return result


def route_with_trace(arm, hidden, parent, first):
    begin = time.perf_counter()
    if not np.isfinite(parent).all():
        raise ValueError("The frozen parent produced nonfinite logits")
    if arm is None:
        records = [dict(routing_active=False, accepted=None, abstained=None,
                        actual_intervention=False, selected_token=None,
                        provisional_argmax_token=None, maximum_score=None,
                        second_score=None, score_margin=None, threshold=None,
                        actual_accepted_logit_margin=None, actual_boost=None,
                        selected_logit_before=None, selected_logit_after=None,
                        abstention_reason=None)
                   for _ in hidden]
        return parent, records, time.perf_counter()-begin
    before_seconds = arm.routing_seconds
    out, changed = arm.apply(hidden, parent, first=first)
    actual_changed = np.any(out != np.asarray(parent, dtype=np.float32), axis=1)
    if not np.array_equal(actual_changed, changed):
        raise RuntimeError("TokenField intervention flags differ from actual FP32 logits")
    scores = arm.field.last_scores
    if scores is None or len(scores) != len(hidden):
        raise RuntimeError("The routing score trace is missing")
    safe = np.where(np.isfinite(scores), scores, 0.0)
    winner = safe.argmax(axis=1)
    maximum = safe[np.arange(len(safe)), winner]
    second = np.partition(safe, -2, axis=1)[:, -2] if safe.shape[1] > 1 else np.zeros(len(safe))
    unique = (safe == maximum[:, None]).sum(axis=1) == 1
    good = np.isfinite(hidden).all(axis=1) & np.isfinite(scores).all(axis=1)
    records = []
    for i in range(len(hidden)):
        accepted = bool(arm.last_accepted[i])
        reason = None
        if not accepted:
            reason = ("nonfinite" if not good[i] else "tie" if not unique[i]
                      else "threshold" if maximum[i] <= arm.threshold else "actuation_rejected")
        token = int(arm.last_tokens[i]) if accepted else None
        actual_margin = None
        if accepted:
            other = max(float(np.max(out[i, :token])) if token else -float("inf"),
                        float(np.max(out[i, token+1:])) if token+1 < out.shape[1] else -float("inf"))
            actual_margin = float(out[i, token])-other
            if not np.isfinite(actual_margin) or actual_margin < 3.0:
                raise RuntimeError("Accepted token failed its actual FP32 margin readback")
            if actual_margin != float(arm.last_margins[i]):
                raise RuntimeError("TokenField margin report differs from returned logits")
        records.append(dict(routing_active=True, accepted=accepted, abstained=not accepted,
                            actual_intervention=bool(actual_changed[i]), selected_token=token,
                            provisional_argmax_token=int(arm.field.classes[winner[i]]),
                            maximum_score=finite_float(maximum[i]), second_score=finite_float(second[i]),
                            score_margin=finite_float(maximum[i]-second[i]), threshold=arm.threshold,
                            actual_accepted_logit_margin=actual_margin,
                            actual_boost=float(out[i, token])-float(parent[i, token]) if accepted else None,
                            selected_logit_before=float(parent[i, token]) if accepted else None,
                            selected_logit_after=float(out[i, token]) if accepted else None,
                            abstention_reason=reason))
    elapsed = time.perf_counter()-begin
    return out, records, max(0.0, elapsed-(arm.routing_seconds-before_seconds))


def distribution_delta(parent, candidate):
    if parent is candidate:
        zeros = [0.0]*len(parent)
        top1 = parent.argmax(axis=1).tolist()
        return dict(n=len(parent), top1_changes=0, all_vocabulary_max_abs=0.0,
                    per_row_max_abs=zeros, mean_kl_parent_to_candidate=0.0,
                    maximum_kl_parent_to_candidate=0.0, per_row_kl_parent_to_candidate=zeros,
                    parent_top1=top1, candidate_top1=top1, minimum_unclipped_kl=0.0)
    p, q = np.asarray(parent, dtype=np.float64), np.asarray(candidate, dtype=np.float64)
    if p.shape != q.shape or not np.isfinite(p).all() or not np.isfinite(q).all():
        raise ValueError("Invalid all-vocabulary score comparison")
    lp, lq = p-p.max(axis=1, keepdims=True), q-q.max(axis=1, keepdims=True)
    lp -= np.log(np.exp(lp).sum(axis=1, keepdims=True))
    lq -= np.log(np.exp(lq).sum(axis=1, keepdims=True))
    raw_kl = np.sum(np.exp(lp)*(lp-lq), axis=1)
    kl = np.maximum(raw_kl, 0.0)
    maximum = np.max(np.abs(q-p), axis=1)
    p_top1, q_top1 = p.argmax(axis=1), q.argmax(axis=1)
    return dict(n=len(p), top1_changes=int(np.sum(p_top1 != q_top1)),
                all_vocabulary_max_abs=float(maximum.max()), per_row_max_abs=maximum.tolist(),
                mean_kl_parent_to_candidate=float(kl.mean()), maximum_kl_parent_to_candidate=float(kl.max()),
                per_row_kl_parent_to_candidate=kl.tolist(), parent_top1=p_top1.tolist(),
                candidate_top1=q_top1.tolist(), minimum_unclipped_kl=float(raw_kl.min()))


def negative_first(arm, hidden, parent_logits, prompts):
    begin = time.perf_counter()
    before = arm.counters() if arm is not None else None
    current, records, overhead = route_with_trace(arm, hidden, parent_logits, first=True)
    result = distribution_delta(parent_logits, current)
    result.update(accepted_rows=sum(bool(r["accepted"]) for r in records),
                  abstained_rows=sum(bool(r["abstained"]) for r in records) if arm is not None else None,
                  intervention_rows=sum(r["actual_intervention"] for r in records),
                  per_row_trace=records, prompt_ids=prompts,
                  counters=counter_delta(arm, before, records),
                  trace_overhead_seconds=overhead, seconds=time.perf_counter()-begin,
                  source="actual_parent_hidden_and_full_logits_at_frozen_first_states")
    return result


def generate(observe, prompts, eos, cap, arm=None, targets=None, negative=False):
    begin = time.perf_counter()
    before_observation = observe.counts()
    before_counters = arm.counters() if arm is not None else None
    sequences = [list(p) for p in prompts]
    answers, traces = [[] for _ in prompts], [[] for _ in prompts]
    active = list(range(len(prompts)))
    overhead = 0.0
    for step in range(cap):
        if not active:
            break
        hidden, parent = observe([sequences[i] for i in active])
        current, records, cost = route_with_trace(arm, hidden, parent, first=step == 0)
        overhead += cost
        winners = current.argmax(axis=1)
        parent_winners = parent.argmax(axis=1)
        difference = distribution_delta(parent, current) if negative else None
        again = []
        for row, index in enumerate(active):
            token = int(winners[row])
            record = records[row]
            record.update(step_zero_based=step, generated_token=token,
                          parent_top1_at_same_prefix=int(parent_winners[row]),
                          top1_changed_at_same_prefix=token != int(parent_winners[row]))
            if difference is not None:
                record.update(all_vocabulary_max_abs=difference["per_row_max_abs"][row],
                              kl_parent_to_candidate=difference["per_row_kl_parent_to_candidate"][row])
            traces[index].append(record)
            answers[index].append(token)
            sequences[index].append(token)
            if token != eos:
                again.append(index)
        active = again
    records = [row for trace in traces for row in trace]
    interventions = [sum(row["actual_intervention"] for row in trace) for trace in traces]
    accepted = [sum(bool(row["accepted"]) for row in trace) for trace in traces]
    abstained = [sum(bool(row["abstained"]) for row in trace) for trace in traces]
    result = dict(n=len(prompts), prompt_ids=prompts, answers=answers, step_traces=traces,
                  maximum_generated_tokens=cap, generated_tokens=sum(map(len, answers)),
                  eos_terminated=sum(bool(a) and a[-1] == eos for a in answers),
                  routing_active=arm is not None, accepted_counts=accepted,
                  abstention_counts=abstained, intervention_counts=interventions,
                  accepted_steps=sum(accepted), abstained_steps=sum(abstained),
                  actual_intervention_steps=sum(interventions),
                  top1_changes_at_same_prefix=sum(row["top1_changed_at_same_prefix"] for row in records),
                  counters=counter_delta(arm, before_counters, records),
                  observations=delta_counts(observe.counts(), before_observation),
                  trace_overhead_seconds=overhead, seconds=time.perf_counter()-begin)
    if targets is not None:
        exact = [answer == target for answer, target in zip(answers, targets)]
        result.update(exact_to_eos=sum(exact), exact_per_sequence=exact,
                      first_correct=sum(a[0] == t[0] for a, t in zip(answers, targets)),
                      wrong_with_intervention=sum(bool(count) and not correct
                                                  for count, correct in zip(interventions, exact)),
                      wrong_with_acceptance=sum(bool(count) and not correct
                                                for count, correct in zip(accepted, exact)))
    if negative:
        result.update(all_vocabulary_max_abs=max(row["all_vocabulary_max_abs"] for row in records),
                      maximum_step_kl_parent_to_candidate=max(row["kl_parent_to_candidate"] for row in records),
                      mean_step_kl_parent_to_candidate=float(np.mean(
                          [row["kl_parent_to_candidate"] for row in records])),
                      comparison="parent_logits_at_each_actual_current_prefix")
    return result


def positive_panel(observe, prompts, templates, targets, eos, arm=None):
    results = []
    for batch, template in zip(prompts, templates):
        row = generate(observe, batch, eos, max(map(len, targets))+2, arm, targets)
        row["template"] = template
        results.append(row)
    return results


def exact_count(panel):
    return int(sum(row["exact_to_eos"] for row in panel))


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


def main():
    started = time.perf_counter()
    source, initial_cwd = Path(__file__).resolve().parent, Path.cwd()
    if Path("token_results.json").exists() or Path("token_selection.json").exists():
        raise RuntimeError("Token-field outputs already exist; refusing to mix executions")
    source_hashes = {name: file_sha(source/name) for name in SOURCE_FILES}
    input_hashes = {name: file_sha(source/name) for name in INPUT_SHA256}
    if input_hashes != INPUT_SHA256:
        raise RuntimeError("Pinned R1 input bytes differ")
    r1 = json.loads((source/"r1_results.json").read_text())
    r1_task = json.loads((source/"r1_task.json").read_text())
    for name in ("field.py", "live.py"):
        if source_hashes[name] != r1["source_sha256"][name]:
            raise RuntimeError("The original R1 source differs: " + name)
    for key, value in (("keys", KEYS), ("codes", CODES), ("train", TRAIN),
                       ("calibration", CALIBRATION), ("test", TEST)):
        if r1_task[key] != value:
            raise RuntimeError("R1 task identity differs: " + key)
    if r1_task["negatives"]["calibration"] != negative_panel("calibration"):
        raise RuntimeError("The reused calibration negatives differ")
    begin = time.perf_counter()
    with np.load(source/"fresh_training.npz", allow_pickle=False) as archive:
        observed = {name: archive[name].copy() for name in archive.files}
    input_load_seconds = time.perf_counter()-begin
    if len(observed["hidden"]) != 244 or len(observed["negative_hidden"]) != 24:
        raise ValueError("Expected 244 positive and 24 negative training anchors")
    if not all(np.isfinite(value).all() for value in observed.values()):
        raise ValueError("Nonfinite training observations")
    model, tokenizer, environment = load_model()
    if environment["model_files"] != EXPECTED or environment["model_files"] != r1["environment"]["model_files"]:
        raise RuntimeError("The checkpoint or tokenizer differs from R1")
    parent_head_sha = head_sha(model)
    if parent_head_sha != r1["environment"]["parent_head_sha256"]:
        raise RuntimeError("The loaded parent output matrix differs from R1")
    encode = lambda text: tokenizer.encode(text, add_special_tokens=False).ids
    eos = int(model.config.eos_token_id)
    targets = [encode(" "+code)+[eos] for code in CODES]
    if targets != r1_task["target_ids"]:
        raise RuntimeError("Target tokenization differs from R1")
    expected_labels = np.asarray([token for _ in TRAIN for goal in targets for token in goal])
    if not np.array_equal(observed["labels"], expected_labels):
        raise ValueError("Training label order differs from the fixed task")
    new_negative_text = new_negative_panel()
    old_negative_text = [text for rows in r1_task["negatives"].values() for text in rows]
    if set(new_negative_text).intersection(old_negative_text):
        raise ValueError("A supposedly new negative prompt repeats an R1 prompt")
    encode_panel = lambda templates: [[encode(t.format(key=key)) for key in KEYS] for t in templates]
    cal_prompts, test_prompts = encode_panel(CALIBRATION), encode_panel(NEW_TEST)
    cal_negative_prompts = [encode(text) for text in negative_panel("calibration")]
    new_negative_prompts = [encode(text) for text in new_negative_text]
    task = dict(keys=KEYS, codes=CODES, target_ids=targets, training_templates=TRAIN,
                calibration_templates=CALIBRATION, third_test_templates=NEW_TEST,
                calibration_negative_prompts=negative_panel("calibration"),
                new_negative_prompts=new_negative_text, ranks=list(RANKS), thresholds=list(THRESHOLDS),
                positive_generation_cap=max(map(len, targets))+2,
                negative_generation_cap=NEGATIVE_STEPS, actuation_margin=3.0,
                decoding="greedy_including_eos")
    task_sha = hashlib.sha256(json.dumps(task, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    observe, single = TimedObserver(model), SingleObserver(model)
    arms, fields, field_reports, candidate_reports, artifacts, rejected = {}, {}, {}, {}, {}, {}
    timing = dict(input_load_seconds=input_load_seconds,
                  model_download_and_load_seconds=environment["model_load_seconds"],
                  current_training_feature_acquisition_seconds=0.0,
                  training_feature_source="reused_byte_pinned_R1_training_observations",
                  basis_construction_seconds=None,
                  basis_timing_scope="included_in_each_original_ConditionalField_fit_not_separately_instrumented")
    begin = time.perf_counter()
    for rank in RANKS:
        names = [f"token_r{rank}_threshold{threshold:g}" for threshold in THRESHOLDS]
        fit_begin = time.perf_counter()
        try:
            prototype = TokenField(observed["hidden"], observed["labels"],
                                   observed["negative_hidden"], observed["nuisance"], rank, 0.0)
        except (ValueError, np.linalg.LinAlgError) as error:
            for name, threshold in zip(names, THRESHOLDS):
                rejected[name] = str(error)
                candidate_reports[name] = dict(rank=rank, threshold=threshold, status="rejected", reason=str(error))
            progress("token_field_rejected", rank=rank, reason=str(error))
            continue
        field = prototype.field
        fields[rank] = field
        fit_seconds = time.perf_counter()-fit_begin
        for array in [field.basis, field.anchors, field.labels, field.gaps, field.classes]:
            array.setflags(write=False)
        artifact = f"token_field_r{rank}.npz"
        np.savez_compressed(artifact, classes=field.classes, **field.arrays())
        artifacts[artifact] = file_sha(artifact)
        train_scores = field.corrections(observed["hidden"])
        train_correct = int(np.sum(field.classes[train_scores.argmax(axis=1)] == observed["labels"]))
        field_reports[str(rank)] = dict(**field.report, construction_seconds_including_basis=fit_seconds,
                                       training_class_argmax_correct=train_correct, training_states=len(train_scores),
                                       original_gap_amplitudes_used=False, onehot_target_amplitude=1.0,
                                       artifact=artifact, artifact_sha256=artifacts[artifact])
        for name, threshold in zip(names, THRESHOLDS):
            arms[name] = make_arm(field, threshold)
            candidate_reports[name] = dict(rank=rank, threshold=threshold, status="fitted",
                                           field_artifact=artifact, field_artifact_sha256=artifacts[artifact],
                                           shared_immutable_field=True, separate_counters=True)
        progress("token_field_fitted", rank=rank, correct=train_correct, states=len(train_scores))
    timing["all_field_construction_and_artifact_seconds"] = time.perf_counter()-begin

    begin = time.perf_counter()
    parent_calibration = positive_panel(observe, cal_prompts, CALIBRATION, targets, eos)
    cal_hidden, cal_logits = observe(cal_negative_prompts)
    calibration = {"parent": dict(generation=parent_calibration,
                                   exact_to_eos=exact_count(parent_calibration),
                                   negatives=negative_first(None, cal_hidden, cal_logits, cal_negative_prompts))}
    for name, arm in arms.items():
        generation = positive_panel(observe, cal_prompts, CALIBRATION, targets, eos, arm)
        negatives = negative_first(arm, cal_hidden, cal_logits, cal_negative_prompts)
        calibration[name] = dict(generation=generation, exact_to_eos=exact_count(generation), negatives=negatives)
        progress("token_calibration", candidate=name, exact=calibration[name]["exact_to_eos"],
                 negative_interventions=negatives["intervention_rows"],
                 negative_accepted=negatives["accepted_rows"])
    timing["calibration_seconds"] = time.perf_counter()-begin
    parent_exact = calibration["parent"]["exact_to_eos"]
    eligible = [name for name in arms if calibration[name]["exact_to_eos"] > parent_exact
                and calibration[name]["negatives"]["intervention_rows"] == 0]
    selected = min(eligible, key=lambda name: (-calibration[name]["exact_to_eos"],
                                               -candidate_reports[name]["threshold"],
                                               candidate_reports[name]["rank"])) if eligible else "parent"
    selection = dict(schema="hepta.pft.token-field.selection.v1", selected=selected, eligible=eligible,
                     rule="strict_parent_exact_gain_and_zero_negative_actual_interventions_then_exact_larger_threshold_lower_rank",
                     parent_calibration_exact_to_eos=parent_exact, calibration=calibration,
                     candidates=candidate_reports, rejected_candidates=rejected, fields=field_reports,
                     source_sha256=source_hashes, input_sha256=input_hashes,
                     field_artifact_sha256=dict(artifacts), task_sha256=task_sha,
                     parent_head_sha256=parent_head_sha, frozen_unix=time.time(),
                     observations_at_freeze=observe.counts(), before_third_panel_model_forward=True,
                     before_new_negative_model_forward=True,
                     reused_calibration=True, calibration_is_success_evidence=False,
                     conditional_logit_field=True, static_weight_edit=False)
    save_json("token_selection.json", selection)
    selection_sha = file_sha("token_selection.json")
    progress("token_selection_frozen", selected=selected, sha256=selection_sha)

    first_new_test_unix = time.time()
    begin = time.perf_counter()
    results = {"third_test/parent": positive_panel(observe, test_prompts, NEW_TEST, targets, eos)}
    for name, arm in arms.items():
        rows = positive_panel(observe, test_prompts, NEW_TEST, targets, eos, arm)
        results["third_test/"+name] = rows
        progress("token_third_test", candidate=name, exact=exact_count(rows), n=64,
                 accepted=sum(row["accepted_steps"] for row in rows),
                 interventions=sum(row["actual_intervention_steps"] for row in rows))
    timing["all_third_panel_generation_seconds"] = time.perf_counter()-begin

    begin = time.perf_counter()
    new_negative_hidden, new_negative_logits = observe(new_negative_prompts)
    negatives = {"parent": negative_first(None, new_negative_hidden, new_negative_logits, new_negative_prompts)}
    for name, arm in arms.items():
        negatives[name] = negative_first(arm, new_negative_hidden, new_negative_logits, new_negative_prompts)
    timing["new_negative_first_state_seconds"] = time.perf_counter()-begin

    selected_arm = None if selected == "parent" else arms[selected]
    before_single = single.counts()
    begin = time.perf_counter()
    single_generation = positive_panel(single, test_prompts, NEW_TEST, targets, eos, selected_arm)
    single_counts = delta_counts(single.counts(), before_single)
    if single_counts["batches"] != single_counts["prefixes"]:
        raise RuntimeError("The single-input check used a physical batch larger than one")
    physical_single = dict(candidate=selected, generation=single_generation, observations=single_counts,
                           physical_backbone_batch_size=1,
                           comparison_to_batched=panel_comparison(results["third_test/"+selected], single_generation),
                           seconds=time.perf_counter()-begin)

    begin = time.perf_counter()
    full_negatives = {"parent": generate(observe, new_negative_prompts, eos, NEGATIVE_STEPS,
                                         arm=None, negative=True)}
    full_negatives["selected"] = generate(observe, new_negative_prompts, eos, NEGATIVE_STEPS,
                                           arm=selected_arm, negative=True)
    full_negatives["selected"].update(
        candidate=selected, preservation_trivial_because_parent_selected=selected == "parent",
        sequence_comparison_to_parent=sequence_comparison(
            full_negatives["parent"]["answers"], full_negatives["selected"]["answers"]))
    timing["full_negative_generation_seconds"] = time.perf_counter()-begin

    final_head_sha = head_sha(model)
    if final_head_sha != parent_head_sha:
        raise RuntimeError("A conditional-field experiment changed the parent output matrix")
    if file_sha("token_selection.json") != selection_sha:
        raise RuntimeError("Frozen selection changed after new test observations")
    for artifact, expected in artifacts.items():
        if file_sha(artifact) != expected:
            raise RuntimeError("A frozen field artifact changed during evaluation")
    for rank, field in fields.items():
        expected = field_reports[str(rank)]
        actual = dict(basis_sha256=digest_array(field.basis), anchors_sha256=digest_array(field.anchors),
                      targets_sha256=digest_array(np.column_stack([field.labels, field.gaps])))
        if any(value != expected[key] for key, value in actual.items()):
            raise RuntimeError("A shared immutable field changed during evaluation")
    if Path.cwd() != initial_cwd:
        raise RuntimeError("Worker changed provider artifact directory")
    submitted = Path("submitted_source.json")
    submission = dict(artifact=submitted.name, sha256=file_sha(submitted)) if submitted.exists() else None
    all_counters = {name: arm.counters() for name, arm in arms.items()}
    timing.update(parent_forward_seconds_batched=observe.parent_forward_seconds,
                  parent_forward_seconds_physical_single=single.parent_forward_seconds,
                  all_candidate_routing_seconds=sum(row["routing_seconds"] for row in all_counters.values()),
                  provider_lifecycle_seconds=None,
                  provider_timing_scope="external_provider_receipt_required; worker_does_not_measure_queue_and_artifact_collection",
                  aggregation_scope="phase totals include forward and routing subtotals; do not add overlapping timings")
    report = dict(schema="hepta.pft.token-choice-field.v1", environment=environment,
                  task=task, task_sha256=task_sha, source_sha256=source_hashes, input_sha256=input_hashes,
                  submission_binding=submission, selected=selected, selection_sha256=selection_sha,
                  first_new_test_unix=first_new_test_unix,
                  selected_before_new_test=selection["frozen_unix"] <= first_new_test_unix,
                  candidates=candidate_reports, fields=field_reports, rejected_candidates=rejected,
                  calibration=calibration, results=results, negatives_first_state=negatives,
                  physical_single=physical_single, full_negatives=full_negatives,
                  arm_counters=all_counters, field_artifact_sha256=artifacts,
                  parent_head_sha256=parent_head_sha, final_parent_head_sha256=final_head_sha,
                  parent_head_unchanged=True, shared_fields_unchanged=True,
                  observations=dict(batched=observe.counts(), physical_single=single.counts()),
                  timing=timing, seconds=time.perf_counter()-started,
                  primary_third_panel_exact_to_eos=exact_count(results["third_test/"+selected]),
                  parent_third_panel_exact_to_eos=exact_count(results["third_test/parent"]),
                  negative_preservation_trivial=selected == "parent",
                  actual_new_model_forward=True, conditional_logit_field=True,
                  static_parameter_installation=False, whole_model_training=False,
                  historical_weight_recovery=False, production_adoption=False)
    save_json("token_results.json", report)
    progress("token_completed", selected=selected, exact=report["primary_third_panel_exact_to_eos"],
             parent_exact=report["parent_third_panel_exact_to_eos"], seconds=report["seconds"])


if __name__ == "__main__":
    with threadpool_limits(limits=1, user_api="blas"):
        main()
