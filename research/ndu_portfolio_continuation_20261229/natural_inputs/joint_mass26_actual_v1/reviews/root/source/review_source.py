"""Metadata and AST only: no imports of qualification, candidate, fixture or oracle."""
import ast
import hashlib
import json
import os
from pathlib import Path

ROOT = Path("/workspace/scratch/ca8ebade3ce1/general_persistent/joint_mass_sensitivity_qualification_source_v1")
OUT = Path("/workspace/scratch/ca8ebade3ce1/root_reviews/joint26_source_v1")
FREEZE_SHA = "376d4c9f337ced6e75d0b82d4acb05a67dec6e462f6c2e0c63669f6ae29160cc"
CANDIDATE_SHA = "84c7ca2ec379c480a3a51ab72a913a19decc1c9a07b33352df512006ba725e6c"
OLD_FREEZE_SHA = "20c5f549e5c37a47eb6ce416d0be246681c626b6460d928312dab06509c08018"
checks = []
originals = {}
def check(name, condition, detail=None):
    checks.append({"name":name, "pass":bool(condition), "detail":detail})
    if not condition:
        raise AssertionError(name)
def identity(raw):
    text = raw.decode("utf-8", errors="strict")
    return {"bytes":len(raw), "lines":len(text.splitlines()), "sha256":hashlib.sha256(raw).hexdigest(),
            "git_blob_sha1":hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}
def read(rel):
    path = ROOT / rel
    check("literal_path:"+rel, path.is_file() and not path.is_symlink() and path.resolve()==path)
    raw = path.read_bytes()
    originals[rel] = raw
    return raw
def matches(actual, expected):
    return all(actual[k] == expected[k] for k in ("bytes","lines","sha256","git_blob_sha1"))
freeze_raw = read("SOURCE_FREEZE_V1.json")
candidate_raw = read("SOURCE_CANDIDATE_V1.json")
old_raw = read("source_history/core_v2_metadata/SOURCE_FREEZE_V2.json")
check("freeze_pin", identity(freeze_raw)["sha256"]==FREEZE_SHA)
check("candidate_pin", identity(candidate_raw)["sha256"]==CANDIDATE_SHA)
check("old_freeze_pin", identity(old_raw)["sha256"]==OLD_FREEZE_SHA)
freeze = json.loads(freeze_raw)
candidate = json.loads(candidate_raw)
old = json.loads(old_raw)
oldmap = {r["path"]:r for r in old["files"]}
cache = json.loads((OUT/"PRIOR_VERIFIED_IDENTITIES_V1.json").read_bytes())
cachemap = {r["path"]:r["expected"] for r in cache}
rows = freeze["files"]
check("unique_26", len(rows)==26 and len({r["path"] for r in rows})==26)
check("inherited_12", len(oldmap)==12 and len(cachemap)==12 and sum(r["inherited"] for r in rows)==12)
actual_rows = []
asts = []
imports = []
for row in rows:
    raw = read(row["path"])
    actual = identity(raw)
    check("payload_identity:"+row["path"], matches(actual,row))
    actual_rows.append({"path":row["path"], **actual, "inherited":row["inherited"]})
    if row["inherited"]:
        check("inherited_freeze:"+row["path"], matches(actual,oldmap[row["path"]]))
        check("previous_full_review_cache:"+row["path"], matches(actual,cachemap[row["path"]]))
    if row["path"].endswith(".py"):
        tree = ast.parse(raw.decode("utf-8"), filename=str(ROOT/row["path"]), mode="exec")
        asts.append(row["path"])
        for node in ast.walk(tree):
            if isinstance(node,ast.Import):
                imports.extend({"file":row["path"],"module":a.name,"level":0} for a in node.names)
            elif isinstance(node,ast.ImportFrom):
                imports.append({"file":row["path"],"module":node.module,"level":node.level})
