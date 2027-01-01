"""Load real saved plot inputs and retain missing/failed evidence explicitly."""
import csv
import hashlib
import io
import json
import math
from pathlib import Path

ARMS = ("bp_search", "direct_search", "plain_bp")
PHASES = ("preflight", "initial", *ARMS)
LABELS = {"bp_search": "BP + search", "direct_search": "Direct + search", "plain_bp": "Plain BP"}


def finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def serial_sum(values):
    total = 0.0
    for value in values:
        total += float(value)
    return total


def dictionary(value):
    return value if isinstance(value, dict) else {}


def unique(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate JSON key: " + key)
        result[key] = value
    return result


def float_value(text):
    value = float(text)
    if not math.isfinite(value):
        raise ValueError("nonfinite numeric value")
    return value


class Evidence:
    def __init__(self):
        self.inputs, self.issues = {}, []

    def problem(self, scope, message, severity="error"):
        self.issues.append({"scope": scope, "severity": severity, "message": message})

    def read(self, path, role):
        if path is None:
            self.problem(role, "No input path supplied")
            self.inputs[role] = {"status": "missing", "path": None}
            return None
        path = Path(path).resolve()
        try:
            raw = path.read_bytes()
        except OSError as error:
            self.inputs[role] = {"status": "unavailable", "path": str(path), "error": str(error)}
            self.problem(role, "Input unavailable: " + type(error).__name__)
            return None
        self.inputs[role] = {"status": "read", "path": str(path), "bytes": len(raw),
                             "sha256": hashlib.sha256(raw).hexdigest()}
        return raw

    def json(self, path, role):
        raw = self.read(path, role)
        if raw is None:
            return None
        try:
            def reject(value):
                raise ValueError("nonfinite JSON constant: " + value)
            value = json.loads(raw, object_pairs_hook=unique, parse_float=float_value, parse_constant=reject)
            if not isinstance(value, dict):
                raise ValueError("JSON root is not an object")
            return value
        except (ValueError, UnicodeError) as error:
            self.problem(role, "Input cannot be parsed: " + str(error))
            self.inputs[role]["status"] = "invalid"
            return None

    def csv(self, path, role):
        raw = self.read(path, role)
        if raw is None:
            return None
        try:
            reader = csv.DictReader(io.StringIO(raw.decode()))
            if not reader.fieldnames or len(reader.fieldnames) != len(set(reader.fieldnames)):
                raise ValueError("missing or duplicate headers")
            rows = list(reader)
            if any(None in row or any(value is None for value in row.values()) for row in rows):
                raise ValueError("malformed row")
            return rows
        except (ValueError, UnicodeError, csv.Error) as error:
            self.problem(role, "CSV cannot be parsed: " + str(error))
            return None

    def unchanged(self):
        changed = []
        for role, item in self.inputs.items():
            if item["status"] != "read":
                continue
            try:
                raw = Path(item["path"]).read_bytes()
                same = len(raw) == item["bytes"] and hashlib.sha256(raw).hexdigest() == item["sha256"]
            except OSError:
                same = False
            if not same:
                changed.append(role)
                self.problem(role, "Input changed after its saved snapshot was read")
        return changed


def identity_for(report, relative):
    identities = dictionary(report.get("input_identities", report.get("inputs")))
    matches = [item for name, item in identities.items() if isinstance(item, dict) and name.replace("\\", "/").endswith("/"+relative)]
    return matches[0] if len(matches) == 1 else None


def bound(evidence, report, relative, role):
    expected = identity_for(report, relative)
    actual = evidence.inputs.get(role, {})
    passed = expected is not None and actual.get("status") == "read" and all(actual.get(key) == expected.get(key) for key in ("sha256", "bytes"))
    if not passed:
        evidence.problem(role, "Raw input is not uniquely bound to the records audit")
    return passed


def metric(evidence, value, examples, scope):
    value = dictionary(value)
    correct = value.get("correct")
    valid = finite(value.get("mean_ce")) and value["mean_ce"] >= -1e-12
    valid = valid and isinstance(correct, int) and not isinstance(correct, bool) and 0 <= correct <= examples and value.get("examples") == examples
    if not valid:
        evidence.problem(scope, "Endpoint metric is missing or invalid")
        return None
    return {"mean_ce": value["mean_ce"], "correct": correct, "examples": examples}


def seconds(value):
    return float(value) if finite(value) and value >= 0 else None


def load_data(evidence, records_path, direct_path, paired_path, execution):
    records = dictionary(evidence.json(records_path, "records_audit"))
    direct = dictionary(evidence.json(direct_path, "direct_audit"))
    records_passed = records.get("schema") == "hepta.reflected-comparison.saved-records-audit.v1" and records.get("complete") is True and records.get("passed") is True and records.get("inconsistencies") == 0
    direct_passed = direct.get("schema") == "hepta.reflected-comparison.saved-direct-algebra-audit.v1" and direct.get("complete") is True and direct.get("passed") is True and direct.get("failed_checks") == 0
    if not records_passed:
        evidence.problem("records_audit", "Records audit is incomplete, failed, missing, or has an unexpected schema")
    if not direct_passed:
        evidence.problem("direct_audit", "Direct algebra audit is incomplete, failed, missing, or has an unexpected schema")
    if direct_passed:
        for relative in ("preflight/SUMMARY.json", "direct_search/SUMMARY.json"):
            left, right = identity_for(records, relative), identity_for(direct, relative)
            if left is None or right is None or any(left.get(key) != right.get(key) for key in ("sha256", "bytes")):
                evidence.problem("direct_audit", "Audit inputs do not match records audit: " + relative)
                direct_passed = False
    science = dictionary(dictionary(records.get("results")).get("science"))
    prefix_rows = records.get("prefix_receipts", [])
    if not isinstance(prefix_rows, list):
        evidence.problem("records_audit", "Invalid prefix receipt list")
        prefix_rows = []
    prefixes = {row.get("phase"): row for row in prefix_rows if isinstance(row, dict)}
    stages = {}
    for phase in PHASES:
        summary_role, timing_role = "raw_"+phase+"_summary", "raw_"+phase+"_timing"
        summary = dictionary(evidence.json(execution / phase / "SUMMARY.json", summary_role))
        timing = dictionary(evidence.json(execution / phase / "TIMING.json", timing_role))
        summary_bound = bound(evidence, records, phase+"/SUMMARY.json", summary_role)
        timing_bound = bound(evidence, records, phase+"/TIMING.json", timing_role)
        complete = summary.get("complete") is True and summary.get("passed") is True and summary.get("status") == "completed" and summary.get("stage") == phase
        if not complete:
            evidence.problem(phase, "Native stage is missing, incomplete, or failed")
        details = dictionary(summary.get("details"))
        saved = dictionary(dictionary(science.get("arms")).get(phase))
        if phase == "initial":
            saved = dictionary(science.get("initial"))
            matching = details == saved.get("metrics")
        elif phase == "preflight":
            matching = records_passed
        else:
            matching = details == saved.get("details") and summary.get("work") == saved.get("reconstructed_work")
        verified = records_passed and summary_bound and timing_bound and complete and matching
        if complete and records_passed and not matching:
            evidence.problem(phase, "Raw summary and audit summary disagree")
        clocks = dictionary(saved.get("timing"))
        if phase == "preflight":
            clocks = dictionary(science.get("preflight_timing"))
        process = seconds(clocks.get("process_wall"))
        if process is None:
            process = seconds(dictionary(prefixes.get(phase)).get("wall_seconds"))
        training = seconds(details.get("training_seconds_including_round_artifacts"))
        native = seconds(timing.get("elapsed_seconds_after_summary_write"))
        if complete and native is None:
            evidence.problem(phase, "Completed native stage lacks a valid timing value")
        if process is not None and native is not None and native > process+1e-6:
            evidence.problem(phase, "Native elapsed time exceeds reported process wall")
        if training is not None and native is not None and training > native+1e-6:
            evidence.problem(phase, "Training interval exceeds its containing native stage")
        prefix = dictionary(prefixes.get(phase))
        raw_work = summary.get("work")
        if not isinstance(raw_work, dict):
            raw_work = prefix.get("native_work")
        stages[phase] = {"status": "audited" if verified else "unverified" if complete else "incomplete",
            "native_complete": complete, "verified": verified, "reported_details": details,
            "work": raw_work, "work_complete": verified,
            "work_source": "native_summary" if isinstance(summary.get("work"), dict) else "audit_prefix_receipt",
            "prefix_receipt": prefix,
            "unknown_work_after_last_receipt": prefix.get("unknown_work_after_last_receipt"),
            "timing": {"training_seconds": training, "native_through_summary_seconds": native,
                       "process_wall_seconds": process, "verified": verified},
            "round_selection": saved.get("rounds") if verified else None}
    initial = stages["initial"]
    initial["metrics"] = {}
    for split, count in (("fit", 256), ("development", 1495)):
        raw = initial["reported_details"].get(split)
        initial["metrics"][split] = metric(evidence, raw, count, "initial:"+split) if initial["verified"] else None
    for arm in ARMS:
        node = stages[arm]
        node["quality"] = {}
        for split, count in (("fit", 256), ("development", 1495)):
            first = initial["metrics"][split]
            last = metric(evidence, node["reported_details"].get("final_"+split), count, arm+":"+split) if node["verified"] else None
            node["quality"][split] = None if first is None or last is None else {
                "initial_ce": first["mean_ce"], "final_ce": last["mean_ce"],
                "delta_ce": last["mean_ce"]-first["mean_ce"], "initial_correct": first["correct"],
                "final_correct": last["correct"], "examples": count}
    result = {"schema": "hepta.reflected-comparison.plot-data.v1", "records_audit_passed": records_passed,
              "direct_audit_passed": direct_passed, "stages": stages,
              "direct_operations": dictionary(dictionary(dictionary(records.get("results")).get("direct_receipts")).get("sum_of_saved_operations")),
              "direct_operations_verified": records_passed and direct_passed,
              "whole_execution_timing": dictionary(dictionary(records.get("results")).get("timing")),
              "issues": evidence.issues}
    result["paired"] = paired_data(evidence, paired_path, science, stages, records_passed)
    validate_work(evidence, result)
    result["publication_ready"] = records_passed and direct_passed and all(stages[name]["verified"] for name in PHASES) and not any(row["severity"] == "error" for row in evidence.issues)
    return result


def validate_work(evidence, data):
    names = ("retained_forward_attempts", "retained_forward_successes", "omitted_forward_attempts",
             "omitted_forward_successes", "vjp_attempts", "vjp_successes", "candidate_evaluated", "candidate_attempts")
    for arm in ARMS:
        node = data["stages"][arm]
        if not node["verified"]:
            continue
        work = dictionary(node["work"])
        if any(not isinstance(work.get(key), int) or isinstance(work.get(key), bool) or work[key] < 0 for key in names):
            evidence.problem(arm, "Verified stage lacks valid work counters")
            node["work_complete"] = False
    keys = ("forced_steps", "forced_law_attempts", "forced_phase_completed", "forced_phase_attempts",
            "body_vjp_calls", "body_jvp_calls", "additional_task_forwards",
            "targets.head_solves.factorizations_completed", "targets.head_solves.factorizations_attempted",
            "targets.head_solves.right_hand_sides_completed", "targets.head_solves.right_hand_sides_attempted",
            "ridge_solves.factorizations_completed", "ridge_solves.factorizations_attempted",
            "ridge_solves.right_hand_sides_completed", "ridge_solves.right_hand_sides_attempted")
    if data["direct_operations_verified"]:
        work = data["direct_operations"]
        cell_rows = work.get("collocation_rows_per_cell")
        valid = all(isinstance(work.get(key), int) and not isinstance(work.get(key), bool) and work[key] >= 0 for key in keys)
        valid = valid and isinstance(cell_rows, list) and len(cell_rows) == 4 and all(isinstance(value, int) and not isinstance(value, bool) and value >= 0 for value in cell_rows)
        if not valid:
            evidence.problem("direct_operations", "Missing or invalid scalar / per-cell work counters")
            data["direct_operations_verified"] = False


def paired_data(evidence, path, science, stages, records_passed):
    rows = evidence.csv(path, "paired_csv")
    result = {arm: None for arm in ARMS}
    if rows is None or not records_passed:
        return result
    recorded_pairs = dictionary(science.get("paired"))
    for arm in ARMS:
        scope = "paired:"+arm
        quality = stages[arm]["quality"]["development"]
        if quality is None:
            evidence.problem(scope, "No verified endpoint pair")
            continue
        name = "development:initial->"+arm
        selected = [row for row in rows if row.get("comparison") == name]
        try:
            if len(selected) != 1495 or [int(row["sample"]) for row in selected] != list(range(1495)):
                raise ValueError("Expected all 1495 ordered paired examples")
            counts = {"examples": 1495, "prediction_changes": 0, "correct_to_wrong": 0,
                      "wrong_to_correct": 0, "wrong_to_wrong_changed": 0, "correct_change": 0}
            before_ce, after_ce = [], []
            before_correct = after_correct = 0
            for row in selected:
                label, before, after = (int(row[key]) for key in ("label", "before_prediction", "after_prediction"))
                if any(value < 0 or value >= 10 for value in (label, before, after)):
                    raise ValueError("Class index outside 0..9")
                ce0, ce1, delta = (float_value(row[key]) for key in ("before_ce", "after_ce", "ce_change"))
                if not math.isclose(ce1-ce0, delta, rel_tol=2e-12, abs_tol=2e-12):
                    raise ValueError("Per-example CE difference disagrees")
                before_ce.append(ce0)
                after_ce.append(ce1)
                correct0, correct1 = before == label, after == label
                before_correct += int(correct0)
                after_correct += int(correct1)
                counts["prediction_changes"] += int(before != after)
                counts["correct_to_wrong"] += int(correct0 and not correct1)
                counts["wrong_to_correct"] += int(not correct0 and correct1)
                counts["wrong_to_wrong_changed"] += int(before != after and not correct0 and not correct1)
            counts["correct_change"] = after_correct-before_correct
            recorded = dictionary(recorded_pairs.get(name))
            if any(recorded.get(key) != value for key, value in counts.items()):
                raise ValueError("Paired CSV counts disagree with records audit")
            if (before_correct, after_correct) != (quality["initial_correct"], quality["final_correct"]):
                raise ValueError("Paired correct counts disagree with endpoint summary")
            means = [serial_sum(before_ce)/1495, serial_sum(after_ce)/1495]
            if any(not math.isclose(left, right, rel_tol=2e-12, abs_tol=2e-12)
                   for left, right in zip(means, [quality["initial_ce"], quality["final_ce"]])):
                raise ValueError("Paired CE means disagree with endpoint summary")
            counts["mean_ce_change"] = means[1]-means[0]
            if not finite(recorded.get("mean_ce_change")) or not math.isclose(counts["mean_ce_change"], recorded["mean_ce_change"], rel_tol=2e-12, abs_tol=2e-12):
                raise ValueError("Paired mean CE change disagrees with records audit")
            result[arm] = counts
        except (KeyError, TypeError, ValueError) as error:
            evidence.problem(scope, str(error))
    return result
