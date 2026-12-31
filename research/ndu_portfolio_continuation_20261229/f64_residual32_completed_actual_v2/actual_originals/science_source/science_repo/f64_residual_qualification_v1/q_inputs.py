"""Keep exact fixture types and all inputs before the first of the fixed 32 calls."""
import importlib
import importlib.util
import sys
from .q_contract import CASE_IDS, CORE_PACKAGE, ERROR_CODES, FIXTURE_MODULE
from .q_io import encoded, json_read, pin_bytes, require


def scalar(value):
    if type(value) is bool:
        return {"type": "bool", "value": value}
    require(type(value) is int and abs(value).bit_length() <= 65, "INPUT_SCALAR_BITS")
    return {"type": "int", "hex": format(value, "x")}


def snapshot(case, api, live):
    live["input_snapshot_calls"] += 1
    p = case.problem
    if type(p) is bool:
        problem = scalar(p)
    else:
        require(type(p) is api.WordProblem and type(p.profile) is api.ProfileWords,
                "FIXTURE_NOMINAL_PROBLEM")
        require(type(p.atoms) in (tuple, list) and len(p.atoms) <= 5, "FIXTURE_ATOM_CONTAINER")
        atoms = []
        for atom in p.atoms:
            require(type(atom) is api.CountAtomWords, "FIXTURE_NOMINAL_ATOM")
            atoms.append({"type": "CountAtomWords", "count": scalar(atom.count),
                          "value": scalar(atom.value)})
        problem = {"type": "WordProblem", "profile": {"type": "ProfileWords",
            "fields": {k: scalar(getattr(p.profile, k)) for k in
                       ("delta", "rho", "lam", "beta", "bound", "reward_bound")}},
            "atoms": {"type": type(p.atoms).__name__, "items": atoms},
            "reward": scalar(p.reward), "candidate": scalar(p.candidate)}
    raw = encoded({"schema": "hepta.f64-residual-qualification.input.v1",
                    "case_name": case.name, "problem": problem,
                    "expected_error": case.expected_error,
                    "call_overrides": [[key, scalar(value)] for key, value in case.call_overrides]})
    live["input_snapshot_completed"] += 1
    return raw


def load_cases(root, checkpoint, live):
    checkpoint()
    sys.path.insert(0, str(root / "core/science_repo"))
    api = importlib.import_module(CORE_PACKAGE)
    require(FIXTURE_MODULE not in sys.modules, "FIXTURE_MODULE_ALREADY_PRESENT")
    spec = importlib.util.spec_from_file_location(FIXTURE_MODULE, root / "core/fixtures/fixed_cases.py")
    require(spec is not None and spec.loader is not None, "FIXTURE_MODULE_SPEC")
    fixture = importlib.util.module_from_spec(spec)
    sys.modules[FIXTURE_MODULE] = fixture
    spec.loader.exec_module(fixture)
    checkpoint()
    live["fixture_factory_calls"] += 1
    positive = fixture.positive_cases()
    live["fixture_factory_completed"] += 1
    checkpoint()
    live["fixture_factory_calls"] += 1
    rejected = fixture.rejection_cases()
    live["fixture_factory_completed"] += 1
    checkpoint()
    require(type(positive) is tuple and type(rejected) is tuple
            and len(positive) == 10 and len(rejected) == 22, "FIXED_FACTORY_COUNTS")
    cases = positive + rejected
    plan = json_read(root / "core/FIXED_QUALIFICATION_PLAN_V1.json")
    names = [r["id"] for r in plan["positive"] + plan["rejections"]]
    require([c.name for c in cases] == names, "FIXED_CASE_FULL_NAMES")
    for index, case in enumerate(cases):
        expected_code = None if index < 10 else ERROR_CODES[index - 10]
        override = (("operation_limit", 1),) if index == 30 else (
                    (("deadline_ns", 0),) if index == 31 else ())
        require(type(case) is fixture.FixedCase and case.name[:3] == CASE_IDS[index]
                and case.expected_error == expected_code and case.call_overrides == override,
                "FIXED_CASE_CONTRACT")
    return api, cases


def freeze_inputs(cases, api, writer, checkpoint, live):
    originals, rows = {}, []
    for cid, case in zip(CASE_IDS, cases):
        checkpoint()
        raw = snapshot(case, api, live)
        originals[cid] = raw
        rows.append({"case_id": cid, "name": case.name,
                     "input": writer.raw("cases/" + cid + "/INPUT.json", raw)})
    writer.write("INPUT_SEAL.json", {"schema": "hepta.f64-residual-qualification.input-seal.v1",
        "cases": rows, "candidate_calls": 0, "fixture_factory_calls": 2,
        "all_originals_before_first_candidate": True, "source": "actual_complete_typed_bytes"})
    return originals


def verify_inputs(cases, api, originals, checkpoint, live):
    rows = []
    for cid, case in zip(CASE_IDS, cases):
        checkpoint()
        raw = snapshot(case, api, live)
        require(raw == originals[cid], "FINAL_INPUT_CHANGED:" + cid)
        rows.append({"case_id": cid, **pin_bytes(raw), "unchanged": True})
    return rows
