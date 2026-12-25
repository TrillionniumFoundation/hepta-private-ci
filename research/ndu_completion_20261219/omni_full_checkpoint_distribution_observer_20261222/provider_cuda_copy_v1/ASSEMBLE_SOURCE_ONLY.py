"""Create-only byte assembly and AST review; never import the candidate."""
import ast
import difflib
import hashlib
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path("/home/qian-qi/.cache/ndu-provider-cuda-byte-duplicate-source-282018167c22-v1")
START = time.monotonic()
DRAFT, OUT = ROOT / "draft_02", ROOT / "candidate_v2"


def need(ok, text):
    if not ok:
        raise ValueError(text)


def raw(path):
    need(time.monotonic() - START < 45, "metadata_deadline")
    before = path.stat()
    need(path.is_file() and not path.is_symlink() and before.st_size <= 1 << 20, "bounded_source")
    body = path.read_bytes()
    after = path.stat()
    fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
    need(tuple(getattr(before, k) for k in fields) == tuple(getattr(after, k) for k in fields),
         "source_changed_during_read")
    return body


def identity(body):
    return {"bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}


def put(path, body):
    if isinstance(body, str):
        body = body.encode()
    with path.open("xb") as f:
        f.write(body)
        f.flush()
        os.fsync(f.fileno())
    need(raw(path) == body, "create_readback")
    return {"path": path.name, **identity(body), "lines": body.count(b"\n")}


names = ("provider_cuda_copy.py", "PROTOCOL_ZH.md", "QUALIFICATION_PLAN_ZH.md",
         "SOURCE_BINDINGS.json", "REPLACEMENTS_FINAL.json")
drafts = {name: raw(DRAFT / name) for name in names}
patch_plan = json.loads(drafts["REPLACEMENTS_FINAL.json"])
parent_path = Path(patch_plan["parent_path"])
parent_raw = raw(parent_path)
need(hashlib.sha256(parent_raw).hexdigest() == patch_plan["parent_sha256"], "parent_pin")
parent = parent_raw.decode()
candidate = parent
for old, new in patch_plan["replacements"]:
    need(candidate.count(old) == 1, "unique_replacement")
    candidate = candidate.replace(old, new)
old_tree, new_tree = ast.parse(parent), ast.parse(candidate)
helper = drafts["provider_cuda_copy.py"].decode()
helper_tree = ast.parse(helper)
need(len(candidate.splitlines()) < 800 and len(helper.splitlines()) < 500, "source_line_limit")
old_class = next(n for n in old_tree.body if isinstance(n, ast.ClassDef) and n.name == "LoadedClosure")
new_class = next(n for n in new_tree.body if isinstance(n, ast.ClassDef) and n.name == "LoadedClosure")
old_methods = {n.name: ast.dump(n, include_attributes=False) for n in old_class.body if isinstance(n, ast.FunctionDef)}
new_methods = {n.name: ast.dump(n, include_attributes=False) for n in new_class.body if isinstance(n, ast.FunctionDef)}
changed = {name for name in old_methods if old_methods[name] != new_methods[name]}
need(changed == {"__init__", "_loaded", "_observe_maps", "diagnostics", "observe", "close"}, "only_declared_method_changes")
need(set(new_methods) - set(old_methods) == {"_provider_cuda_copy"}, "only_one_new_method")
imports = [n.names[0].name for n in helper_tree.body if isinstance(n, ast.Import)]
need(imports == ["hashlib", "os", "re", "stat", "struct", "time"], "stdlib_helper_imports")
need(all(not isinstance(n, ast.Call) or not isinstance(n.func, ast.Name) or
         n.func.id not in {"eval", "exec", "compile", "__import__"} for n in ast.walk(helper_tree)), "no_dynamic_execution")
bindings = json.loads(drafts["SOURCE_BINDINGS.json"])
proof_inputs = {row["path"]: raw(Path(row["path"])) for row in bindings["official_saved_inputs"]}
for row in bindings["official_saved_inputs"]:
    need(identity(proof_inputs[row["path"]]) == {k: row[k] for k in ("bytes", "sha256")}, "official_saved_pin")
diff = "".join(difflib.unified_diff(parent.splitlines(True), candidate.splitlines(True),
    fromfile="a/loaded_closure.py", tofile="b/loaded_closure.py"))
change_count = sum(line.startswith(("+", "-")) and not line.startswith(("+++", "---")) for line in diff.splitlines())
OUT.mkdir(exist_ok=False, mode=0o700)
rows = [put(OUT / "loaded_closure.py", candidate)]
for name in names:
    if name != "REPLACEMENTS_FINAL.json":
        rows.append(put(OUT / name, drafts[name]))
rows.append(put(OUT / "REVISION_01.patch", diff))
review = {"schema": "hepta.omni.cuda-copy.static-review.v1", "AST_only": True,
    "candidate_imports": 0, "qualification_runs": 0, "model_calls": 0, "cloud_actions": 0,
    "parent_identity": identity(parent_raw), "changed_existing_methods": sorted(changed),
    "unchanged_method_count": len(old_methods) - len(changed),
    "loaded_closure_changed_lines": change_count, "helper_lines": len(helper.splitlines()),
    "root_cuda_scope": "one exact complete-byte duplicate; provider bytes still unobserved",
    "original_parent_unchanged": raw(parent_path) == parent_raw,
    "drafts_unchanged": all(raw(DRAFT / name) == value for name, value in drafts.items()),
    "proof_inputs_unchanged": all(raw(Path(path)) == value for path, value in proof_inputs.items())}
need(all(review[k] for k in ("original_parent_unchanged", "drafts_unchanged", "proof_inputs_unchanged")), "inputs_unchanged")
rows.append(put(OUT / "STATIC_REVIEW.json", json.dumps(review, sort_keys=True, separators=(",", ":")) + "\n"))
manifest = {"schema": "hepta.omni.cuda-copy.source-manifest.v1", "status": "SOURCE_ONLY",
    "files": rows, "parent_scientific_original_unchanged": True,
    "git_apply_existing_file_not_full_new_copy": "loaded_closure.py",
    "production_group_changed_lines": change_count + sum(row["lines"] for row in rows if row["path"] in
        {"provider_cuda_copy.py", "PROTOCOL_ZH.md", "SOURCE_BINDINGS.json"}),
    "documentation_group_lines": sum(row["lines"] for row in rows if row["path"] in
        {"QUALIFICATION_PLAN_ZH.md", "REVISION_01.patch", "STATIC_REVIEW.json"}) + 1}
need(manifest["production_group_changed_lines"] < 500 and manifest["documentation_group_lines"] < 500, "publish_groups")
sealed = put(OUT / "SOURCE_MANIFEST.json", json.dumps(manifest, sort_keys=True, separators=(",", ":")) + "\n")
need(time.monotonic() - START < 45, "metadata_return_deadline")
print(json.dumps({"manifest": sealed, "files": len(rows), "review": review}, sort_keys=True), flush=True)
