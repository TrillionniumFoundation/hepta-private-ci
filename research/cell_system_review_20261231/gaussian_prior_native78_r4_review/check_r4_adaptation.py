"""Static byte/AST reconciliation only. Never import a candidate or execute HIA."""
import ast
import difflib
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(sys.argv[1]).resolve()
OLD, NEW = ROOT / "before", ROOT / "capsule"
OFFICIAL = Path(sys.argv[2]).resolve()
OUT = Path(sys.argv[3])
CHECKS = []
SCALARS = ("add64", "gm_history_valid", "gm_sum_valid", "gm_term", "gp_div_normal",
           "mish_log32_shrjam_r46_v1", "mul64", "multiply_high", "pack64", "shrjam")
ELF = tuple(sorted((*SCALARS, "f0")))
BORROWED = (("f0", 21073),)
COUNTS = {"assemble_program": 1, "build_program_machine": 0, "emit_program_machine": 2,
          "compile_program_machine": 1, "verify_program": 6}

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}

def need(value, label):
    if not value:
        raise ValueError(label)
    CHECKS.append(label)

def read(root, name):
    return (root / name).read_bytes()

def parsed(raw):
    return ast.parse(raw)

def functions(raw):
    s = raw.decode()
    return {n.name: ast.get_source_segment(s, n) for n in parsed(raw).body
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}

def constants(raw):
    result = {}
    for n in parsed(raw).body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            try:
                result[n.targets[0].id] = ast.literal_eval(n.value)
            except (ValueError, TypeError):
                pass
    return result

def calls(raw, name):
    return [n for n in ast.walk(parsed(raw)) if isinstance(n, ast.Call) and
            ((isinstance(n.func, ast.Attribute) and n.func.attr == name) or
             (isinstance(n.func, ast.Name) and n.func.id == name))]

before_files = {p.relative_to(OLD).as_posix(): p.read_bytes()
                for p in OLD.rglob("*") if p.is_file()}
after_files = {p.relative_to(NEW).as_posix(): p.read_bytes()
               for p in NEW.rglob("*") if p.is_file()}
origin_rows = json.loads(read(ROOT, "ORIGINAL_PUBLISHED_CAPSULE_ROWS.private.json"))
need(len(origin_rows) == len(before_files) == 51, "all 51 original published files")
need(pin(before_files["CONTROL_MANIFEST_R1.json"])["sha256"] ==
     "d0cc3b5d476de6a682d431bb6940feb52e12339af28e9ff8975de7e285dce911",
     "fixed original R3 manifest")
for row in origin_rows:
    observed = pin(before_files[row["path"]])
    need(all(observed[k] == row[k] for k in ("bytes", "sha256")),
         "original full bytes: " + row["path"])
expected_changes = {"CONTROL_MANIFEST_R1.json", "CONTROL_PLAN_R1.json",
                    "ci/ci_common.py", "ci/prepare_actions.py",
                    "source/compile_stage.py", "source/review_saved.py"}
changed = {n for n in before_files if before_files[n] != after_files.get(n)}
need(changed == expected_changes, "exact six changed original paths")
need(set(after_files) - set(before_files) == {
    "NATIVE78_PROTOCOL_R4.json", "NATIVE78_CONTINUATION_R4_ZH.md",
    "NATIVE78_SOURCE_ORIGIN_R4.json"} and len(after_files) == 54,
    "three new metadata files and exact54 namespace")
manifest = json.loads(after_files["CONTROL_MANIFEST_R1.json"])
need(set(manifest["files"]) == set(after_files) - {"CONTROL_MANIFEST_R1.json"},
     "final manifest exact namespace")
for name, wanted in manifest["files"].items():
    actual = pin(after_files[name])
    need({k: actual[k] for k in ("bytes", "sha256")} == wanted,
         "final full bytes: " + name)
py_files = [n for n in after_files if n.endswith(".py")]
need(len(py_files) == 26, "same26 Python source count")
for name in py_files:
    tree = parsed(after_files[name])
    need(len(after_files[name].splitlines()) < 500 and not any(
        isinstance(n, ast.ImportFrom) and n.module == "__future__"
        for n in ast.walk(tree)), "AST and source convention: " + name)
for name in before_files:
    if name not in changed:
        need(before_files[name] == after_files[name], "unchanged original payload: " + name)
held = functions(after_files["ci/held_service.py"])
need(len(held) == 14, "all14 original held-service functions")
old_common = before_files["ci/ci_common.py"].decode()
new_common = after_files["ci/ci_common.py"].decode()
need(old_common.replace("native-r3.yml", "native-r4.yml")
     .replace("gaussian_prior_native78_github_r0", "gaussian_prior_native78_github_r1")
     .replace('"-r3-"', '"-r4-"') == new_common,
     "ci_common only exact three identity replacements")
old_prepare = before_files["ci/prepare_actions.py"].decode()
wanted_prepare = old_prepare.replace('"-r3-"', '"-r4-"').replace(
    '                "scope": plan["counts"], "reference_acceptance": acceptance,\n',
    '                "scope": plan["counts"], "reference_acceptance": acceptance,\n'
    '                "compile_contract": plan["compiler"]["entry_contract"],\n'
    '                "compile_call_counts": plan["compiler"]["expected_call_counts"],\n')
