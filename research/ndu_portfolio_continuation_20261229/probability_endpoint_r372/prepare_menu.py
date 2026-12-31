"""Create exact input metadata and a pre-execution freeze; never import candidates."""
import ast
from fractions import Fraction as Q
import hashlib
import json
from pathlib import Path


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def write(path, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
    if path.read_bytes() != raw:
        raise OSError("metadata readback")
    return pin(raw)


base = Path(__file__).resolve().parent
saved_path = base.parent / "ndu_r372_probability_solver/actual_v1/RESULT.json"
raw = saved_path.read_bytes()
expected = {"bytes": 103722, "sha256": "5926fb114293eeee059d523ee82097884285b8bcff684872908e7ae81b8cdb6c"}
if pin(raw) != expected:
    raise ValueError("unchanged original 40-case actual")
saved = json.loads(raw)
cases = [{k: row[k] for k in ("id", "p", "values", "beta", "delta")} for row in saved["results"]]
if len(cases) != 40 or not saved["passed"] or not saved["complete"]:
    raise ValueError("complete original case set")
bases = {row["id"]: row for row in cases if row["id"] in ("interior", "active_face")}
middles, endpoints = [], []
for key in ("interior", "active_face"):
    old = bases[key]
    for law_sign, law_label in ((-1, "law_minus"), (1, "law_plus")):
        dp = (Q(law_sign, 64), Q(-law_sign, 64))
        middle = {**old, "id": key + "_" + law_label, "base": key,
                  "p": [str(Q(x) + dx) for x, dx in zip(old["p"], dp)], "dp": list(map(str, dp))}
        middles.append(middle)
        for value_sign, value_label in ((-1, "value_minus"), (1, "value_plus")):
            d = (Q(value_sign, 64), Q(value_sign, 128))
            endpoints.append({k: v for k, v in {**middle, "id": middle["id"] + "_" + value_label,
                              "middle": middle["id"], "d": list(map(str, d)), "cost_change": "0",
                              "values": [str(Q(y) + dy) for y, dy in zip(old["values"], d)]}.items()
                              if k not in ("base", "dp")})
menu = {"schema": "ndu.r372.probability-endpoint.fixed-menu.v1", "status": "FROZEN_BEFORE_EXECUTION",
        "saved_result": expected, "expected_solver_calls": 52, "expected_endpoint_cases": 8,
        "solver_parameters": {"root_bits": 80, "sqrt_bits": 112, "maximum_iterations": 512},
        "maximum_value_width": "1/281474976710656", "original_cases": cases,
        "base_witnesses": [{"id": "interior", "threshold": "23/16", "q": ["17/40", "23/40"], "value": "11/64"},
                           {"id": "active_face", "threshold": "8/3", "q": ["0", "1"], "value": "2/9"}],
        "middle_cases": middles, "endpoint_cases": endpoints,
        "scope": "40 original inputs with a new bracket algorithm, 4 new-law solves, 8 endpoint solves; no neural parameter write or natural quality claim"}
menu_pin = write(base / "MENU.json", menu)
names = ["probability_interval_v2.py", "simplex_differential.py", "run_frozen_checks.py", "execute_once.py",
         "prepare_menu.py", "MENU.json", "ENDPOINT_LAW_UPDATE_ZH.md", "BRACKET_DELTA.patch"]
files = {}
for name in names:
    content = (base / name).read_bytes()
    if name.endswith(".py"):
        ast.parse(content, filename=name)
    files[name] = pin(content)
freeze_pin = write(base / "SOURCE_FREEZE.json", {"schema": "ndu.r372.endpoint.source-freeze.v1", "files": files})
print(json.dumps({"menu": menu_pin, "freeze": freeze_pin, "new_solver_executions": 0,
                  "cases": {"original": len(cases), "middle": len(middles), "endpoint": len(endpoints)},
                  "files": files}, sort_keys=True))
