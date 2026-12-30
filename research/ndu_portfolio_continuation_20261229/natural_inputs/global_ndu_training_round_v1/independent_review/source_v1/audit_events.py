"""Read actual event segments; reconcile hooks, admission counters, replay and scalar traces."""
import hashlib
import math
import struct
from audit_support import ARMS, KINDS, CAPS, PER_EXAMPLE, is_sha
from audit_records import content, law

def read_events(a, results, q):
    paths = sorted(results.glob("EVENTS.*.jsonl"))
    a.check("event-segment-count", 0 <= len(paths) <= 16)
    a.check("event-segment-names", [p.name for p in paths],
            ["EVENTS.%03d.jsonl" % i for i in range(len(paths))])
    events, previous_time = [], -1.
    for path in paths:
        events.extend(a.jsonl(path))
    a.check("event-total-cap", len(events) <= 10000)
    for i, event in enumerate(events):
        a.check("event-index:" + str(i), event["index"], i)
        a.check("event-monotone-time:" + str(i),
            type(event["host_elapsed_seconds"]) is float and event["host_elapsed_seconds"] >= previous_time)
        previous_time = event["host_elapsed_seconds"]
    if "evidence" in q:
        a.check("event-receipt-count", q["evidence"]["event_rows"], len(events))
        a.check("event-receipt-segments", q["evidence"]["event_segments"], len(paths))
    return events

def scalar_continuation(label, full, q):
    key = label
    if key.endswith(".own"):
        key = key[:-4]
    if key.endswith(".common_ndu"):
        key = key[:-11]
    if key in full:
        return full[key]["continuation"]
    if key.endswith(".initial_train"):
        return full[key[:-14] + ".first"]["continuation"]
    if key.endswith(".final_train"):
        arm = key[:-12]
        return next(r["final_train"]["content"]["continuation"] for r in q["arms"] if r["arm"] == arm)
    if key == "baseline.target_copy_upper_bound":
        return [-.25] * 128
    if key.startswith("baseline."):
        name, split = key[9:].rsplit(".", 1)
        return next(r["content"]["continuation"] for r in q["baselines"]["rows"]
                    if r["name"] == name and r["split"] == split)
    raise ValueError("scalar event has no actually observed whole-law continuation: " + label)

