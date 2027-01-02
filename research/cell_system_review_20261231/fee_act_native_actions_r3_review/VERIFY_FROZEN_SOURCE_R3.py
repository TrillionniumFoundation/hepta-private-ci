"""Static R3 packet verification; no candidate imports or numerical execution."""
import ast
import base64
import difflib
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import time

START = time.monotonic()
resource.setrlimit(resource.RLIMIT_CPU, (10, 15))
resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
resource.setrlimit(resource.RLIMIT_FSIZE, (8 << 20, 8 << 20))
signal.signal(signal.SIGALRM, signal.SIG_DFL)
signal.alarm(30)
ROOT = Path(__file__).resolve().parent
CHECKS = 0

def need(ok, label):
    global CHECKS
    CHECKS += 1
    if not ok:
        raise ValueError(label)

def strict(raw):
    def pairs(items):
        out = {}
        for k, v in items:
            need(k not in out, "unique JSON key")
            out[k] = v
        return out
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda s: (_ for _ in ()).throw(ValueError(s)))

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()

def write(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    need(path.read_bytes() == raw, "complete materialized readback")

def table(rows):
    result = {}
    for row in rows:
        need(row["path"] not in result, "unique payload")
        p = Path(row["path"])
        need(not p.is_absolute() and ".." not in p.parts, "relative payload")
        raw = base64.b64decode(row["content"], validate=True) if row["encoding"] == "base64" else row["content"].encode("utf-8")
        result[row["path"]] = raw
    return result

def reverse_ci(s):
    for a, b in (("_R3", "_R2"), ("-r3", "-r2"), ("_r3", "_r2"), (".r3", ".r2"), ("R3 ", "R2 ")):
        s = s.replace(a, b)
    return s

newraw = (ROOT / "MATERIALIZATION_PACKET_R3.private.json").read_bytes()
oldraw = (ROOT / "PARENT_CAPSULE_R2.original.json").read_bytes()
new = strict(newraw); old = strict(oldraw)
rows = table(new["rows"]); previous = table(old["rows"])
manifest = strict(rows["CAPSULE_MANIFEST_R3.json"])
oldmanifest = strict(previous["CAPSULE_MANIFEST_R2.json"])
need(manifest["schema"] == "fee-act.actions-source-capsule.r3", "R3 manifest schema")
need(len(rows) == 40 and len(manifest["files"]) == 39, "unchanged capsule <=40 bound")
need(set(rows) == set(manifest["files"]) | {"CAPSULE_MANIFEST_R3.json"}, "complete manifest namespace")
for name, expected in manifest["files"].items():
    need(pin(rows[name]) == expected, "manifest bytes SHA: " + name)
for name, expected in oldmanifest["files"].items():
    need(pin(previous[name]) == expected, "original R2 bytes SHA: " + name)
python_names = [n for n in rows if n.endswith(".py")]
need(len(python_names) == 9, "workflow exact nine Python files")
collector_tree = ast.parse(rows["ci/collect_artifact.py"])
error_exprs = [n.value for n in ast.walk(collector_tree) if isinstance(n, ast.Assign)
               and any(isinstance(t, ast.Name) and t.id == "errors" for t in n.targets)]
need(len(error_exprs) == 1 and ast.dump(error_exprs[0], include_attributes=False) ==
     ast.dump(ast.parse('[name for name in FILES if "FAILURE" in name]', mode="eval").body,
              include_attributes=False), "actual collector failure predicate unchanged")
projected_source_names = [prefix + name for prefix in ("published_capsule/", "frozen/",
                         "native/partial_raw/original_inputs/") for name in rows]
need([name for name in projected_source_names if "FAILURE" in name] == [],
     "all source paths remain distinct from actual runtime failure markers")

for name in python_names:
    ast.parse(rows[name], filename=name)
for name in ("native_child.py", "run_native_once.py", "probe_environment.py", "native_common.py"):
    need(rows["source/" + name] == previous["source/" + name], "four unchanged native sources")
inputs = sorted(n for n in rows if n.startswith("inputs/"))
need(len(inputs) == 10, "ten unchanged original inputs")
for n in inputs:
    need(rows[n] == previous[n], "complete mathematical input bytes")
for name in ("ci/ci_common.py", "ci/prepare_actions.py", "ci/collect_artifact.py"):
    need(reverse_ci(rows[name].decode()) == previous[name].decode(), "pure operational CI revision")
need(reverse_ci(rows["ci/launch_actions.py"].decode()) == new["launch_repair_preversion"],
     "launch same as mechanically tested repair")
reader = rows["source/review_saved.py"].decode()
for a, b in new["reader_operational_replacements"]:
    need(reader.count(b) == 1, "exact one operational reader literal")
    reader = reader.replace(b, a)
need(reader == new["reader_repair_preversion"], "reader same as tested repair")
marker = "    final_raw = bounded("
need(reader.count(marker) == previous["source/review_saved.py"].decode().count(marker) == 1,
     "unique original numerical suffix")
old_reader_text = previous["source/review_saved.py"].decode()
need(reader[reader.index(marker):] == old_reader_text[old_reader_text.index(marker):],
     "original mathematical suffix byte identical")
p = strict(rows["PROTOCOL_TEMPLATE_R3.json"]); op = strict(previous["PROTOCOL_TEMPLATE_R2.json"])
for key in ("scope", "official_pipeline", "ABI", "action_encoding", "budgets", "static_source_CFG_bounds",
            "environment_inventory_revision", "acceptance", "failure_custody"):
    need(p[key] == op[key], "unchanged native contract: " + key)
need(p["historical_scope"]["native_calls_before_this_attempt"] == 17266, "retained previous actual native cost")
need(p["historical_scope"]["previous_actions_R2"]["qualification_accepted"] is False, "R2 failure retained")
plan = strict(rows["ACTIONS_PLAN_R3.json"]); oldplan = strict(previous["ACTIONS_PLAN_R2.json"])
need(plan["planned_calls"] == oldplan["planned_calls"], "calls unchanged")
pb = json.loads(json.dumps(plan["budgets"]))
pb["service"]["unit"] = oldplan["budgets"]["service"]["unit"]
need(pb == oldplan["budgets"], "all budgets unchanged except unit identity")
need(plan["current_state"] == oldplan["current_state"], "R3 unexecuted state")
w = new["workflow"]["content"]
need(pin(rows["CAPSULE_MANIFEST_R3.json"])["sha256"] in w, "workflow manifest digest")
expected_w = old["workflow"]
for a, b in (("_R2", "_R3"), ("-r2", "-r3"), ("_r2", "_r3"), (".r2", ".r3"), ("R2", "R3")):
    expected_w = expected_w.replace(a, b)
expected_w = expected_w.replace(pin(previous["CAPSULE_MANIFEST_R2.json"])["sha256"],
                                pin(rows["CAPSULE_MANIFEST_R3.json"])["sha256"])
need(w == expected_w, "exact workflow operational and digest delta")
need("len(names)==9" in w and "[ACT-NATIVE-R3-ONCE]" in w and "github.run_attempt == 1" in w,
     "exact single push workflow")
public_rows = dict(rows)
public_rows[".github/workflows/hepta-fee-act-native-actions-r3.yml"] = w.encode()
for name, raw in public_rows.items():
    if name.endswith(".zip"): continue
    for token in (b"53267954381", b"164961666262", b"1cd5283b9d6846d48e2f44bc1c1adbfc",
                  b"/home/qian-qi", b"/workspace/scratch/", b"libfile_", b"file_000000"):
        need(token not in raw, "no private actual identifier in public payload")
reg = strict(rows["TERMINAL_REGRESSION_RESULT_R0.json"])
need(reg["cases"] == reg["passed_cases"] == 49 and reg["checks"] == 1015, "49 actual cases")
need(reg["actual_systemd_commands"] == reg["actual_cgroup_kernel_lifecycle_tests"] ==
     reg["official_imports"] == reg["official_function_calls"] == reg["native_calls"] == 0,
     "regression explicit limited scope")
need(reg["case_records"] == pin(rows["TERMINAL_REGRESSION_CASES_R0.jsonl"]), "all original cases bound")
for k, n in (("launch_repaired.py", "launch_repair_preversion"), ("reader_repaired.py", "reader_repair_preversion"),
             ("regress_terminal_identity.py", "regression_source")):
    need(reg["input_pins"][k] == pin(new[n].encode()), "actual regression source exact")
case_rows = [strict(line) for line in rows["TERMINAL_REGRESSION_CASES_R0.jsonl"].splitlines()]
need(len(case_rows) == 49, "all original case records")
capsule = ROOT / "capsule_r3"
for name, raw in rows.items():
    write(capsule / name, raw)
write(ROOT / "hepta-fee-act-native-actions-r3.yml", w.encode())
review = ROOT / "review_r3"
write(review / "RUN_TERMINAL_REGRESSION_R0.py", new["regression_source"].encode())
write(review / "TESTED_LAUNCH_REPAIR_PREVERSION.py", new["launch_repair_preversion"].encode())
write(review / "TESTED_READER_REPAIR_PREVERSION.py", new["reader_repair_preversion"].encode())
renames = {"PROTOCOL_TEMPLATE_R2.json":"PROTOCOL_TEMPLATE_R3.json",
           "ACTIONS_PLAN_R2.json":"ACTIONS_PLAN_R3.json",
           "README_REVIEW_R2_ZH.md":"README_REVIEW_R3_ZH.md",
           "CAPSULE_MANIFEST_R2.json":"CAPSULE_MANIFEST_R3.json"}
diff = []
paired = set()
for oldname in sorted(previous):
    newname = renames.get(oldname, oldname)
    paired.add(newname)
    if previous[oldname] == rows[newname]: continue
    need(not oldname.endswith(".zip"), "binary input not changed")
    diff += list(difflib.unified_diff(previous[oldname].decode().splitlines(keepends=True),
                 rows[newname].decode().splitlines(keepends=True),
                 "R2/" + oldname, "R3/" + newname))
for n in sorted(set(rows)-paired):
    diff += list(difflib.unified_diff([], rows[n].decode().splitlines(keepends=True), "/dev/null", "R3/"+n))
diff += list(difflib.unified_diff(old["workflow"].splitlines(keepends=True), w.splitlines(keepends=True),
                               "R2/workflow.yml", "R3/workflow.yml"))
write(review / "SOURCE_DIFF_R2_TO_R3.patch", "".join(diff).encode())
newfunctions = {n.name: ast.dump(n, include_attributes=False) for n in ast.parse(reader).body if isinstance(n, ast.FunctionDef)}
oldfunctions = {n.name: ast.dump(n, include_attributes=False) for n in ast.parse(previous["source/review_saved.py"]).body if isinstance(n, ast.FunctionDef)}
same = sorted(n for n in oldfunctions if oldfunctions[n] == newfunctions.get(n))
need(set(oldfunctions)-set(same) == {"main"}, "all existing reader helper ASTs unchanged")
result = {"schema":"fee-act.actions-R3-static-identity-review.r1","status":"passed",
          "checks":CHECKS,"capsule_payload_files":39,"capsule_files":40,"Python_AST_only":9,
          "four_native_sources_byte_identical":True,"ten_original_inputs_byte_identical":True,
          "three_CI_sources_pure_operational_replacement":True,
          "launch_and_reader_equal_actual_regression_sources_after_operational_inversion":True,
          "reader_operational_literals":8,"reader_original_math_suffix_byte_identical":True,
          "unchanged_reader_helper_functions":same,"all_numerical_budgets_and_calls_unchanged":True,
          "workflow_only_operational_and_manifest_digest_changed":True,
          "actual_R2_failure_retained":True,"all_source_names_clear_actual_collector_failure_predicate":True,
          "projected_source_paths_checked":len(projected_source_names),"preexecution_name_revision_only":True,"actual_49_case_regression_retained":True,
          "candidate_imports":0,"official_function_calls":0,"native_calls":0,"R3_workflow_dispatches":0,
          "manifest":pin(rows["CAPSULE_MANIFEST_R3.json"]),"workflow":pin(w.encode()),
          "full_diff":pin("".join(diff).encode()),
          "CPU_seconds":time.process_time(),"wall_seconds":time.monotonic()-START}
write(review / "STATIC_IDENTITY_REVIEW_R3.json", (json.dumps(result,sort_keys=True,separators=(",",":"))+"\n").encode())
identities = []
for name, raw in rows.items():
    identities.append({"path":name,**pin(raw),"git_blob":blob(raw)})
write(review / "CAPSULE_FULL_BYTE_IDENTITIES_R3.json", (json.dumps(identities,sort_keys=True,indent=2)+"\n").encode())
need(time.monotonic()-START < 30, "final source check wall")
print(json.dumps(result,sort_keys=True,separators=(",",":")))