need(wanted_prepare == after_files["ci/prepare_actions.py"].decode(),
     "prepare only identity and frozen compiler contract projection")
compile_raw = after_files["source/compile_stage.py"]
reader_raw = after_files["source/review_saved.py"]
for raw, label in ((compile_raw, "compile"), (reader_raw, "reader")):
    const = constants(raw)
    need(const["SCALAR_EXPORTS"] == SCALARS and const["ELF_EXPORTS"] == ELF and
         const["BORROWED_EXPORTS"] == BORROWED and const["EXPECTED_CALLS"] == COUNTS,
         label + " exact10/11/borrowed/call constants")
    need(not calls(raw, "build_program_machine"), label + " no convenience-build call")
need(len(calls(compile_raw, "verify_program")) == len(calls(compile_raw, "emit_program_machine")) ==
     len(calls(compile_raw, "compile_program_machine")) == 1,
     "one explicit verify/emit/compile call")
compile_call = calls(compile_raw, "compile_program_machine")[0]
kwargs = {k.arg: k.value for k in compile_call.keywords}
need(isinstance(kwargs["parent_death_guard"], ast.Constant) and
     kwargs["parent_death_guard"].value is True and
     ast.literal_eval(kwargs["kind"]) == "shared",
     "official shared API parent_death_guard exactTrue")
need('native.build_program_machine.__code__: "build_program_machine"' in compile_raw.decode(),
     "convenience build retained in profile with zero cap")
core = after_files["prototype/gaussian_prior_migration_words_r0.hepta"].decode()
headers = re.findall(r"^fn ([A-Za-z0-9_]+)\(([^)]*)\) -> \(([^)]*)\)", core, re.M)
types = {f"{s}{n}" for s in ("i", "u") for n in (8, 16, 32, 64)} | {
    "isize", "usize", "bool", "unit"}
derived = []
for name, params, returns in headers:
    ptypes = [p.rsplit(":", 1)[1].strip() for p in params.split(",") if p.strip()]
    rtypes = [v.strip() for v in returns.split(",") if v.strip()]
    if all(t in types for t in ptypes + rtypes):
        derived.append(name)
need(len(headers) == 27 and tuple(sorted(derived)) == SCALARS and
     not re.search(r"^exports\s*\(", core, re.M), "original27 headers derive exact10 scalars")
need(headers[0] == ("f0", "entry_src:readbuf,entry_out:mutbuf,entry_work:mutbuf", "u32"),
     "original borrowed f0 exact parameter/result types")
plan_old, plan_new = (json.loads(before_files["CONTROL_PLAN_R1.json"]),
                      json.loads(after_files["CONTROL_PLAN_R1.json"]))
expected_plan = json.loads(before_files["CONTROL_PLAN_R1.json"])
expected_plan["compiler"]["expected_call_counts"] = COUNTS
contract = {"scalar_exports": list(SCALARS), "ELF_exports": list(ELF),
            "borrowed_exports": [list(p) for p in BORROWED],
            "parent_death_guard": True, "API_sequence": "verify_emit_guarded_compile"}
expected_plan["compiler"]["entry_contract"] = contract
need(expected_plan == plan_new, "whole plan only callcount and entry contract changed")
old_proto = json.loads(before_files["NATIVE78_PROTOCOL_R3.json"])
proto = json.loads(after_files["NATIVE78_PROTOCOL_R4.json"])
for key in ("resources", "extra_control_limits", "stages", "counts", "stage_order",
            "accepted_reference_archive", "accepted_reference_binding",
            "accepted_reference_result", "original_independent_saved_review",
            "original_outer_archive", "original_reference"):
    need(proto[key] == old_proto[key], "unchanged protocol scope: " + key)
need(proto["compile_expectations"]["entry_contract"] == contract and
     proto["compile_expectations"]["expected_call_counts"] == COUNTS and
     proto["ABI"]["implicit_scalar_exports"] == list(SCALARS) and
     proto["ABI"]["full_ELF_exports"] == list(ELF) and
     proto["ABI"]["sole_borrowed_export"] == "f0", "protocol exact shared compile contract")
a = before_files["source/review_saved.py"].decode()
b = reader_raw.decode()
start = "    actual_capture = "
end = "    C.need(before == C.guard_inputs"
need(a[a.index(start):a.index(end)] == b[b.index(start):b.index(end)],
     "156 intent/return and all78 backing/redzone/repeat checks byte identical")
need(functions(before_files["source/review_saved.py"])["archive"] ==
     functions(reader_raw)["archive"], "original complete ZIP reader byte identical")
for fn in ("migrate_words", "oracle_lift", "materialize_reference", "compile_program_machine",
           "run_native_batch", "_sealed_native_functions"):
    need(not calls(reader_raw, fn), "reader no candidate/reference call: " + fn)
