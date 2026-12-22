#!/usr/bin/env python3
"""Only adapt five top-level path/identity constants and freeze; no science."""
from pathlib import Path
import ast
import copy
import difflib
import hashlib
import json
import shutil

ROOT = Path(__file__).resolve().parent
ORIGINAL = ROOT/"original-implementation-v1"
SOURCE = ROOT/"source"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write(path, data):
    with path.open("xb") as handle:
        handle.write(data)


def pin(path):
    data = path.read_bytes()
    return {"path": str(path), "bytes": len(data), "sha256": sha(data)}


def normalized(tree, allowed):
    tree = copy.deepcopy(tree)
    seen = set()
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and \
                isinstance(node.targets[0], ast.Name) and node.targets[0].id in allowed:
            seen.add(node.targets[0].id)
            node.value = ast.Constant(value="<permitted-path-or-experiment-identity>")
    assert seen == set(allowed)
    return ast.dump(tree, include_attributes=False)


def main():
    assert not SOURCE.exists()
    assert json.loads((ROOT/"RESTORE_ORIGINALS_RESULT.json").read_text())["all_runtime_pins_match"]
    old_freeze_bytes = (ORIGINAL/"FREEZE.json").read_bytes()
    old_freeze = json.loads(old_freeze_bytes)
    SOURCE.mkdir()
    diffs = []
    checks = []
    allowed = {
        "p15_saved_collocation_v1.py": {"EXPERIMENT_ID", "THEORY", "OUTPUT"},
        "run_once_v1.py": {"EXPERIMENT_ID", "OUTPUT"},
    }
    for e in old_freeze["files"]:
        original = (ORIGINAL/e["path"]).read_bytes()
        assert len(original) == e["bytes"] and sha(original) == e["sha256"]
        changed = original
        if e["path"] in allowed:
            before = original.decode()
            text = before
            replacements = [
                ('EXPERIMENT_ID = "hepta-p15-saved-collocation-d01ae8c518bc-v1"',
                 'EXPERIMENT_ID = "hepta-p15-saved-collocation-d01ae8c518bc-recovery-v2"'),
                ('OUTPUT = HERE / "execution-v1"', 'OUTPUT = HERE / "execution-v2"'),
            ]
            if e["path"] == "p15_saved_collocation_v1.py":
                replacements.append(
                    ('THEORY = Path("/tmp/hepta-feature-augmentation-theory-d01ae8c518bc-v1")',
                     'THEORY = Path("'+str(ROOT/"original-theory-v1")+'")'))
            for a, b in replacements:
                assert text.count(a) == 1
                text = text.replace(a, b, 1)
            old_ast = ast.parse(before)
            new_ast = ast.parse(text)
            compile(new_ast, e["path"], "exec")
            normal_old = normalized(old_ast, allowed[e["path"]])
            normal_new = normalized(new_ast, allowed[e["path"]])
            assert normal_old == normal_new
            old_bodies = [ast.dump(n, include_attributes=False) for n in ast.walk(old_ast)
                          if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
            new_bodies = [ast.dump(n, include_attributes=False) for n in ast.walk(new_ast)
                          if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
            assert old_bodies == new_bodies
            changed = text.encode()
            checks.append({
                "file": e["path"], "allowed_top_assignments": sorted(allowed[e["path"]]),
                "old_sha256": sha(original), "new_sha256": sha(changed),
                "all_function_bodies_equal": True, "function_count": len(old_bodies),
                "entire_ast_equal_except_allowed_assignments": True,
                "normalized_ast_sha256": sha(normal_old.encode()),
            })
            diffs.extend(difflib.unified_diff(before.splitlines(True), text.splitlines(True),
                                             fromfile="original-v1/"+e["path"],
                                             tofile="recovery-v2/"+e["path"]))
        write(SOURCE/e["path"], changed)
    write(SOURCE/"FREEZE_ORIGINAL_V1.json", old_freeze_bytes)
    write(SOURCE/"SOURCE_PATH_IDENTITY_DIFF.patch", "".join(diffs).encode())
    write(SOURCE/"RECOVERY_AST_EQUIVALENCE.json",
          (json.dumps({"checks": checks, "scientific_execution_started": False}, indent=2)+"\n").encode())
    external = []
    prefix = "/tmp/hepta-feature-augmentation-theory-d01ae8c518bc-v1"
    for entry in old_freeze["external_inputs"]:
        old_path = entry["path"]
        path = ROOT/"original-theory-v1"/old_path[len(prefix)+1:] \
            if old_path.startswith(prefix+"/") else Path(old_path)
        current = pin(path)
        assert current["bytes"] == entry["bytes"] and current["sha256"] == entry["sha256"]
        external.append({**current, "original_run1_path": old_path})
    for path in (
        ROOT/"RECOVERY_PROTOCOL_V2.md", ROOT/"RESTORE_ORIGINALS_RESULT.json",
        ROOT/"incident-run1"/"ORIGINAL_EXECUTION_AND_RETENTION_INCIDENT_V1.json",
        ROOT/"incident-run1"/"RUN1_CAPTURED_SUMMARY.json",
        ROOT/"prepare_recovery_source_v2.py",
    ):
        external.append(pin(path))
    files = []
    for path in sorted(SOURCE.iterdir()):
        e = pin(path); e["path"] = path.name; files.append(e)
    freeze = {
        "schema": "hepta.p15.recovery-reproduction-freeze.v2",
        "experiment_id": "hepta-p15-saved-collocation-d01ae8c518bc-recovery-v2",
        "original_freeze_sha256": sha(old_freeze_bytes),
        "scientific_execution_started": False, "automatic_retry": False,
        "scope": "Explicitly authorized recovery run2, identical science; cannot restore lost run1 bytes or count as independent data.",
        "files": files, "external_inputs": external,
        "resource_profile": old_freeze["resource_profile"],
        "output_root": str(SOURCE/"execution-v2"),
        "original_run1_evidence": str(ROOT/"incident-run1"),
    }
    data = (json.dumps(freeze, indent=2)+"\n").encode()
    write(SOURCE/"FREEZE.json", data)
    print(json.dumps({"freeze_sha256": sha(data), "freeze_bytes": len(data),
                      "source_files": len(files), "external_pins": len(external),
                      "ast_checks": checks, "scientific_runs": 0,
                      "workspace_free_bytes": shutil.disk_usage(ROOT).free}))


if __name__ == "__main__":
    main()
