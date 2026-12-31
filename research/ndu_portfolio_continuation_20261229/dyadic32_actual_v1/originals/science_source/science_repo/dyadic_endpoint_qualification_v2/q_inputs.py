"""Original fixture factories once, then complete typed inputs before any candidate."""
import hashlib
import importlib.util
import sys
from .q_admission import FIXTURE_NAME
from .q_contract import CASE_IDS, POSITIVE_IDS, REJECTION_CODES
from .q_io import require
from .q_snapshot import snapshot


def load_fixture(root):
    source = root / "core/fixtures/fixed_cases.py"
    sys.path.insert(0, str(root / "core/science_repo"))
    require(FIXTURE_NAME not in sys.modules, "FIXTURE_ALREADY_IMPORTED")
    spec = importlib.util.spec_from_file_location(FIXTURE_NAME, source)
    require(spec is not None and spec.loader is not None, "FIXTURE_MODULE_SPEC")
    module = importlib.util.module_from_spec(spec)
    sys.modules[FIXTURE_NAME] = module
    spec.loader.exec_module(module)
    require(module.POSITIVE_IDS == POSITIVE_IDS and module.NEGATIVE_SPECS == REJECTION_CODES,
            "FIXTURE_DECLARATIONS")
    return module


def build_cases(fixture):
    positive = fixture.positive_cases()
    rejected = fixture.rejection_cases()
    require(type(positive) is tuple and type(rejected) is tuple, "FACTORY_RETURN_TYPE")
    require(tuple(x[0] for x in positive) == POSITIVE_IDS, "POSITIVE_FIXTURE_ORDER")
    require(tuple((x[0], x[3]) for x in rejected) == REJECTION_CODES, "REJECTION_FIXTURE_ORDER")
    rows = [{"case_id": name, "request": request, "keywords": {}, "expected_error": None}
            for name, request in positive]
    for name, request, keywords, code in rejected:
        expected = {"deadline_ns": 0} if name == "R15_preexpired_deadline" else (
            {"operation_limit": 1} if name == "R16_budget_before_second_check" else {})
        require(type(keywords) is dict and keywords == expected, "FIXTURE_CALL_OVERRIDES")
        rows.append({"case_id": name, "request": request, "keywords": dict(keywords),
                     "expected_error": code})
    require(tuple(row["case_id"] for row in rows) == CASE_IDS, "FIXTURE_CASE_ORDER")
    return tuple(rows)


def freeze_inputs(cases, writer, checkpoint):
    rows = []
    for case in cases:
        checkpoint()
        data = snapshot(case["request"])
        pin = writer.raw("inputs/" + case["case_id"] + ".bin", data)
        rows.append({"case_id": case["case_id"], "input": pin,
                     "expected_error": case["expected_error"], "keywords": case["keywords"]})
    writer.write("inputs/INPUT_MANIFEST.json", {
        "schema": "hepta.dyadic-qualification.fixed-inputs.v2", "cases": rows,
        "positive_factory_calls": 1, "rejection_factory_calls": 1,
        "candidate_calls_so_far": 0, "sha256_authority": "complete_actual_typed_input_bytes"})
    return {row["case_id"]: row for row in rows}


def verify_inputs(cases, pins, writer, checkpoint):
    rows = []
    for case in cases:
        checkpoint()
        data = snapshot(case["request"])
        expected = pins[case["case_id"]]
        actual = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        require(actual == {k: expected["input"][k] for k in actual}, "INPUT_CHANGED")
        require(case["keywords"] == expected["keywords"]
                and case["expected_error"] == expected["expected_error"], "INPUT_METADATA_CHANGED")
        rows.append({"case_id": case["case_id"], **actual, "unchanged": True})
    writer.write("inputs/INPUT_AFTER.json", {"cases": rows, "unchanged": True})
