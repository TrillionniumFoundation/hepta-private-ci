import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import sys
import time
import types
from unittest.mock import patch

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
import numpy


def identity(payload):
    return {"bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}


def load_verified_modules(source_root, payloads):
    intervals = types.ModuleType("independent_bound_intervals")
    intervals.__file__ = str(source_root / "intervals.py")
    exec(compile(payloads["intervals.py"], intervals.__file__, "exec"), intervals.__dict__)
    gate = types.ModuleType("independent_bound_legacy_gate")
    gate.__file__ = str(source_root / "gate.py")
    with patch.dict(sys.modules, {"intervals": intervals}):
        exec(compile(payloads["gate.py"], gate.__file__, "exec"), gate.__dict__)
    bound = types.ModuleType("independent_bound_wrapper")
    bound.__file__ = str(source_root / "bound_gate.py")
    with patch.dict(sys.modules, {"intervals": intervals, "gate": gate}):
        exec(compile(payloads["bound_gate.py"], bound.__file__, "exec"), bound.__dict__)
    return intervals, gate, bound


def hydrate(gate, records):
    for cohort in gate.cohorts:
        data = records[cohort]
        moment = gate.moments[cohort]
        assert data["scale"] == 1 << 32 and data["count"] == (512 if cohort == "pooled" else 256)
        assert len(data["lower_sum"]) == len(moment.lower_sum)
        for lower, upper, low, high in zip(data["lower_sum"], data["upper_sum"], data["square_low"], data["square_high"], strict=True):
            assert -data["count"] * (1 << 39) <= lower <= upper <= data["count"] * (1 << 39)
            assert 0 <= low < 1 << 64 and 0 <= high < 1 << 64
            assert (high << 64) + low <= data["count"] * (1 << 78)
        moment.count = data["count"]
        for field in ("lower_sum", "upper_sum", "square_low", "square_high"):
            setattr(moment, field, numpy.asarray(data[field], dtype=numpy.int64 if field.endswith("sum") else numpy.uint64))


def records(gate):
    return {cohort: gate.moments[cohort].record() for cohort in gate.cohorts}


def root_upper(value):
    numerator = value.numerator << 160
    root = math.isqrt(numerator // value.denominator)
    root += root * root * value.denominator < numerator
    return Fraction(root, 1 << 80)


def reconstruct(gate, saved_report):
    coordinates = 0
    for cohort in gate.cohorts:
        moment = gate.moments[cohort]
        data = moment.record()
        count, scale = data["count"], data["scale"]
        block = len(gate.grid[cohort]) + 2
        for group_index, group in enumerate(gate.groups):
            bounds = []
            for offset in range(block):
                position = group_index * block + offset
                lower, upper = data["lower_sum"][position], data["upper_sum"][position]
                squares = (data["square_high"][position] << 64) + data["square_low"][position]
                minimum_square = 0 if lower <= 0 <= upper else min(abs(lower), abs(upper)) ** 2
                variance = Fraction(count * squares - minimum_square, count * (count - 1) * scale * scale)
                bound = Fraction(lower, count * scale) - root_upper(2 * variance * gate.logarithm / count)
                bound -= 7 * gate.widths[cohort][position] * gate.logarithm / (3 * (count - 1))
                bounds.append(bound)
                coordinates += 1
            smallest = min(range(block - 2), key=bounds.__getitem__)
            values = {"mean": bounds[-2], "calls": bounds[-1], "risk": bounds[smallest] - gate.penalty}
            values["J"] = values["mean"] + values["risk"] / 4 + values["calls"] / 100
            row = next(item for item in saved_report["summaries"] if (item["cohort"], item["law"], item["label"], item["parent"]) == (cohort, *group))
            assert all(value == Fraction(row["lower_bounds"][name]["exact"]) for name, value in values.items())
            assert Fraction(row["risk_bottleneck_eta"]) == gate.grid[cohort][smallest]
    return coordinates


def run(options):
    source_root, design_root = options.source.resolve(), options.design.resolve()
    result_raw = (source_root / "bound_run1/RESULT.public.json").read_bytes()
    assert identity(result_raw)["sha256"] == "c99fc5953dddb3964e4331de7f269a541ac51f5d12207728d8e369df92e79ebf"
    result = json.loads(result_raw)
    freeze_raw = (source_root / "bound_run1/SOURCE_FREEZE.json").read_bytes()
    assert result["completed"] and identity(freeze_raw) == result["source_freeze"]
    freeze = json.loads(freeze_raw)
    sources = {name: (source_root / name).read_bytes() for name in freeze["source_pins"]}
    assert all(identity(payload) == freeze["source_pins"][name] for name, payload in sources.items())
    core, legacy, wrapper = load_verified_modules(source_root, sources)
    assert {name: list(value) for name, value in wrapper.DESIGN_PINS.items()} == freeze["design_pins"]
    assert {name: list(value) for name, value in wrapper.CORE_PINS.items()} == freeze["original_core_pins"]
    design_bytes = {name: (design_root / name).read_bytes() for name in wrapper.DESIGN_PINS}
    for name, payload in design_bytes.items():
        assert (len(payload), identity(payload)["sha256"]) == wrapper.DESIGN_PINS[name]
    reads = Counter()
    original_read = Path.read_bytes
    expected_paths = {design_root / name for name in wrapper.DESIGN_PINS} | {source_root / name for name in wrapper.CORE_PINS}
    def counted_read(path):
        absolute = path.resolve()
        assert absolute in expected_paths
        reads[absolute] += 1
        assert reads[absolute] == 1
        return original_read(path)
    with patch.object(Path, "read_bytes", counted_read):
        bound = wrapper.SourceBoundPopulationGate(design_root)
    assert set(reads) == expected_paths and set(reads.values()) == {1}
    original = legacy.PopulationGate(design_root)
    for field in ("grid", "etas", "upper", "groups", "penalty", "logarithm", "widths"):
        assert getattr(bound, field) == getattr(original, field)
    moments_raw = (source_root / "run2/MOMENT_INTERVALS.public.json").read_bytes()
    assert identity(moments_raw) == freeze["saved_integer_moments"]
    moment_records = json.loads(moments_raw)
    hydrate(bound, moment_records)
    saved_raw = (source_root / "run2/EXPOSED_PILOT_BOUND_DIAGNOSTIC.public.json").read_bytes()
    assert identity(saved_raw)["sha256"] == "d8de5f77ada145a4f2479500e456aa6742c6930a26bed2cc92c833ad5b28275f"
    saved_report = json.loads(saved_raw)
    coordinate_count = reconstruct(bound, saved_report)
    scope_reports = {}
    for scope in ("exposed-pilot-qualification", "prospective-fixed-sample-conditional-bound"):
        report = bound.report(scope)
        assert report["summaries"] == saved_report["summaries"]
        assert type(report["current_population_qualification"]) is bool and report["current_population_qualification"] is False
        assert report["production_adoption"] is False and report["design_source_bound"] is True
        assert report["external_sampling_and_provenance_gate"] == "not_performed_by_this_numerical_component"
        scope_reports[scope] = {"population_flag": False, "population_flag_type": "bool", "passing_groups": sum(item["finite_sample_inequalities_pass"] for item in report["summaries"])}
    altered = {}
    altered["PROTOCOL.json"] = design_bytes["PROTOCOL.json"].replace(b'"131/10"', b'"130/10"', 1)
    reference = json.loads(design_bytes["run1/RESULT.public.json"])
    eta = reference["thresholds"][0]["eta"]
    replacement_eta = ("3" if eta[0] != "3" else "4") + eta[1:]
    altered["run1/RESULT.public.json"] = design_bytes["run1/RESULT.public.json"].replace(json.dumps(eta).encode(), json.dumps(replacement_eta).encode(), 1)
    grids = json.loads(design_bytes["run1/SOURCE_GRIDS.public.json"])
    threshold = grids["iid"]["thresholds"][0]
    numerator, denominator = threshold.split("/")
    replacement_threshold = numerator[:-1] + ("2" if numerator[-1] != "2" else "3") + "/" + denominator
    altered["run1/SOURCE_GRIDS.public.json"] = design_bytes["run1/SOURCE_GRIDS.public.json"].replace(json.dumps(threshold).encode(), json.dumps(replacement_threshold).encode(), 1)
    rejected = []
    for name, bad_bytes in altered.items():
        assert len(bad_bytes) == len(design_bytes[name]) and bad_bytes != design_bytes[name]
        target = design_root / name
        def changed_read(path):
            return bad_bytes if path.resolve() == target else original_read(path)
        with patch.object(Path, "read_bytes", changed_read):
            try:
                wrapper.SourceBoundPopulationGate(design_root)
            except ValueError as error:
                assert str(error) == "BOUND_INPUT_IDENTITY"
                rejected.append(name)
            else:
                raise AssertionError("SAME_LENGTH_MODIFIED_DESIGN_ACCEPTED")
    rejected_cores = []
    for name in wrapper.CORE_PINS:
        target = source_root / name
        changed_bytes = sources[name][:-1] + (b"\r" if sources[name][-1:] != b"\r" else b"\n")
        def changed_core(path):
            return changed_bytes if path.resolve() == target else original_read(path)
        with patch.object(Path, "read_bytes", changed_core):
            try:
                wrapper.SourceBoundPopulationGate(design_root)
            except ValueError as error:
                assert str(error) == "BOUND_INPUT_IDENTITY"
                rejected_cores.append(name)
            else:
                raise AssertionError("CHANGED_CORE_ACCEPTED")
    before = records(bound)
    mismatch = wrapper.SourceBoundPopulationGate(design_root)
    mismatch.design_binding = (("different-design-fixture", 0, "0" * 64),)
    for incompatible in (original, mismatch):
        try:
            bound.merge(incompatible)
        except ValueError as error:
            assert str(error) == "BOUND_MERGE_IDENTITY"
        else:
            raise AssertionError("INCOMPATIBLE_MERGE_ACCEPTED")
        assert records(bound) == before
    complete, first_shard, second_shard = (wrapper.SourceBoundPopulationGate(design_root) for unused in range(3))
    for position, domain in enumerate(("iid", "ood", "iid", "ood")):
        shard = first_shard if position < 2 else second_shard
        for cohort in ("pooled", domain):
            dimension = len(complete.moments[cohort].lower_sum)
            values = ((numpy.arange(dimension) + position) % 9 - 4) / 8
            complete.moments[cohort].update((values, values))
            shard.moments[cohort].update((values, values))
    first_shard.merge(second_shard)
    assert records(first_shard) == records(complete)
    old_freeze = json.loads((source_root / "run2/SOURCE_FREEZE.json").read_bytes())
    assert all(identity((source_root / name).read_bytes()) == pin for name, pin in old_freeze["source_pins"].items())
    assert all((source_root / name).read_bytes() == payload for name, payload in sources.items())
    assert all((design_root / name).read_bytes() == payload for name, payload in design_bytes.items())
    return {"completed": True, "result": identity(result_raw), "source_pins": freeze["source_pins"],
            "review_source": identity(Path(__file__).read_bytes()), "design_pins": freeze["design_pins"],
            "constructor_reads": {"core_files": 2, "design_files": 3, "reads_per_file": 1, "repeated_read_would_fail": True},
            "all_numerical_configuration_equal_to_qualified_core": True, "exact_LCBs_reconstructed": coordinate_count,
            "exact_group_summaries_unchanged": 24, "scope_reports": scope_reports,
            "same_length_design_changes_rejected": rejected, "same_length_core_changes_rejected": rejected_cores,
            "unbound_and_different_binding_merges_rejected_atomically": 2,
            "nonempty_compatible_integer_merge_equal": True, "synthetic_merge_rows": 4,
            "synthetic_merge_is_not_scientific_sampling": True, "old_run2_source_files_unchanged": True,
            "design_and_wrapper_sources_unchanged": True, "integer_moments": identity(moments_raw),
            "original_diagnostic": identity(saved_raw), "prior_two_API_gaps_closed_for_qualified_entrypoint": True,
            "external_process_source_closure_still_required": True, "shard_disjointness_not_verified_by_component": True,
            "new_scientific_worlds": 0, "PMFS_read_or_generated": 0, "Actor_calls": 0, "entropy_calls": 0,
            "current_population_qualification": False, "production_capability_claim": False,
            "lazy_evaluator_and_cloud_runtime_not_reviewed_in_this_task": True}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--design", type=Path, required=True)
    options = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU, (15, 18))
    started_cpu = time.process_time()
    try:
        result = run(options)
    except Exception as error:
        trace = error.__traceback__
        while trace.tb_next is not None:
            trace = trace.tb_next
        result = {"completed": False, "error_type": type(error).__name__, "error": str(error), "error_line": trace.tb_lineno}
    result["CPU_seconds"] = time.process_time() - started_cpu
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    sys.exit(main())