origin = json.loads(after_files["NATIVE78_SOURCE_ORIGIN_R4.json"])
official = {}
for name, wanted in origin["fixed_official_readback_sources"].items():
    raw = read(OFFICIAL, name)
    need(pin(raw) == wanted, "official full byte/hash/Git identity: " + name)
    official[name] = raw
native_ast = parsed(official["hia_program_native.py"])
native_defs = {n.name: n for n in native_ast.body if isinstance(n, ast.FunctionDef)}
builder = native_defs["build_program_machine"]
compiler = native_defs["compile_program_machine"]
need("parent_death_guard" not in [a.arg for a in builder.args.kwonlyargs],
     "official convenience builder has no guard parameter")
guard_index = [a.arg for a in compiler.args.kwonlyargs].index("parent_death_guard")
need(ast.literal_eval(compiler.args.kw_defaults[guard_index]) is False,
     "official compile guard default is false")
need(not any(k.arg == "parent_death_guard" for n in ast.walk(builder)
             if isinstance(n, ast.Call) for k in n.keywords),
     "official builder does not forward guard")
emitter = functions(official["hia_program_native.py"])["_emit_program_machine_with_encoding"]
need("checked = verify_program(program)" in emitter and
     "checked.scalar_entrypoints" in emitter and
     "exports = tuple(sorted(emitter.exports))" in emitter,
     "official emit reverify and full sorted export generation")
compile_api = functions(official["hia_program_native.py"])["compile_program_machine"]
need("image != emit_program_machine(" in compile_api and
     "foreign_buffer_exports=image.foreign_buffer_exports" in compile_api and
     compile_api.count("parent_death_guard=parent_death_guard") == 3 and
     '"parent_death_guarded_linker": bool(parent_death_guard)' in compile_api,
     "official compile re-emits and forwards guard to all possible link commands")
need("SCALARS = frozenset(WIDTHS) | {\"bool\", \"unit\"}" in
     official["hia_opcodes.py"].decode(), "fixed scalar set equation")
workflow = read(ROOT, "WORKFLOW_R4.yml").decode()
wanted_workflow = read(ROOT, "ORIGINAL_WORKFLOW_R3.yml").decode()
wanted_workflow = wanted_workflow.replace("native-r3", "native-r4").replace("R3-ONCE", "R4-ONCE")
wanted_workflow = wanted_workflow.replace("native78 R3", "native78 R4")
wanted_workflow = wanted_workflow.replace("gaussian_prior_native78_github_r0",
                                        "gaussian_prior_native78_github_r1")
wanted_workflow = wanted_workflow.replace(
    "d0cc3b5d476de6a682d431bb6940feb52e12339af28e9ff8975de7e285dce911",
    pin(after_files["CONTROL_MANIFEST_R1.json"])["sha256"])
need(workflow == wanted_workflow, "workflow only R4 identity and actual manifest binding")
common_constants = constants(after_files["ci/ci_common.py"])
need(proto["workflow"] == common_constants["WORKFLOWS"]["native"] and
     proto["capsule"] == common_constants["CAPSULE"] and
     proto["required_commit_marker"] == "[PRIOR-NATIVE-R4-ONCE]" and
     proto["operation_key_pattern"] == "hepta-prior-native-r4-<original_run_id>-1" and
     "hepta-gaussian-prior-native-r4" in workflow, "all identity channels aligned")
diff = []
for name in sorted(set(before_files) | set(after_files)):
    x, y = before_files.get(name, b"").decode(), after_files.get(name, b"").decode()
    if x != y:
        diff.extend(difflib.unified_diff(x.splitlines(keepends=True), y.splitlines(keepends=True),
                                       fromfile="R3/" + name, tofile="R4/" + name))
need("".join(diff).encode() == read(ROOT, "R3_TO_R4_CONTROL.patch"), "full patch exact reconstruction")
report = {"schema": "hepta.prior-native78.control-static-r4", "status": "passed",
          "scope": "full byte/AST/source contract reconciliation; not compiler or numeric execution",
          "checks": CHECKS, "check_count": len(CHECKS),
          "original_files": 51, "candidate_files": 54, "unchanged_old_files": 45,
          "changed_old_files": sorted(changed), "new_metadata_files": 3,
          "python_files": 26, "original_held_functions_unchanged": 14,
          "reader_78_loop_unchanged": True, "scalar_exports": list(SCALARS),
          "ELF_exports": list(ELF), "borrowed_exports": [list(p) for p in BORROWED],
          "expected_official_counts": COUNTS,
          "manifest": pin(after_files["CONTROL_MANIFEST_R1.json"]),
          "workflow": pin(workflow.encode()), "checker_source": pin(Path(__file__).read_bytes()),
          "candidate_imports": 0, "reference_evaluations": 0, "official_calls": 0,
          "native_calls": 0, "service_dispatches": 0}
with OUT.open("x") as stream:
    json.dump(report, stream, indent=2, sort_keys=True)
    stream.write("\n")
print(json.dumps({"status": "passed", "checks": len(CHECKS),
                  "result": pin(OUT.read_bytes()), "official_calls": 0,
                  "native_calls": 0}, sort_keys=True))

