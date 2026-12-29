"""Root-run owner metadata regressions. No frozen science module is imported."""
import ast
import hashlib
import json
from pathlib import Path
import sys
import types

ROOT = Path(__file__).resolve().parent


def load_class(relative, name, bindings):
    raw = (ROOT / relative).read_bytes()
    pins = json.loads((ROOT / "FAULT_SOURCE_PINS.json").read_bytes())
    assert {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()} == pins[relative]
    parsed = ast.parse(raw, filename=relative)
    found = [node for node in parsed.body if isinstance(node, ast.ClassDef) and node.name == name]
    assert len(found) == 1
    tree = ast.Module(body=found, type_ignores=[])
    namespace = {"__name__": "owner_metadata_regression", **bindings}
    exec(compile(tree, relative, "exec"), namespace)
    return namespace[name]


class FakeWork:
    created = []

    def __init__(self, seconds):
        self.total = 0
        self.deadline = seconds
        self.fail = None
        self.created.append(self)

    def hit(self, kind, *integers):
        self.total += 1
        if self.fail is not None:
            raise self.fail

    def report(self):
        return {"calls": self.total}


clock = types.SimpleNamespace(value=0)
clock.monotonic = lambda: clock.value
WorkBlocks = load_class("source/budget.py", "WorkBlocks", {
    "time": clock, "Work": FakeWork, "MAX_OPERATIONS": 2000000,
    "MAX_INTEGER_BITS": 4096, "BLOCK_WORK_CAP": 2000000,
    "TOTAL_WORK_CAP": 4000000, "SEEDS": (34101, 34102)})


def expect_error(action, kind):
    try:
        action()
    except kind as error:
        return error
    raise AssertionError("expected refusal did not occur")


def sequence_success():
    owner = WorkBlocks(100)
    first = owner.open(34101)
    assert type(first) is FakeWork and owner.original_hits[0].__self__ is first
    first.hit("first", 1)
    owner.finish(34101)
    second = owner.open(34102)
    second.hit("second", 2)
    owner.finish(34102)
    assert owner.total == 2 and len(owner.instances) == 2
    assert [x["complete"] for x in owner.report()["blocks"]] == [True, True]


def incomplete_seed_refusal():
    owner = WorkBlocks(100)
    owner.open(34101)
    expect_error(lambda: owner.open(34102), RuntimeError)
    assert len(owner.instances) == 1 and owner.first_error is not None
    expect_error(lambda: owner.open(34102), RuntimeError)
    assert len(owner.instances) == 1


def parent_primary_refusal():
    owner = WorkBlocks(100)
    work = owner.open(34101)
    primary = ValueError("parent hit failed")
    work.fail = primary
    assert expect_error(lambda: work.hit("injected"), ValueError) is primary
    assert owner.primary is primary and owner.total == work.total == 1
    expect_error(lambda: owner.open(34102), RuntimeError)
    assert owner.primary is primary and len(owner.instances) == 1


def block_cap_precharge_refusal():
    owner = WorkBlocks(100)
    work = owner.open(34101)
    work.total = 2000000  # synthetic counter state; no fake million operations
    expect_error(lambda: work.hit("over_cap"), RuntimeError)
    assert work.total == 2000000 and owner.total == 0
    assert owner.report()["rejected_before_parent"][0]["reason"] == "predeclared seed work cap"
    expect_error(lambda: owner.open(34102), RuntimeError)
    assert len(owner.instances) == 1


def aggregate_precharge_refusal():
    owner = WorkBlocks(100)
    work = owner.open(34101)
    owner.total = 4000000  # isolated guard state, not an executed-work claim
    expect_error(lambda: work.hit("over_total"), RuntimeError)
    assert work.total == 0 and owner.total == 4000000
    assert owner.report()["rejected_before_parent"][0]["reason"] == "predeclared total work cap"


def deadline_refusal():
    owner = WorkBlocks(100)
    work = owner.open(34101)
    clock.value = 101
    try:
        expect_error(lambda: work.hit("after_deadline"), RuntimeError)
        assert owner.total == work.total == 0
        expect_error(lambda: owner.open(34102), RuntimeError)
        assert len(owner.instances) == 1
    finally:
        clock.value = 0


def cleanup_preserves_primary():
    klass = load_class("source/inputs.py", "SavedInputs", {})
    owner = object.__new__(klass)
    errors = []
    owner.evidence = types.SimpleNamespace(record_error=lambda e, label: errors.append((e, label)))
    owner.report = {"cleanup": []}
    primary, cleanup = ValueError("read failure"), OSError("close failure")

    class BadClose:
        def close(self):
            raise cleanup

    actual = owner.close(BadClose(), "metadata-close", (primary, None))
    assert actual[0] is primary and errors[0][0] is cleanup
    assert owner.report["cleanup"] == [{"where": "metadata-close", "closed": False}]
    actual = owner.close(BadClose(), "metadata-close-sole", None)
    assert actual[0] is cleanup


def main():
    cases = [sequence_success, incomplete_seed_refusal, parent_primary_refusal,
             block_cap_precharge_refusal, aggregate_precharge_refusal,
             deadline_refusal, cleanup_preserves_primary]
    result = {"complete": False, "cases": [], "first_error": None,
              "science_imports": 0, "NN_P160_root_solver_calls": 0,
              "native_calls": 0, "H_processes": 0}
    for case in cases:
        row = {"name": case.__name__, "passed": False}
        result["cases"].append(row)
        try:
            case()
            row["passed"] = True
        except BaseException as error:
            result["first_error"] = {"type": type(error).__name__, "message": str(error)}
            break
    result["complete"] = result["first_error"] is None and len(result["cases"]) == len(cases)
    result["loaded_science_modules"] = sorted(name for name in sys.modules
                                             if name.startswith(("radial_", "enclosure")))
    if result["loaded_science_modules"]:
        result["complete"] = False
    print(json.dumps(result, sort_keys=True))
    return 0 if result["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
