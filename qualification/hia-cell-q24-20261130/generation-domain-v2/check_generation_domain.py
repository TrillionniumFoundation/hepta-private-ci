"""Reproduce the generation-domain fix without rewriting historical native evidence."""
from pathlib import Path
import argparse
import copy
import importlib.util
import json
import resource
import time

ROOT = Path(__file__).resolve().parent
START = time.perf_counter()


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(original):
    fixed = load_module("fixed_compiler", ROOT / "compile_cell_head_hia.py")
    plan = json.loads((ROOT / "PROTOCOL.json").read_bytes())
    for name, pin in plan["inputs"].items():
        raw = (original / name).read_bytes()
        assert len(raw) == pin["bytes"] and fixed.sha(raw) == pin["sha256"], name
    old = load_module("historical_compiler", original / "compile_cell_head_hia.py")
    old_text = (original / "compile_cell_head_hia.py").read_text()
    before = '    integer(head["generation"], 0, (1 << 64) - 1, "generation")'
    after = '    integer(head["generation"], 1, (1 << 64) - 1, "generation")'
    assert old_text.count(before) == 1
    assert old_text.replace(before, after) == (ROOT / "compile_cell_head_hia.py").read_text()
    checks = []
    archived_observations = 0
    for name, count in [("primary", 48), ("cancellation", 3)]:
        head = json.loads((original / (name.upper() + "_HEAD.json")).read_bytes())
        program, binding = fixed.compile_head(head, fixed.layout(head["input_width"]))
        assert fixed.wire(program) == (original / (name + ".core.json")).read_bytes()
        assert binding == json.loads((original / (name.upper() + "_BINDING.json")).read_bytes())
        historical = json.loads((original / (name.upper() + "_NATIVE.json")).read_bytes())
        native, cases = historical["native"], historical["cases"]
        report = native["report"]
        assert native["status"] == "returned" and native["termination_confirmed"] is True
        assert report["complete"] is True and report["repetitions"] == 1 and report["warmup"] == 0
        assert report["planned_cases"] == report["completed_cases"] == report["measured_calls"] == count
        observations = report["observations"]
        assert type(observations) is list and len(observations) == len(cases) == count
        for case, observation in zip(cases, observations):
            assert observation["status"] == "returned" and observation["mismatch"] is False
            assert observation["values"] == case["expected"]["values"]
            row = int(case["function"].removeprefix("row_"))
            assert observation["values"] == [fixed.reference_row(head, row, case["arguments"])]
        archived_observations += count
        checks.append({"name": name + "_codegen_and_archived_cardinality", "passed": True,
                       "canonical_core_sha256": fixed.sha(fixed.wire(program)),
                       "archived_observations": count, "fresh_native_execution": False})
    primary = json.loads((original / "PRIMARY_HEAD.json").read_bytes())
    zero = copy.deepcopy(primary)
    zero["generation"] = 0
    zero["head_digest"] = fixed.head_digest(zero)
    old.compile_head(zero, old.layout(zero["input_width"]))
    try:
        fixed.compile_head(zero, fixed.layout(zero["input_width"]))
    except ValueError as error:
        assert str(error) == "generation"
    else:
        raise AssertionError("zero generation accepted")
    checks.append({"name": "zero_generation_recomputed_digest_regression", "passed": True,
                   "historical_compiler_accepted": True, "corrected_compiler_refused": True,
                   "head_digest": zero["head_digest"]})
    for name, generation in [("generation_one", 1), ("generation_u64_max", (1 << 64) - 1)]:
        head = copy.deepcopy(primary)
        head["generation"] = generation
        head["head_digest"] = fixed.head_digest(head)
        program, binding = fixed.compile_head(head, fixed.layout(head["input_width"]))
        assert old.compile_head(head, old.layout(head["input_width"])) == (program, binding)
        checks.append({"name": name, "passed": True, "generation": str(generation),
                       "native_execution": False})
    for name, generation in [("negative_generation", -1), ("generation_above_u64", 1 << 64),
                             ("boolean_generation", True)]:
        head = copy.deepcopy(primary)
        head["generation"] = generation
        try:
            fixed.compile_head(head, fixed.layout(head["input_width"]))
        except ValueError as error:
            assert str(error) == "generation"
        else:
            raise AssertionError(name + " accepted")
        checks.append({"name": name, "passed": True, "refused": True})
    assert [row["name"] for row in checks] == plan["case_roster"]
    usage = resource.getrusage(resource.RUSAGE_SELF)
    result = {"schema": "hepta.research.cell-head-generation-domain-result.v2", "status": "passed",
              "protocol_sha256": fixed.sha((ROOT / "PROTOCOL.json").read_bytes()),
              "source_sha256": fixed.sha((ROOT / "compile_cell_head_hia.py").read_bytes()),
              "runner_sha256": fixed.sha(Path(__file__).read_bytes()), "checks": checks,
              "archived_observations_rechecked": archived_observations,
              "fresh_native_calls": 0, "rust_crate_execution": False,
              "wall_seconds": time.perf_counter() - START,
              "self_cpu_seconds": usage.ru_utime + usage.ru_stime,
              "training": False, "adoption": False}
    with (ROOT / "RESULT.json").open("xb") as stream:
        stream.write(fixed.wire(result) + b"\n")
    files = {p.name: {"bytes": p.stat().st_size, "sha256": fixed.sha(p.read_bytes())}
             for p in sorted(ROOT.iterdir()) if p.is_file()}
    with (ROOT / "MANIFEST.json").open("xb") as stream:
        stream.write(fixed.wire({"schema": "hepta.research.input-domain-manifest.v2", "files": files}) + b"\n")
    print(json.dumps(result, sort_keys=True), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original", type=Path, default=ROOT.parent)
    run(parser.parse_args().original.resolve())
