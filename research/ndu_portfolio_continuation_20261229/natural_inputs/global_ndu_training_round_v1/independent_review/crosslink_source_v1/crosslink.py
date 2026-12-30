"""Three missing joins in the completed V1 public audit; no science or private reads."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import sys

C = Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229")
ACTUAL = C / "execution/global_ndu_training_actual_rog_v1"
RESULTS = ACTUAL / "global_ndu_training_work/results"
PRIOR = C / "execution/global_ndu_training_readonly_audit_v1/results/REVIEW.json"
PRIOR_PIN = dict(bytes=123366, sha256="20dde423da6c2ad61d002ba5e8fb5e7e14e05203de21a2101e2b9ff096f32f51")
RESULT_PIN = dict(bytes=391831, sha256="d0ee406e8cf6815687c17364471b66a2acc812c700e134a5f590fa4dcb9dc080")
PRIOR_FREEZE = C / "global_ndu_training_actual_review_source_v1/SOURCE_FREEZE_V1.json"
PRIOR_FREEZE_PIN = dict(bytes=1186, sha256="4b091bd3956ba230563a2b536cff4607fc5bc64c52f1e153ba125cfdd82fb137")
NAMES = {"crosslink.py", "audit_support.py", "CROSSLINK_PROTOCOL_V1_ZH.md", "TIMING_AND_SCOPE_V1.json"}

def source_gate(expected):
    root = Path(__file__).resolve().parent
    freeze_path = root / "SOURCE_FREEZE_V1.json"
    if freeze_path.is_symlink() or not freeze_path.is_file():
        raise ValueError("regular supplement source freeze")
    raw = freeze_path.read_bytes()
    if len(raw) > 65536 or hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("external supplement freeze identity")
    freeze = json.loads(raw)
    if freeze["schema"] != "hepta.global-ndu-training-crosslink-source.v1":
        raise ValueError("supplement source schema")
    if len(freeze["files"]) != 4 or {r["name"] for r in freeze["files"]} != NAMES:
        raise ValueError("four unique fixed source files")
    for row in freeze["files"]:
        path = root / row["name"]
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 65536:
            raise ValueError("bounded regular source")
        raw = path.read_bytes()
        if dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()) != {
                key: row[key] for key in ("bytes", "sha256")}:
            raise ValueError("source changed before import")
    return root, freeze_path

def indexed(events, phase, key):
    found = {}
    for event in events:
        if event["phase"] == phase:
            identity = key(event["payload"])
            if identity in found:
                raise ValueError("duplicate event identity: " + phase)
            found[identity] = event
    return found

def without_label(row):
    return {key: value for key, value in row.items() if key != "label"}

def scalar_trial_result_links(a, q, events):
    whole = indexed(events, "full_distribution.forward_complete", lambda r: r["label"])
    scalar = indexed(events, "scalar.value", lambda r: r["label"])
    laws = indexed(events, "scalar.global_cotangents", lambda r: r["label"])
    decisions = indexed(events, "optimizer.trial_decision", lambda r: (r["label"], r["trial"]))
    total, updates = 0, 0
    for arm in q["arms"]:
        for row in arm["updates"]:
            base = arm["arm"] + ".update." + str(row["step"])
            first, cotangent = whole[base + ".first"], laws[base]
            a.check("old-law-summary:" + base, row["old_value"], without_label(cotangent["payload"]))
            a.check("old-law-generation:" + base, row["generation"], first["payload"]["generation"])
            a.check("old-law-order:" + base, first["index"] < cotangent["index"])
            updates += 1
            for trial in row["trials"]:
                label = base + ".trial." + str(trial["trial"])
                forward, root, decision = whole[label], scalar[label], decisions[(base, trial["trial"])]
                a.check("trial-Q-to-decision:" + label, trial, without_label(decision["payload"]))
                a.check("trial-value-to-scalar:" + label,
                    trial["actual_trial_value"], without_label(root["payload"]))
                a.check("trial-generation-to-forward:" + label,
                    trial["generation"], forward["payload"]["generation"])
                a.check("trial-order:" + label, cotangent["index"] < forward["index"] <
                    root["index"] < decision["index"])
                total += 1
    a.check("trial-event-coverage", total, len(decisions))
    a.check("old-law-event-coverage", updates, len(laws))
    a.summary["scalar_trial_result_links"] = dict(updates=updates, actual_trials=total,
        full_summary_exact_equality=True, original_V1_moment_checks_not_reexecuted=True)

def replay_generation_links(a, q, events):
    whole = indexed(events, "full_distribution.forward_complete", lambda r: r["label"])
    predictions = indexed(events, "prediction.finish", lambda r: r["label"])
    expected_updates = {arm["arm"] + ".update." + str(row["step"]): row["generation"]
                        for arm in q["arms"] for row in arm["updates"]}
    pending, begins, finishes, done = None, 0, 0, set()
    per_label = {}
    for event in events:
        phase, row = event["phase"], event["payload"]
        if phase == "model_backward.begin":
            if pending is not None or not row["label"].endswith(".replay"):
                raise ValueError("serial replay backward entry")
            base = row["label"][:-7]
            first = whole[base + ".first"]
            prediction = predictions[row["label"] + "." + row["kind"] + "." + str(row["start"])]
            tag = str(event["index"])
            a.check("replay-first-generation:" + tag, row["generation"], first["payload"]["generation"])
            a.check("replay-update-generation:" + tag, row["generation"], expected_updates[base])
            a.check("replay-prediction-generation:" + tag,
                prediction["payload"]["generation"], row["generation"])
            a.check("replay-successful-prediction:" + tag, prediction["payload"]["status"], "SUCCEEDED")
            a.check("replay-generation-order:" + tag,
                first["index"] < prediction["index"] < event["index"])
            pending = row
            begins += 1
        elif phase == "model_backward.finish":
            if pending is None:
                raise ValueError("backward finish without matching begin")
            base, tag = pending["label"][:-7], str(event["index"])
            a.check("replay-finish-generation:" + tag, row["generation"],
                whole[base + ".first"]["payload"]["generation"])
            a.check("replay-finish-begin-generation:" + tag, row["generation"], pending["generation"])
            a.check("replay-finish-pair:" + tag,
                [row["kind"], row["start"]], [pending["kind"], pending["start"]])
            per_label[pending["label"]] = per_label.get(pending["label"], 0) + 1
            pending = None
            finishes += 1
        elif phase == "model_backward.failed":
            raise ValueError("pinned successful actual unexpectedly contains failed backward")
        elif phase == "global_gradient.complete":
            label = row["label"]
            if not label.endswith(".replay") or label in done:
                raise ValueError("unique completed replay label")
            base = label[:-7]
            a.check("complete-gradient-first-generation:" + label,
                row["generation"], whole[base + ".first"]["payload"]["generation"])
            a.check("complete-gradient-update-generation:" + label,
                row["generation"], expected_updates[base])
            a.check("complete-gradient-backward-coverage:" + label, per_label.get(label, 0), 16)
            a.check("complete-gradient-no-pending:" + label, pending is None)
            done.add(label)
    a.check("replay-no-pending-at-end", pending is None)
    a.check("replay-begin-actual-count", begins, q["actual_work"]["model_backward_attempts"])
    a.check("replay-finish-actual-count", finishes, q["actual_work"]["model_backward_completed"])
    a.check("complete-gradient-all-updates", sorted(done),
        sorted(base + ".replay" for base in expected_updates))
    a.summary["replay_generation_links"] = dict(backward_begins=begins,
        backward_finishes=finishes, completed_global_gradients=len(done),
        generation_labels_compared_exactly_not_merged_across_arms=True)

def public_mass_links(a, q, events):
    rows = q["scalar_replication_preflight"]
    recorded = [event["payload"] for event in events if event["phase"] == "scalar.replication_preflight"]
    a.check("mass-preflight-record-count", len(rows), 2)
    a.check("mass-preflight-event-identity", rows, recorded)
    observations = []
    for index, row in enumerate(rows):
        a.check("mass-fixed-beta:" + str(index), row["beta"], (0., .1)[index])
        errors = row["mass_normalization_absolute_errors"]
        a.check("mass-exact-two-original-errors:" + str(index), len(errors), 2)
        for j, error in enumerate(errors):
            a.check("mass-retained-original-error-gate:" + str(index) + "." + str(j),
                type(error) is float and math.isfinite(error) and 0. <= error <= 2e-12)
        for values_key, value_key in (("alpha16", "value16"), ("aggregated_alpha128", "value128")):
            values, value = row[values_key], row[value_key]
            label = str(index) + "." + values_key
            a.check("mass-public-vector-length:" + label, len(values), 16)
            a.check("mass-finite-positive-values:" + label,
                all(type(v) is float and math.isfinite(v) and v >= 0. for v in values))
            a.check("mass-finite-root-value:" + label, type(value) is float and math.isfinite(value))
            mass = math.fsum(values)
            expected = 1. / (1.02 + .005 * math.tanh(value))
            error = abs(mass - expected)
            a.check("mass-independent-public-sum:" + label, error <= 2e-12)
            observations.append(dict(beta=row["beta"], vector=values_key, value=value,
                public_mass_fsum=mass, analytic_mass=expected, absolute_error=error,
                preserved_original_errors=errors))
    a.summary["public_mass_links"] = observations
    a.summary["mass_boundary"] = (
        "Public fsum of 16 aggregated weights is checked against the same analytic mass. "
        "It does not reconstruct the original Torch reduction of 128 weights bit for bit; "
        "the original two reported error gates remain separately required. No root is recomputed.")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-freeze-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    root, freeze_path = source_gate(args.source_freeze_sha256)
    sys.path.insert(0, str(root))
    from audit_support import Audit, exception_record
    allowed = sorted(os.sched_getaffinity(0))
    if not allowed:
        raise RuntimeError("one available CPU required")
    os.sched_setaffinity(0, allowed[:1])
    limit = 512 * 1024 * 1024
    current = resource.getrlimit(resource.RLIMIT_AS)
    if any(v != resource.RLIM_INFINITY and v < limit for v in current):
        raise RuntimeError("reader AS below fixed budget")
    resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
    output = Path(args.output).resolve()
    if output.is_relative_to(ACTUAL) or output.is_relative_to(PRIOR.parent.parent) or output.is_relative_to(root):
        raise ValueError("supplement output must be separate from all original/source directories")
    a, errors = Audit(), []
    a.summary.update(profile="hepta.global-ndu-training-three-link-supplement.v1",
        original_V1_audit_preserved=True, full_V1_audit_not_reexecuted=True,
        private_files_or_Tensors_read=0, candidate_or_model_imports=0,
        scalar_roots_recomputed=0, external_wall_limit_seconds=60)
    try:
        a.stage = "fixed-prior-and-public-inputs"
        a.track(freeze_path, maximum=65536)
        a.track(PRIOR_FREEZE, PRIOR_FREEZE_PIN, maximum=65536)
        prior = a.load(PRIOR, PRIOR_PIN)
        if (prior["passed"], prior["checks"], prior["failed_checks"]) != (True, 208966, 0):
            raise ValueError("exact completed V1 audit required")
        q = a.load(RESULTS / "RESULT.json", RESULT_PIN)
        paths = sorted(Path(p) for p in prior["input_identities"]
            if Path(p).parent == RESULTS and Path(p).name.startswith("EVENTS.") and Path(p).suffix == ".jsonl")
        if not 1 <= len(paths) <= 16 or [p.name for p in paths] != [
                "EVENTS.%03d.jsonl" % i for i in range(len(paths))]:
            raise ValueError("exact bounded original event registry")
        events = []
        for path in paths:
            a.track(path, prior["input_identities"][str(path)], maximum=2 * 1024 * 1024)
            events.extend(a.jsonl(path))
        if len(events) > 10000:
            raise ValueError("original event cap")
        a.check("supplement-event-rows", len(events), q["evidence"]["event_rows"])
        a.check("supplement-event-segments", len(paths), q["evidence"]["event_segments"])
        for name, action in (("scalar-trial-result", scalar_trial_result_links),
                ("replay-first-pass-generation", replay_generation_links), ("public-alpha-value-mass", public_mass_links)):
            a.stage = name
            try:
                action(a, q, events)
            except BaseException as error:
                errors.append(dict(stage=name, **exception_record(error)))
    except BaseException as error:
        errors.append(dict(stage=a.stage, **exception_record(error)))
    return 0 if a.save(output, errors or None) else 1

if __name__ == "__main__":
    raise SystemExit(main())