def audit_events(a, q, results, events):
    total = dict.fromkeys(CAPS, 0)
    per_arm = {arm:dict.fromkeys(CAPS, 0) for arm in ARMS}
    predictions, full, laws, backwards = {}, {}, {}, {}
    pending, pending_backward = None, None
    expected_trace, trial_count, rejected_count = [], 0, 0
    for event in events:
        phase, row, index = event["phase"], event["payload"], event["index"]
        tag = str(index)
        if phase == "arm.begin":
            a.check("arm-begin-accounting:" + row["arm"], row["activity_before"], total)
        elif phase == "prediction.begin":
            a.check("prediction-no-overlap:" + tag, pending is None)
            label = row["label"]
            arm = label.split(".", 1)[0]
            architecture, _ = ARMS[arm]
            kind = row["kind"]
            expected_quote = [8 * v for v in PER_EXAMPLE[architecture][kind]]
            a.check("prediction-admission-quote:" + label, row["declared_quote"], expected_quote)
            a.check("prediction-architecture:" + label, row["architecture"], architecture)
            a.check("prediction-generation:" + label, is_sha(row["generation"]))
            total["prediction_attempts"] += 1
            per_arm[arm]["prediction_attempts"] += 1
            a.check("prediction-admission-balance:" + label, row["actual_after_admission"], total)
            pending = row
        elif phase == "prediction.finish":
            if pending is None:
                raise ValueError("prediction completion without durable begin")
            label, arm = row["label"], row["label"].split(".", 1)[0]
            a.check("prediction-entry-identity:" + label,
                [row[k] for k in ("label", "generation", "kind", "architecture", "declared_quote")],
                [pending[k] for k in ("label", "generation", "kind", "architecture", "declared_quote")])
            a.check("prediction-batch:" + label, row["batch"], 8)
            a.check("prediction-unique:" + label, label not in predictions)
            for field in ("dense_macs", "block_events", "output_bytes"):
                amount = sum(m[field] for m in row["modules"].values())
                a.check("prediction-module-sum:" + label + "." + field, row[field], amount)
                total[field] += row[field]
                per_arm[arm][field] += row[field]
            for name, module in row["modules"].items():
                a.check("module-counters-nonnegative:" + label + "." + name,
                    all(type(v) is int and v >= 0 for v in module.values()))
                if not name.endswith((".decoder", ".context_head")):
                    a.check("module-completion-bounded:" + label + "." + name,
                        module["entered"] >= module["completed"])
                    if row["status"] == "SUCCEEDED":
                        a.check("module-normal-entry-completion:" + label + "." + name,
                            module["entered"], module["completed"])
            if row["status"] == "SUCCEEDED":
                total["prediction_completed"] += 1
                per_arm[arm]["prediction_completed"] += 1
                quote = [8 * v for v in PER_EXAMPLE[row["architecture"]][row["kind"]]]
                a.check("prediction-actual-quote:" + label,
                    [row[k] for k in ("dense_macs", "block_events", "output_bytes")], quote)
                a.check("prediction-decoder-count:" + label, row["decoder_completed"], 1)
                a.check("prediction-head-count:" + label, row["head_completed"], int(row["architecture"] == "context"))
                for layer in (0, 1):
                    block = row["modules"][row["kind"] + ".block." + str(layer)]
                    n = (28 if row["kind"] == "image" else 64) if row["architecture"] == "context" else 1
                    a.check("prediction-block-calls:" + label + "." + str(layer), block["completed"], n)
            else:
                a.check("prediction-failure-status:" + label, row["status"], "FAILED")
                a.check("prediction-failure-unknown-work:" + label,
                    row["failed_uncompleted_kernel_work_not_inferred_as_zero"], True)
            a.check("prediction-cumulative:" + label, row["actual_cumulative"], total)
            predictions[label] = row
            pending = None
        elif phase == "full_distribution.forward_complete":
            label = row["label"]
            a.check("whole-law-unique:" + label, label not in full)
            a.check("whole-law-size:" + label, (row["atoms"], row["chunks"]), (128, 16))
            expected_labels = [label + "." + kind + "." + str(start)
                               for kind in KINDS for start in range(0, 64, 8)]
            a.check("whole-law-all-predictions:" + label, all(
                key in predictions and predictions[key]["status"] == "SUCCEEDED"
                and predictions[key]["generation"] == row["generation"] for key in expected_labels))
            content(a, label, row)
            full[label] = row
        elif phase == "scalar.replication_preflight":
            expected_trace.extend([("forward", 16), ("backward", 16),
                                   ("forward", 128), ("backward", 128)])
        elif phase == "scalar.value":
            label = row["label"]
            y = scalar_continuation(label, full, q)
            law(a, label, row, y, row["beta"])
            expected_trace.append(("forward", 128))
        elif phase == "scalar.global_cotangents":
            label = row["label"]
            a.check("global-law-preceded-by-full-first-pass:" + label, label + ".first" in full)
            law(a, label, row, full[label + ".first"]["continuation"], row["beta"])
            laws[label] = row
            expected_trace.extend([("forward", 128), ("backward", 128)])
        elif phase == "model_backward.begin":
            a.check("backward-no-overlap:" + tag, pending_backward is None)
            arm = row["label"].split(".", 1)[0]
            total["model_backward_attempts"] += 1
            per_arm[arm]["model_backward_attempts"] += 1
            prediction = row["label"] + "." + row["kind"] + "." + str(row["start"])
            a.check("backward-after-actual-forward:" + tag, prediction in predictions
                    and predictions[prediction]["status"] == "SUCCEEDED")
            pending_backward = row
        elif phase == "model_backward.finish":
            if pending_backward is None:
                raise ValueError("backward completion without durable begin")
            label = pending_backward["label"]
            arm = label.split(".", 1)[0]
            for key in ("kind", "start", "generation", "coverage"):
                a.check("backward-bound-entry:" + tag + "." + key, row[key], pending_backward[key])
            total["model_backward_completed"] += 1
            per_arm[arm]["model_backward_completed"] += 1
            a.check("backward-completed-observed:" + tag, row["actual_model_backward_completed"], True)
            a.check("backward-parameter-count:" + tag, row["parameter_tensors"],
                    20 if ARMS[arm][0] == "context" else 18)
            a.check("backward-gradient-norm:" + tag, row["gradient_squared_l2"] >= 0.)
            a.check("backward-local-range:" + tag, row["stop"], row["start"] + 8)
            coverage = row["coverage"]
            offset = KINDS.index(row["kind"]) * 64 + row["start"]
            a.check("coverage-range:" + tag, (coverage["start"], coverage["stop"]), (offset, offset + 8))
            base = label[:-7]
            a.check("coverage-law-identity:" + tag, coverage["law_digest"], laws[base]["law_digest"])
            y = full[base + ".first"]["continuation"][offset:offset + 8]
            a.check("coverage-replayed-public-value-bytes:" + tag, coverage["continuation_sha256"],
                    hashlib.sha256(struct.pack("<8d", *y)).hexdigest())
            a.check("coverage-weight-identity:" + tag, is_sha(coverage["weights_sha256"]))
            source_rows = list(range(64)) if row["kind"] == "image" else [
                block * 64 + i for block in range(4) for i in range(16)]
            expected_keys = [row["kind"] + ".train.row." + str(i)
                             for i in source_rows[row["start"]:row["stop"]]]
            a.check("coverage-fixed-row-keys:" + tag, coverage["keys"], expected_keys)
            backwards.setdefault(label, []).append(row)
            pending_backward = None
        elif phase == "model_backward.failed":
            a.check("failed-backward-had-begin:" + tag, pending_backward is not None)
            a.check("failed-backward-unknown-work:" + tag, row["partial_backward_work_not_assumed_zero"], True)
            pending_backward = None
        elif phase == "global_gradient.complete":
            label = row["label"]
            done = backwards.get(label, [])
            a.check("global-gradient-sixteen-actual-backwards:" + label, len(done), 16)
            a.check("global-gradient-ordered-chunks:" + label,
                [(r["kind"], r["start"]) for r in done], [(k, s) for k in KINDS for s in range(0, 64, 8)])
            expected = dict(atoms=128, chunks=16, coverage_complete=True,
                model_backwards_verified=False, optimizer_steps=0, adoption_authorized=False)
            a.check("coverage-descriptor-is-not-backward-receipt:" + label, row["coverage"], expected)
            a.check("global-gradient-actual-backward-count:" + label, row["actual_model_backwards"], 16)
            a.check("global-gradient-active-tensors:" + label, row["active_tensors"],
                    40 if ARMS[label.split(".", 1)[0]][0] == "context" else 36)
            a.check("global-gradient-law-digest:" + label, row["scalar_law_digest"], laws[label[:-7]]["law_digest"])
        elif phase == "optimizer.trial_decision":
            trial_count += 1
            rejected_count += int(not row["accepted"])
        elif phase not in ("optimizer.direction", "optimizer.update_complete", "optimizer.no_ascent_direction"):
            a.check("recognized-event-phase:" + tag, False)
        for key, limit in CAPS.items():
            a.check("actual-work-bound:" + tag + "." + key, 0 <= total[key] <= limit)
    trace = a.load(results / "IMPLICIT_TRACE.json")
    forward = sum(row["phase"] == "forward" for row in trace)
    backward = sum(row["phase"] == "backward" for row in trace)
    iterations = sum(row["scalar_iterations"] for row in trace)
    a.check("scalar-count-cap", forward <= 207 and backward <= 28 and iterations <= 16560)
    for i, row in enumerate(trace):
        if row["status"] == "SUCCEEDED":
            a.check("scalar-fixed-iterations:" + str(i), row["scalar_iterations"],
                    80 if row["phase"] == "forward" else 0)
            if row["phase"] == "forward":
                a.check("scalar-original-residual-gate:" + str(i), 0. <= row["residual"] <= 2e-12)
            else:
                a.check("scalar-backward-mass-positive:" + str(i), row["continuation_mass"] > 0.)
                a.check("scalar-logit-tangent-sum:" + str(i), abs(row["logit_gradient_sum"]) <= 2e-12)
    for key, observed in (("implicit_forward_attempts", forward), ("implicit_backward_attempts", backward),
                          ("scalar_iterations", iterations)):
        a.check("scalar-report-count:" + key, q[key], observed)
    if q["execution_complete"]:
        a.check("complete-no-pending-model", pending is None and pending_backward is None)
        a.check("complete-event-physical-accounting", q["actual_work"], total)
        a.check("complete-scalar-order", [(r["phase"], r["atoms"]) for r in trace], expected_trace)
        a.check("complete-scalar-success", all(r["status"] == "SUCCEEDED" for r in trace))
        for record in q["arms"]:
            a.check("arm-physical-accounting:" + record["arm"], record["actual_work"], per_arm[record["arm"]])
    else:
        a.notes.append(dict(partial_observed_work_lower_bound=total,
            failure_between_counter_change_and_event_write_cannot_be_excluded=True))
    a.summary.update(observed_event_work=total, per_arm_event_work=per_arm,
        scalar_forward_attempts=forward, scalar_backward_attempts=backward,
        scalar_iterations=iterations, charged_trial_count=trial_count, rejected_trials=rejected_count,
        accepted_trials=trial_count - rejected_count,
        pending_prediction=pending is not None, pending_backward=pending_backward is not None)
    return full