check("18_ast", len(asts)==18)
check("12_new_python", sum(r["path"].endswith(".py") and not r["inherited"] for r in rows)==12)
for row in candidate["metadata"] + candidate["historical_metadata"]:
    raw = read(row["path"])
    check("metadata_identity:"+row["path"], matches(identity(raw),row))
for rel in ("AUTHOR_LOCAL_READBACK_V1.json",):
    read(rel)
groups = {}
for row in rows:
    groups[row["group"]] = groups.get(row["group"],0)+row["lines"]
check("group_rows", sorted(groups.items())==sorted((r["group"],r["lines"]) for r in freeze["logical_groups"]))
check("max_group_377", max(groups.values())==377)
budget = json.loads(originals["CALL_AND_ARTIFACT_BUDGET_V1.json"])
paths = budget["science_output"]["expected_normal_paths"]
check("normal110_unique", len(paths)==110 and len(set(paths))==110)
check("failure_one", budget["science_output"]["failure_only_paths"]==["FAILURE.json"] and "FAILURE.json" not in paths)
check("candidate26", budget["candidate"]["calls"]==26 and budget["candidate"]["positive"]==8 and budget["candidate"]["expected_rejections"]==18)
check("reference8", budget["reference"]["calls"]==8)
check("capacity", budget["science_output"]["per_file_bytes_cap"]==2097152 and budget["science_output"]["inclusive_bytes_cap"]==25165824)
check("no_pyc", not list(ROOT.rglob("*.pyc")) and not list(ROOT.rglob("__pycache__")))
for rel, raw in originals.items():
    check("source_after:"+rel, (ROOT/rel).read_bytes()==raw)
manual = json.loads((OUT/"MANUAL_FINDINGS_V1.json").read_bytes())
report = {
    "schema":"hepta.joint-mass26.root-independent-source-review.v1",
    "status":"PASS_SOURCE_READY_FOR_CONCRETE_RUNTIME",
    "reviewer":"root",
    "source_root":str(ROOT),
    "freeze":identity(freeze_raw),
    "candidate":identity(candidate_raw),
    "source_payloads":actual_rows,
    "new_python_full_read":12,
    "inherited_previous_full_read":12,
    "manual_checks":manual["checks"],
    "manual_check_count":len(manual["checks"]),
    "metadata_checks":checks,
    "metadata_check_count":len(checks),
    "all_metadata_checks_pass":all(r["pass"] for r in checks),
    "ast_files":asts,
    "import_inventory":imports,
    "source_originals_before_after":[{"path":rel,**identity(raw)} for rel,raw in sorted(originals.items())],
    "source_originals_unchanged":True,
    "mandatory_source_revisions":[],
    "required_transport":manual["required_transport"],
    "prior_core_review":manual["prior_core_review"],
    "actual_scope":{"ast_calls":18,"candidate_imports":0,"candidate_calls":0,"reference_imports":0,"reference_calls":0,"model":0,"media":0,"network":0,"Git":0},
    "remaining_gates":["Exact final local wrapper and interpreter pin", "Single bounded actual26+8 execution", "Authoritative exit, complete originals and independent readback"],
    "scope_limits":["Fixed rational finite-law sensitivity only", "No natural/HCSN/critic calibration or native equivalence", "No full-cost or optimizer/global-parameter result", "Failure evidence is best effort if the operating system or allocation fails"]
}
out = OUT/"ROOT_INDEPENDENT_QUALIFICATION_REVIEW_V1.json"
raw = (json.dumps(report,ensure_ascii=False,indent=2)+"\n").encode()
fd = os.open(out,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
with os.fdopen(fd,"wb") as f:
    f.write(raw)
    f.flush()
    os.fsync(f.fileno())
assert out.read_bytes()==raw
print(json.dumps({"path":str(out),**identity(raw),"status":report["status"],"metadata_checks":len(checks),"manual_checks":len(manual["checks"]),"AST":len(asts),"candidate":0,"reference":0}))
