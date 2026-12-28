"""One prospective exact scalar experiment, with durable attempted/returned work."""
import argparse
from dataclasses import asdict, is_dataclass
from fractions import Fraction as F
import hashlib
import itertools
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time
import traceback

from .reference import from_protocol

PROTOCOL_SHA256 = "ed6437e7aafa8a388f76e97f9b405030d26d0af7e21532d055af29dce918ccce"
SOURCE_NAMES = ("THEORY.md", "PROTOCOL.json", "README.md", "REVIEW_NOTES.md",
                "reference.py", "test_reference.py", "qualify.py", "test_qualify.py")
VECTOR_KINDS = ("endpoint", "uniform_blend", "heterogeneous_blend", "fixed_point_residual")


def plain(value):
    if isinstance(value, F):
        return str(value)
    if is_dataclass(value):
        return plain(asdict(value))
    if isinstance(value, dict):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [plain(x) for x in value]
    return value


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def durable_json(path, value):
    with path.open("x", encoding="utf-8") as handle:
        json.dump(plain(value), handle, sort_keys=True, indent=2)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())


class Journal:
    def __init__(self, path):
        self.handle = path.open("x", encoding="utf-8")
        self.counts = {}
        self.records = 0
        self.phases = {}
        self.active_phase = None

    def append(self, event, data):
        self.handle.write(json.dumps(plain(dict(sequence=self.records, event=event, data=data)),
                                     sort_keys=True, separators=(",", ":"))+"\n")
        self.handle.flush()
        os.fsync(self.handle.fileno())
        self.records += 1

    def call(self, kind, inputs, operation):
        count = self.counts.setdefault(kind, dict(attempted=0, returned=0))
        self.append("request", dict(kind=kind, ordinal=count["attempted"], inputs=inputs))
        count["attempted"] += 1
        result = operation()
        count["returned"] += 1
        self.append("returned", dict(kind=kind, ordinal=count["returned"]-1, result=result))
        return result

    def start_phase(self, name):
        require(self.active_phase is None, "phase already active")
        began = (time.perf_counter_ns(), time.process_time_ns())
        self.active_phase = (name, began)
        self.append("phase_started", dict(name=name))
        return began

    def finish_phase(self, name, began, complete=True):
        require(self.active_phase == (name, began), "phase identity mismatch")
        value = dict(wall_ns=time.perf_counter_ns()-began[0],
                     process_cpu_ns=time.process_time_ns()-began[1], complete=complete)
        self.phases[name] = value
        self.active_phase = None
        self.append("phase", dict(name=name, **value))

    def finish_interrupted_phase(self):
        if self.active_phase is not None:
            self.finish_phase(*self.active_phase, complete=False)

    def snapshot(self):
        return {k: dict(v, unfinished_internal_work=None if v["attempted"] != v["returned"] else 0)
                for k, v in self.counts.items()}

    def close(self):
        self.handle.close()


def source_binding(expected):
    folder = Path(__file__).resolve().parent
    root = Path(subprocess.check_output(["git", "-C", str(folder), "rev-parse", "--show-toplevel"],
                                        text=True).strip())
    head = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    require(head == expected, "source HEAD changed or differs from preregistered code commit")
    rows = []
    for name in SOURCE_NAMES:
        path = folder/name
        require(not path.is_symlink(), "symlink in bound source")
        raw = path.read_bytes()
        relative = path.relative_to(root).as_posix()
        committed = subprocess.check_output(["git", "-C", str(root), "show", expected+":"+relative])
        require(raw == committed, "working source differs from frozen Git bytes: "+relative)
        rows.append(dict(path=relative, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()))
    require(next(x["sha256"] for x in rows if x["path"].endswith("/PROTOCOL.json")) == PROTOCOL_SHA256,
            "original prospective protocol changed")
    return dict(commit=expected, files=rows)


def independent_endpoint(protocol, prefix, state):
    result = []
    for row, offset in zip(protocol[prefix+"_A"], protocol[prefix+"_b"]):
        total = F(offset)
        for coefficient, coordinate in zip(row, state):
            total += F(coefficient)*coordinate
        result.append(total)
    return tuple(result)


def compare_fixed_points(birth, first_gates, second_gates, first, second, i, j):
    distance = max(abs(a-b)/p for a, b, p in zip(first, second, birth.old.scales))
    bound = birth.drift(first_gates, second_gates)/(1-birth.old.alpha)
    return dict(first=i, second=j, distance=distance, bound=bound, passed=distance <= bound)


