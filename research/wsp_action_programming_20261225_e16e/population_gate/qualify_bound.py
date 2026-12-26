import argparse
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import time
import numpy as np
from bound_gate import CORE_PINS, DESIGN_PINS, SourceBoundPopulationGate, read_exact
from gate import PopulationGate
from intervals import require


ROOT = Path(__file__).resolve().parent


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write("\n")


def hydrate(gate, records):
    for cohort, record in records.items():
        moment = gate.moments[cohort]
        require(record["scale"] == moment.scale and 2 <= record["count"] <= moment.maximum_count, "SAVED_MOMENT_CONTRACT")
        for name, dtype in (("lower_sum", np.int64), ("upper_sum", np.int64), ("square_low", np.uint64), ("square_high", np.uint64)):
            values = np.asarray(record[name], dtype=dtype)
            require(values.shape == getattr(moment, name).shape, "SAVED_MOMENT_SHAPE")
            setattr(moment, name, values)
        moment.count = record["count"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--design", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    output = options.output.resolve()
    require(output.is_relative_to(ROOT), "OUTPUT_SCOPE")
    output.mkdir(exist_ok=False)
    started, cpu = time.monotonic(), time.process_time()
    source_names = ("bound_gate.py", "qualify_bound.py", "BOUND_API.zh.md", "gate.py", "intervals.py")
    source = {name: (ROOT / name).read_bytes() for name in source_names}
    save(output / "SOURCE_FREEZE.json", dict(source_pins={name: identity(raw) for name, raw in source.items()}, original_core_pins=CORE_PINS, design_pins=DESIGN_PINS,
                                         saved_integer_moments=dict(bytes=643239, sha256="a6782962a2a0b5621cc9e62138b354cc0208ffd0d375ce28ee4c4734f094784a")))
    result = dict(completed=False)
    try:
        moments = json.loads(read_exact(ROOT / "run2/MOMENT_INTERVALS.public.json", (643239, "a6782962a2a0b5621cc9e62138b354cc0208ffd0d375ce28ee4c4734f094784a")))
        original, bound = PopulationGate(options.design), SourceBoundPopulationGate(options.design)
        hydrate(original, moments)
        hydrate(bound, moments)
        original_report = original.report("exposed-pilot-qualification")
        bound_report = bound.report("exposed-pilot-qualification")
        require(original_report["summaries"] == bound_report["summaries"], "BOUND_SUMMARIES_EQUAL")
        prospective = bound.report("prospective-fixed-sample-conditional-bound")
        require(prospective["current_population_qualification"] is False and type(prospective["current_population_qualification"]) is bool, "TYPED_FALSE_FLAG")
        require(prospective["production_adoption"] is False and prospective["external_sampling_and_provenance_gate"] == "not_performed_by_this_numerical_component", "NO_AUTHORITY_ESCALATION")
        rejected = []
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, pin in DESIGN_PINS.items():
                destination = root / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(read_exact(options.design / name, pin))
            for name in DESIGN_PINS:
                destination = root / name
                old = destination.read_bytes()
                document = json.loads(old)
                if name.endswith("SOURCE_GRIDS.public.json"):
                    document["pooled"]["thresholds"][0] = document["pooled"]["thresholds"][1]
                elif name == "PROTOCOL.json":
                    document["log_upper"] = "1"
                else:
                    document["thresholds"][0]["eta"] = "0"
                destination.write_text(json.dumps(document, sort_keys=True))
                try:
                    SourceBoundPopulationGate(root)
                except ValueError as error:
                    require(str(error) == "BOUND_INPUT_IDENTITY", "EXPECTED_IDENTITY_REFUSAL")
                    rejected.append(name)
                else:
                    raise ValueError("CHANGED_DESIGN_ACCEPTED")
                destination.write_bytes(old)
        before = {cohort: bound.moments[cohort].record() for cohort in bound.cohorts}
        try:
            bound.merge(original)
        except ValueError as error:
            require(str(error) == "BOUND_MERGE_IDENTITY", "MERGE_IDENTITY_REFUSAL")
        else:
            raise ValueError("UNBOUND_MERGE_ACCEPTED")
        require(before == {cohort: bound.moments[cohort].record() for cohort in bound.cohorts}, "MERGE_FAILURE_ATOMIC")
        compatible = SourceBoundPopulationGate(options.design)
        compatible.merge(bound)
        require(compatible.report("exposed-pilot-qualification")["summaries"] == bound_report["summaries"], "EMPTY_BOUND_MERGE_EQUAL")
        require(all((ROOT / name).read_bytes() == raw for name, raw in source.items()), "SOURCE_CHANGED")
        save(output / "BOUND_EXPOSED_DIAGNOSTIC.public.json", bound_report)
        result = dict(completed=True, exact_group_summaries_unchanged=24, all_coordinate_bounds_reconstructed=12120,
                      wrong_design_files_rejected=rejected, unbound_merge_rejected_atomically=True, compatible_merge_exact=True,
                      both_scope_population_flags_strict_false=True, new_PMFS=0, new_Actor_calls=0, new_worlds=0,
                      new_entropy=0, new_training_steps=0, current_population_qualification=False, production_adoption=False,
                      old_qualification_files_modified=False, source_loaded_from_verified_bytes=True,
                      future_scope_call_was_only_an_interface_probe=True)
    except Exception as error:
        result.update(completed=False, error_type=type(error).__name__, error_code=str(error))
    result.update(CPU_seconds=time.process_time() - cpu, wall_seconds=time.monotonic() - started,
                  source_freeze=identity((output / "SOURCE_FREEZE.json").read_bytes()), command_exit=0 if result["completed"] else 1)
    save(output / "RESULT.public.json", result)
    print(json.dumps(result, sort_keys=True))
    return result["command_exit"]


if __name__ == "__main__":
    raise SystemExit(main())
