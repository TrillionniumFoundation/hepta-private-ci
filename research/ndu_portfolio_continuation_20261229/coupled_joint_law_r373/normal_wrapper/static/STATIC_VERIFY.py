"""Identity and AST only: never import or execute wrapper or science."""
import ast
import hashlib
import json
from pathlib import Path
import sys

root = Path(sys.argv[1])
expected = json.loads((root / "STATIC_EXPECTED.json").read_bytes())
rows = []
errors = []


def check(name, condition):
    rows.append({"name": name, "ok": bool(condition)})
    if not condition:
        errors.append(name)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


contents = {}
for item in expected["files"]:
    raw = (root / item["name"]).read_bytes()
    contents[item["name"]] = raw
    check(item["name"] + ".exact", pin(raw) == {key: item[key] for key in pin(raw)})
trees = {}
for name, raw in contents.items():
    if name.endswith(".py"):
        trees[name] = ast.parse(raw, filename=name)
        check(name + ".ast", True)
for name in ("source/COUPLING_CPU60_WRAPPER.py", "source/COUPLING_CHILD_CONTROL.py"):
    check(name + ".below_500_lines", len(contents[name].splitlines()) < 500)
wname = "source/COUPLING_CPU60_WRAPPER.py"
check("wrapper.source_cap", len(contents[wname]) <= 262144)
assigns = {node.targets[0].id: node.value for node in trees[wname].body
           if isinstance(node, ast.Assign) and len(node.targets) == 1
           and isinstance(node.targets[0], ast.Name)}
packet_raw = ast.literal_eval(assigns["PACKET_TEXT"]).encode()
child_raw = ast.literal_eval(assigns["CHILD_TEXT"]).encode()
check("embedded.parent_exact", packet_raw == contents["parent/PARENT_BUNDLE.original.json"])
check("embedded.child_exact", child_raw == contents["source/COUPLING_CHILD_CONTROL.py"])
check("embedded.parent_pin", ast.literal_eval(assigns["PACKET_PIN"]) ==
      {key: pin(packet_raw)[key] for key in ("bytes", "sha256")})
check("embedded.child_pin", ast.literal_eval(assigns["CHILD_PIN"]) ==
      {key: pin(child_raw)[key] for key in ("bytes", "sha256")})
packet = json.loads(packet_raw)
check("parent.eleven", len(packet["files"]) == 11)
for item in packet["files"]:
    check("embedded." + item["name"], item["content"].encode() == contents["parent/source/" + item["name"]])
freeze = json.loads(contents["parent/source/SOURCE_FREEZE.json"])
check("freeze.ten_without_self", len(freeze["files"]) == 10)
for item in freeze["files"]:
    actual = pin(contents["parent/source/" + item["name"]])
    check("freeze." + item["name"], all(actual[key] == item[key] for key in ("bytes", "sha256")))
check("four_artifact_names", ast.literal_eval(assigns["ARTIFACTS"]) ==
      ("COUPLING_PUBLIC.zip", "COUPLING_OWNER.json", "COUPLING_CHILD.stdout", "COUPLING_CHILD.stderr"))
calls = [node for node in ast.walk(trees[wname]) if isinstance(node, ast.Call)
         and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name)
         and node.func.value.id == "subprocess" and node.func.attr == "Popen"]
check("one_spawn_site", len(calls) == 1)
result = {"schema": "ndu-coupling-wrapper-static-result-v1", "checks": rows,
          "failures": errors, "check_count": len(rows), "complete": not errors,
          "candidate_imports": 0, "science_executions": 0, "provider_calls": 0}
data = (json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
with (root / "STATIC_RESULT.json").open("xb") as stream:
    stream.write(data)
print(json.dumps({"complete": not errors, "checks": len(rows), "failures": errors}))
raise SystemExit(0 if not errors else 1)