def experiment(protocol, journal):
    birth = from_protocol(protocol)
    require(len(birth.old.scales) == 4 and birth.old.alpha == F(5, 8), "registered dimension and gain")
    require(tuple(birth.row_separation) == tuple(F(x) for x in protocol["expected_row_separation"]),
            "exact row separations")
    vertices = list(itertools.product((F(-1), F(1)), repeat=4))
    endpoints = {}
    phase = journal.start_phase("independent_endpoint_calls")
    for vertex_index, state in enumerate(vertices):
        for prefix in ("old", "new"):
            result = journal.call("endpoint", dict(prefix=prefix, state=state),
                                  lambda prefix=prefix, state=state: independent_endpoint(protocol, prefix, state))
            require(all(abs(x) <= 1 for x in result), "endpoint image outside common box")
            endpoints[(vertex_index, prefix)] = result
    journal.finish_phase("independent_endpoint_calls", phase)
    phase = journal.start_phase("blended_maps_and_cached_endpoint_checks")
    uniforms = [tuple(F(j, 8) for _ in range(4)) for j in range(9)]
    heterogeneous = list(itertools.product((F(0), F(1)), repeat=4))
    comparison_coordinates = 0
    matrix_checks = 0
    for kind, gates_list in (("uniform_blend", uniforms), ("heterogeneous_blend", heterogeneous)):
        for gates in gates_list:
            matrix, offset = birth.coefficients(gates)
            row_radii = [sum((abs(a)*p for a, p in zip(row, birth.old.scales)), F(0)) for row in matrix]
            require(all(r <= birth.old.alpha*p and abs(b)+r <= p
                        for r, b, p in zip(row_radii, offset, birth.old.scales)),
                    "blended gain or box invariance")
            matrix_checks += 1
            journal.append("matrix_bounds", dict(gates=gates, row_radii=row_radii, offset=offset))
            for vertex_index, state in enumerate(vertices):
                result = journal.call(kind, dict(gates=gates, state=state),
                                      lambda gates=gates, state=state: birth.evaluate(gates, state))
                old, new = endpoints[(vertex_index, "old")], endpoints[(vertex_index, "new")]
                expected = tuple((1-g)*a+g*b for g, a, b in zip(gates, old, new))
                comparison_coordinates += 4
                journal.append("cached_endpoint_comparison",
                               dict(gates=gates, state=state, actual=result, expected=expected,
                                    equal=result == expected, new_endpoint_evaluations=0))
                require(result == expected, "functional blend differs from independent retained endpoints")
    journal.finish_phase("blended_maps_and_cached_endpoint_checks", phase)
    phase = journal.start_phase("exact_solves_and_residual_calls")
    solutions = []
    for gates in uniforms:
        solution = journal.call("fixed_point_solve", dict(gates=gates), lambda gates=gates: birth.fixed_point(gates))
        residual_image = journal.call("fixed_point_residual", dict(gates=gates, state=solution.state),
                                      lambda gates=gates, state=solution.state: birth.evaluate(gates, state))
        require(residual_image == solution.state, "nonzero exact fixed-point residual")
        solutions.append(solution)
    journal.finish_phase("exact_solves_and_residual_calls", phase)
    phase = journal.start_phase("fixed_point_pair_comparisons")
    for i, first in enumerate(solutions):
        for j, second in enumerate(solutions):
            comparison = journal.call(
                "fixed_point_pair_check", dict(first=i, second=j),
                lambda i=i, j=j, first=first, second=second: compare_fixed_points(
                    birth, uniforms[i], uniforms[j], first.state, second.state, i, j))
            require(comparison["passed"], "fixed-point continuity bound")
    journal.finish_phase("fixed_point_pair_comparisons", phase)
    phase = journal.start_phase("stage_and_weight_controls")
    active = (F(0),)*4
    first = birth.stage(active, None, (F(1, 1024),)*4, F(11, 16384))
    second = birth.stage(active, first.pending, (F(2, 1024),)*4, F(11, 16384))
    journal.append("aggregate_stage_control", dict(active=active, first=first, second=second))
    require(first.accepted and not second.accepted and second.pending == first.pending
            and first.drift == F(11, 16384) and second.drift == F(11, 8192),
            "aggregate refusal did not preserve first pending endpoint")
    raw_midpoint = ((F(4)+F(1, 16))/2)**2
    journal.append("weight_midpoint_counterexample",
                   dict(endpoint_gain=F(1, 4), raw_midpoint_gain=raw_midpoint,
                        functional_midpoint_gain=F(1, 4)))
    require(raw_midpoint == F(4225, 1024) and raw_midpoint > 1, "weight midpoint counterexample")
    journal.finish_phase("stage_and_weight_controls", phase)
    expected = dict(endpoint=32, uniform_blend=144, heterogeneous_blend=256,
                    fixed_point_solve=9, fixed_point_residual=9, fixed_point_pair_check=81)
    require(set(journal.counts) == set(expected), "unregistered work category")
    require(all(journal.counts[k] == dict(attempted=n, returned=n) for k, n in expected.items()),
            "registered actual work denominator")
    vector_calls = sum(journal.counts[k]["returned"] for k in VECTOR_KINDS)
    require(vector_calls == 441 and vector_calls*4 == 1764, "vector and row counts")
    return dict(row_separation=birth.row_separation, fixed_points=[x.state for x in solutions],
                max_explicit_elimination_numerator_bits=max(x.max_elimination_numerator_bits for x in solutions),
                max_explicit_elimination_denominator_bits=max(x.max_elimination_denominator_bits for x in solutions),
                integer_implementation_temporaries_measured=False, total_vector_evaluations=vector_calls,
                total_scalar_row_evaluations=vector_calls*4, cached_comparison_coordinates=comparison_coordinates,
                matrix_bound_checks=matrix_checks, fixed_point_solves=9, fixed_point_pair_checks=81,
                raw_midpoint_gain=raw_midpoint, first_stage=first, second_stage=second)


