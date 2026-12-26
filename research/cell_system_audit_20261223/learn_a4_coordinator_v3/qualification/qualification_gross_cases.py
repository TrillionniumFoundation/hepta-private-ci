"""Artificial accounting fixtures; no model, dataset or runtime authentication.

Importing this module does not construct a fixture or dispatch any workload.
Its observations are literal synthetic inputs. Real original-record validators,
budget logic, envelope transitions and create-only file writes remain in use.
"""
import copy
from contextlib import contextmanager
import pathlib
from types import SimpleNamespace

import bindings
import runtime_measure
import unit_envelope
import study_terminal
from bindings import require, pin, put_json

SECOND = 1_000_000_000
BASE = 1_000_000_000_000_000
UNITS = tuple(f"{arm}:{seed}" for arm in bindings.ARMS for seed in bindings.SEEDS)
CASE_PLAN = (
    ("gross_plus_shared_boundary", "1199 seconds plus 112/56 seconds cannot be complete"),
    ("failed_interval_and_sticky_tail", "failed work is charged once and unknown child tails stay blocked"),
)
SPEC = {
    "schema": "hepta.learn.har.a4-gross-qualification-spec.v1",
    "source_kind": "ARTIFICIAL_ACCOUNTING_BOUNDARIES_NOT_HAR_OR_MODEL_EVIDENCE",
    "case_count": 2, "original_20_case_roster_changed": False,
    "Reader_calls": 0, "HIA_f0_calls": 0, "optimizer_calls": 0,
    "official_dataset_reads": 0, "E_files_created_or_read": 0,
    "actual_cgroup_or_two_pid_authentication_established": False,
    "scientific_utility_or_completed_generations_established": False,
}


def tree_snapshot(root):
    root = pathlib.Path(root)
    result = []
    for path in sorted(root.rglob("*")):
        require(not path.is_symlink(), "no synthetic output alias")
        if path.is_dir():
            result.append({"path": str(path.relative_to(root)), "kind": "directory"})
        else:
            value = pin(path)
            result.append({"path": str(path.relative_to(root)), "kind": "file",
                           "bytes": value["bytes"], "sha256": value["sha256"]})
    return result


def reject_unchanged(root, function, expected):
    before = tree_snapshot(root)
    try:
        function()
    except ValueError as error:
        require(expected in str(error), "intended boundary rejected: " + str(error))
        outcome = {"exception": type(error).__name__, "message": str(error)}
    else:
        raise RuntimeError("expected rejection: " + expected)
    require(tree_snapshot(root) == before, "refusal changed retained original artifacts")
    return {**outcome, "retained_artifacts_unchanged": True}


def observation(offset_ns, quiescent=True):
    owner = {
        "schema": "qualification.synthetic-owner-binding.v1",
        "is_actual_runtime_binding": False,
        "job_id": "ARTIFICIAL_NO_H_JOB", "request_digest": "0" * 64,
        "allowed_owner_pids": [91001, 91002],
        "cgroup": "/synthetic/not-an-actual-cgroup",
    }
    clock = {"kind": "CLOCK_MONOTONIC", "monotonic_ns": BASE + offset_ns,
             "unix_ns": BASE + offset_ns, "boot_id": "synthetic-boot",
             "time_namespace": "synthetic-time-namespace"}
    return {
        "clock": clock, "clock_id": "CLOCK_MONOTONIC|synthetic-boot|synthetic-time-namespace",
        "cgroup": owner["cgroup"], "pids": [91001, 91002] + ([] if quiescent else [91003]),
        "controller_pid": 91002, "owner_binding": owner, "quiescent": quiescent,
        "cpu_max": ["100000", "100000"], "memory_max_bytes": 2 * 1024**3,
        "cpu_usage_ns": offset_ns // 10, "cpu_resolution_ns": 1000,
        "cgroup_memory_peak_bytes": 1024, "retained_unit_output_bytes": 0,
        "physical_bytes_written": None, "rss_basis": "TREE_PEAK_UPPER_BOUND",
        "scope": "explicit artificial observations, no runtime or numerical claim",
    }


