"""Build a future-only minimal schema patch; never modify or rerun frozen v2."""
import ast
import copy
import difflib
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ORIGINAL = HERE.parent
out = HERE / "future_schema_fix"
out.mkdir(exist_ok=True)
original_run = (ORIGINAL / "run_fair_budget.py").read_text()
original_protocol = (ORIGINAL / "PROTOCOL.json").read_text()
guard = '''def validate_protocol(cfg):
    """Reject invalid identifiers before output creation or data generation."""
    candidates = cfg.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        raise ValueError("candidates must be a nonempty list")
    if not all(isinstance(item, dict) for item in candidates):
        raise ValueError("candidate entries must be objects")
    identifiers = [item.get("name") for item in candidates]
    if not all(isinstance(name, str) and name for name in identifiers):
        raise ValueError("candidate identifiers must be nonempty strings")
    if len(identifiers) != len(set(identifiers)):
        raise ValueError("candidate identifiers must be unique")
    primary = cfg.get("primary_candidate_id")
    if not isinstance(primary, str) or primary not in identifiers:
        raise ValueError("primary_candidate_id must exactly match one candidate")
    if not isinstance(cfg.get("primary_candidate_description"), str):
        raise ValueError("primary_candidate_description must be separate text")
    allowed = set(identifiers)
    allowed.update(item["name"] + "__erase_mem" for item in candidates if item.get("memory"))
    if "pred8" in allowed and "pred8_mem2" in allowed:
        allowed.add("pred8_mem2__routed")
    contrasts = cfg.get("contrasts")
    if not isinstance(contrasts, list) or not contrasts:
        raise ValueError("contrasts must be a nonempty list")
    for pair in contrasts:
        if not isinstance(pair, list) or len(pair) != 2 or not all(isinstance(name, str) for name in pair):
            raise ValueError("each contrast must contain two model identifiers")
        if pair[0] == pair[1] or any(name not in allowed for name in pair):
            raise ValueError("contrast identifiers must be distinct declared outputs")


'''
anchor = "def main():\n"
if original_run.count(anchor) != 1:
    raise AssertionError("Unexpected frozen source shape")
future_run = original_run.replace(anchor, guard + anchor)
future_run = future_run.replace('cfg["primary_candidate"]', 'cfg["primary_candidate_id"]')
load_line = '    cfg = json.loads((HERE / "PROTOCOL.json").read_text())\n'
if future_run.count(load_line) != 1:
    raise AssertionError("Expected one protocol admission point")
future_run = future_run.replace(load_line, load_line + "    validate_protocol(cfg)\n")
old_line = '  "primary_candidate": "pred6_mem2; fixed 8 numeric slots, with reduced PRED basis and explicit metadata/costs",'
new_line = ('  "primary_candidate_id": "pred6_mem2",\n'
            '  "primary_candidate_description": "fixed 8 numeric slots, with reduced PRED basis and explicit metadata/costs",')
if old_line not in original_protocol:
    raise AssertionError("Do not patch an unexpected declaration")
future_protocol = original_protocol.replace(old_line, new_line).replace('"hepta.fair-budget-persistent-memory.protocol.v2"', '"hepta.fair-budget-persistent-memory.protocol.v3-schema-guard"')
before, after = json.loads(original_protocol), json.loads(future_protocol)
for key in before:
    if key not in ("primary_candidate", "schema"):
        if before[key] != after[key]:
            raise AssertionError("Scientific setting changed: " + key)
tree = ast.parse(future_run)
definition = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "validate_protocol")
namespace = {}
exec(compile(ast.Module(body=[definition], type_ignores=[]), "schema_guard_only", "exec"), namespace)
validate = namespace["validate_protocol"]
validate(after)
cases = []
def reject(name, modify):
    item = copy.deepcopy(after)
    modify(item)
    try:
        validate(item)
    except ValueError as error:
        cases.append({"case": name, "status": "correctly rejected", "message": str(error)})
    else:
        raise AssertionError("Invalid admission accepted: " + name)
reject("description used as identifier", lambda x: x.update(primary_candidate_id=before["primary_candidate"]))
reject("missing primary id", lambda x: x.pop("primary_candidate_id"))
reject("unknown primary id", lambda x: x.update(primary_candidate_id="absent"))
reject("empty candidates", lambda x: x.update(candidates=[]))
reject("duplicate candidate identifier", lambda x: x["candidates"].append(copy.deepcopy(x["candidates"][0])))
reject("empty contrasts", lambda x: x.update(contrasts=[]))
reject("unknown contrast model", lambda x: x["contrasts"].append(["pred8", "not_a_model"]))
reject("malformed contrast", lambda x: x["contrasts"].append(["pred8"]))
patch = "".join(difflib.unified_diff(original_protocol.splitlines(True), future_protocol.splitlines(True),
                                   fromfile="a/PROTOCOL.json", tofile="b/PROTOCOL.json"))
patch += "".join(difflib.unified_diff(original_run.splitlines(True), future_run.splitlines(True),
                                    fromfile="a/run_fair_budget.py", tofile="b/run_fair_budget.py"))
(out / "future_schema_fix.patch").write_text(patch)
(out / "validate_protocol.py").write_text(guard)
result = {"status": "PASS", "scope": "future-only admission guard, extracted by AST from proposed patched code",
          "valid_protocol_accepted": True, "invalid_cases": cases,
          "original_v2_unmodified": (ORIGINAL / "run_fair_budget.py").read_text() == original_run
                                    and (ORIGINAL / "PROTOCOL.json").read_text() == original_protocol,
          "scientific_settings_unchanged": True, "fits": 0, "random_data_generated": False,
          "native_calls": 0, "patch_sha256": hashlib.sha256(patch.encode()).hexdigest()}
(out / "SCHEMA_GUARD_RESULT.json").write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps(result))