def run(output, expected):
    began, cpu = time.perf_counter_ns(), time.process_time_ns()
    child_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    output.mkdir(parents=True, exist_ok=False)
    journal = Journal(output/"OBSERVATIONS.jsonl")
    report = dict(schema="hepta.cell.functional-birth.exact-run.v1", passed=False,
                  expected_source=expected, python=sys.version, platform=platform.platform(),
                  native_calls=0, external_models_called=0, scheduler_executed=False,
                  online_training=False, semantic_utility_measured=False, live_birth=False,
                  production_owner=False, energy=None, external_costs_complete=False,
                  performance_claim=False, main_runs=1, retry_for_success=False)
    try:
        phase = journal.start_phase("source_binding_and_input_retention")
        source = source_binding(expected)
        report["source_before"] = source
        protocol = json.loads((Path(__file__).resolve().parent/"PROTOCOL.json").read_text())
        durable_json(output/"BOUND_INPUT.json", dict(protocol=protocol, source=source))
        journal.finish_phase("source_binding_and_input_retention", phase)
        report["result"] = experiment(protocol, journal)
        phase = journal.start_phase("source_recheck")
        report["source_after"] = source_binding(expected)
        require(report["source_after"] == source, "source changed during experiment")
        journal.finish_phase("source_recheck", phase)
        report["passed"] = True
    except Exception as exc:
        report["error"] = dict(type=type(exc).__name__, message=str(exc), traceback=traceback.format_exc())
        journal.append("failure", report["error"])
    finally:
        journal.finish_interrupted_phase()
        report["work"] = journal.snapshot()
        report["phases"] = journal.phases
        report["journal_records"] = journal.records
        journal.close()
    raw = (output/"OBSERVATIONS.jsonl").read_bytes()
    report["journal"] = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
    child_after = resource.getrusage(resource.RUSAGE_CHILDREN)
    report["cost"] = dict(wall_ns=time.perf_counter_ns()-began, process_cpu_ns=time.process_time_ns()-cpu,
                         child_user_cpu_seconds=child_after.ru_utime-child_before.ru_utime,
                         child_system_cpu_seconds=child_after.ru_stime-child_before.ru_stime,
                         scope="after CLI parse through source checks and journal readback; final report tail excluded",
                         includes_journal_fsync_and_reference_verification=True,
                         phases_must_not_be_summed_twice=True, final_report_tail_measured=False)
    durable_json(output/"RESULT.json", report)
    rows = [dict(path=p.name, bytes=p.stat().st_size, sha256=hashlib.sha256(p.read_bytes()).hexdigest())
            for p in sorted(output.iterdir()) if p.is_file()]
    durable_json(output/"MANIFEST.json", dict(schema="hepta.cell.functional-birth.evidence.v1", files=rows))
    print(json.dumps(plain(dict(passed=report["passed"], output=str(output), work=report["work"],
                                result=report.get("result"), error=report.get("error"))), sort_keys=True))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--expected-source", required=True)
    args = parser.parse_args()
    raise SystemExit(run(args.output, args.expected_source))