class SyntheticMeasure:
    LIMIT_OUTPUT = runtime_measure.LIMIT_OUTPUT

    def __init__(self, directory, sequence):
        self.sequence = copy.deepcopy(sequence)
        self.history = []
        self.cursor = 0
        self.last_ns = BASE
        self.input_pin = put_json(pathlib.Path(directory) / "ARTIFICIAL_OBSERVATIONS.json", {
            "schema": "qualification.synthetic-observation-sequence.v1",
            "is_actual_runtime_receipt": False, "observations": self.sequence,
            "Reader_HIA_optimizer_calls": 0,
        }, 65536)

    def snapshot(self, root, *, exclusive):
        require(self.cursor < len(self.sequence), "no undeclared synthetic observation")
        result = copy.deepcopy(self.sequence[self.cursor])
        if exclusive:
            require(result["quiescent"], "synthetic exclusive observation is quiescent")
        result["retained_unit_output_bytes"] = runtime_measure.retained(root)
        self.cursor += 1
        self.last_ns = result["clock"]["monotonic_ns"]
        self.history.append({"root": str(root), "exclusive": exclusive,
                             "observation": copy.deepcopy(result)})
        return result

    @staticmethod
    def difference(before, after):
        return runtime_measure.difference(before, after)

    def monotonic_ns(self):
        return self.last_ns + 1

    def retain(self, directory):
        return put_json(pathlib.Path(directory) / "OBSERVATIONS_USED.json", {
            "original_input": self.input_pin, "used": self.cursor,
            "unconsumed": len(self.sequence) - self.cursor, "history": self.history,
            "is_actual_runtime_receipt": False,
        }, 65536)


@contextmanager
def synthetic_environment(observer):
    before = (unit_envelope.measure, study_terminal.measure,
              unit_envelope.time, study_terminal.time)
    clock = SimpleNamespace(monotonic_ns=observer.monotonic_ns)
    unit_envelope.measure = study_terminal.measure = observer
    unit_envelope.time = study_terminal.time = clock
    try:
        yield
    finally:
        (unit_envelope.measure, study_terminal.measure,
         unit_envelope.time, study_terminal.time) = before


def phase_record(identity, *, stage, category, started, duration, receipt_sha,
                 status="COMPLETE", unit=None):
    end = started + duration
    interval = {"reserved": 0, "lower": 0, "upper": 0, "exact": 0}
    counts = {name: 0 for name in (
        "reader_completed_records", "native_returned", "host_refusals", "head_decodes",
        "source_rows", "attention_pairs", "publications", "journal_frames")}
    counts.update(reader_calls=dict(interval), native_calls=dict(interval))
    return {
        "phase_id": identity, "unit": unit, "category": category,
        "learning_generation": 0 if unit is not None else None, "stage": stage,
        "clock_id": "qualification:artificial-prior-clock",
        "started_ns": started, "finished_ns": end if status == "COMPLETE" else None,
        "observed_through_ns": end, "status": status,
        "cpu_ns": 0, "cpu_coverage": "COMPLETE_PROCESS_TREE",
        "rss_bytes": 1024, "rss_basis": "TREE_PEAK_UPPER_BOUND",
        "cgroup_memory_peak_bytes": 1024, "bytes_written": None,
        "retained_unit_output_bytes": 1 if unit is not None else None,
        "counts": counts, "receipt_sha256": receipt_sha,
    }


def prior_fixture(root, *, unknown=False):
    root = pathlib.Path(root)
    root.mkdir()
    receipts, records = [], []
    for index, stage in enumerate(("build", "prepare_data")):
        status = "UNKNOWN" if unknown and index == 1 else "COMPLETE"
        start, duration = index * 56 * SECOND, 56 * SECOND
        original = put_json(root / f"ORIGINAL_{stage}.json", {
            "schema": "qualification.synthetic-shared-observation.v1",
            "is_actual_runtime_receipt": False, "actual_build_or_data_work": 0,
            "stage": stage, "status": status, "started_ns": start,
            "observed_through_ns": start + duration,
            "finished_ns": start + duration if status == "COMPLETE" else None,
        })
        receipts.append(original)
        records.append(phase_record(
            f"qualification.prior.{stage}", stage=stage, category="shared_science",
            started=start, duration=duration, receipt_sha=original["sha256"], status=status))
    projection = put_json(root / "PRIOR_SHARED_PROJECTION.json", {
        "schema": "hepta.learn.har.a4-prior-shared-costs.v3",
        "original_receipts": receipts, "phases": records,
    })
    return {"prior_shared_cost_projection": projection,
            "prior_shared_science_receipts": receipts, "prior_engineering_receipts": []}


def zero_model_unit_records(root):
    """Schema fixtures only: no counterfeit Reader/HIA numerical terminal."""
    root = pathlib.Path(root)
    root.mkdir()
    records = []
    for index, name in enumerate(UNITS):
        original = put_json(root / f"ARTIFICIAL_UNIT_{index:02d}.json", {
            "schema": "qualification.synthetic-zero-model-retention.v1",
            "unit": name, "is_actual_scientific_receipt": False,
            "Reader_HIA_optimizer_calls": 0,
        })
        records.append(phase_record(
            f"qualification.retention.{index}", stage="retention", category="unit_science",
            started=BASE, duration=0, receipt_sha=original["sha256"], unit=name))
    return records


class StructuralPlaceholder:
    """This deliberately synthetic predicate isolates the final budget gate."""
    events = []

    @staticmethod
    def summary():
        return {"closed_generations": 112, "complete_E_units": 56, "unresolved_units": 0,
                "is_actual_chain_result": False, "fixture_only_not_112_executions": True}
