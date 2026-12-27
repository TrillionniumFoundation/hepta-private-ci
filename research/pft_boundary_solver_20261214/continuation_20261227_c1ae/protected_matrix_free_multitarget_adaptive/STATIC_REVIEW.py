"""Standard-library-only source inspection; never import scientific modules."""

import ast
import difflib
import hashlib
import json
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[3]
PARENT_COMMIT = "44f8fa6e4e05bca1a347cba2a08407ddecc8b167"
PARENT_PATH = (
    "research/pft_boundary_solver_20261214/continuation_20261227_c1ae/"
    "protected_matrix_free_multitarget"
)
FILES = (
    "adapter.py", "solver.py", "audit.py", "qualify.py",
    "PROTOCOL.json", "ARTIFICIAL_INPUTS.json",
)
QUALIFY_STRING_CHANGES = {
    "hepta.pft.protected-matrix-free-multitarget-adaptive-results.v1":
        "hepta.pft.protected-matrix-free-multitarget-results.v1",
    "hepta.pft.protected-matrix-free-multitarget-adaptive-measure.v1":
        "hepta.pft.protected-matrix-free-multitarget-measure.v1",
    "Residual-scaled damping development comparison on the same already-exposed fixed artificial case; no new held-out or independent task evidence and no success is presumed.":
        "One fixed artificial representation-capacity case; no success is presumed and no natural held-out generalization is measured.",
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write_json(name, value):
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode("utf-8")
    (ROOT / name).write_bytes(raw)


def frozen_bytes(name):
    return subprocess.run(
        ["git", "show", f"{PARENT_COMMIT}:{PARENT_PATH}/{name}"],
        cwd=REPO, check=True, capture_output=True,
    ).stdout


def dump(node):
    return ast.dump(node, include_attributes=False)


def top_nodes(raw):
    tree = ast.parse(raw)
    return {
        node.name: node for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
    }


def without_named_bodies(raw, names):
    tree = ast.parse(raw)
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in names:
            node.body = [ast.Pass()]
    return dump(tree)


def numeric_fields(value, prefix=""):
    result = {}
    if isinstance(value, dict):
        for key, item in value.items():
            result.update(numeric_fields(item, prefix + "/" + str(key)))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            result.update(numeric_fields(item, prefix + "/" + str(index)))
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        result[prefix] = value
    return result


class RestoreQualificationStrings(ast.NodeTransformer):
    def visit_Constant(self, node):
        if isinstance(node.value, str) and node.value in QUALIFY_STRING_CHANGES:
            node.value = QUALIFY_STRING_CHANGES[node.value]
        return node


def main():
    old = {name: frozen_bytes(name) for name in FILES}
    current = {name: (ROOT / name).read_bytes() for name in FILES}
    parent_manifest = json.loads(frozen_bytes("DRAFT_SOURCE_HASHES.json"))
    for name, raw in old.items():
        declared = parent_manifest["files"][name]
        if len(raw) != declared["bytes"] or sha(raw) != declared["sha256"]:
            raise ValueError("parent source bytes differ from its frozen manifest: " + name)

    old_protocol = json.loads(old["PROTOCOL.json"])
    protocol = json.loads(current["PROTOCOL.json"])
    for name in FILES:
        if name.endswith(".py"):
            ast.parse(current[name], filename=name)
        else:
            json.loads(current[name])

    reused = []
    for name, exclusions in (
        ("adapter.py", set()), ("solver.py", {"solve"}),
        ("audit.py", {"audit_case"}), ("qualify.py", {"main"}),
    ):
        old_nodes = top_nodes(old[name])
        nodes = top_nodes(current[name])
        for key, old_node in old_nodes.items():
            if key not in exclusions:
                reused.append({
                    "file": name, "name": key,
                    "ast_identical": key in nodes and dump(old_node) == dump(nodes[key]),
                })

    restored_qualify = RestoreQualificationStrings().visit(ast.parse(current["qualify.py"]))
    inherited_solver = dict(old_protocol["solver"])
    current_solver = dict(protocol["solver"])
    inherited_solver.pop("method")
    current_solver.pop("method")
    old_baseline = dict(old_protocol["baseline"])
    current_baseline = dict(protocol["baseline"])
    old_baseline.pop("dual_replay_evidence")
    current_baseline.pop("dual_replay_evidence")
    old_tolerances = {
        key: value for key, value in old_protocol["independent_checks"].items()
        if isinstance(value, (int, float)) and not isinstance(value, bool)
    }
    current_tolerances = {
        key: value for key, value in protocol["independent_checks"].items()
        if isinstance(value, (int, float)) and not isinstance(value, bool)
    }
    checks = {
        "adapter_byte_identical": current["adapter.py"] == old["adapter.py"],
        "artificial_inputs_byte_identical": current["ARTIFICIAL_INPUTS.json"] == old["ARTIFICIAL_INPUTS.json"],
        "all_reused_top_level_nodes_ast_identical": all(row["ast_identical"] for row in reused),
        "solver_module_except_solve_ast_identical": (
            without_named_bodies(old["solver.py"], {"solve"})
            == without_named_bodies(current["solver.py"], {"solve"})
        ),
        "audit_module_except_audit_case_ast_identical": (
            without_named_bodies(old["audit.py"], {"audit_case"})
            == without_named_bodies(current["audit.py"], {"audit_case"})
        ),
        "qualify_ast_identical_except_three_declared_strings": dump(restored_qualify) == dump(ast.parse(old["qualify.py"])),
        "solver_settings_identical_except_method_description": inherited_solver == current_solver,
        "independent_numeric_tolerances_identical": old_tolerances == current_tolerances,
        "all_protocol_numeric_fields_identical": numeric_fields(old_protocol) == numeric_fields(protocol),
        "cases_identical": old_protocol["cases"] == protocol["cases"],
        "model_identical": old_protocol["model"] == protocol["model"],
        "witness_rule_identical": old_protocol["witness_rule"] == protocol["witness_rule"],
        "baseline_identical_except_exposure_description": old_baseline == current_baseline,
        "runtime_profile_identical": old_protocol["runtime_profile"] == protocol["runtime_profile"],
        "no_future_imports": not any(
            isinstance(node, ast.ImportFrom) and node.module == "__future__"
            for name, raw in current.items() if name.endswith(".py")
            for node in ast.walk(ast.parse(raw))
        ),
    }
    if not all(checks.values()):
        raise ValueError("static source inspection failed: " + repr(checks))

    diff = "".join(
        "".join(difflib.unified_diff(
            old[name].decode("utf-8").splitlines(keepends=True),
            current[name].decode("utf-8").splitlines(keepends=True),
            fromfile=f"{PARENT_COMMIT}/{name}", tofile=f"adaptive/{name}",
        ))
        for name in FILES
    )
    (ROOT / "SOURCE_REUSE.diff").write_text(diff, encoding="utf-8")
    identities = {
        name: {"bytes": len(raw), "sha256": sha(raw)}
        for name, raw in current.items()
    }
    write_json("DRAFT_SOURCE_HASHES.json", {
        "schema": "hepta.pft.multitarget-adaptive-draft-source-hashes.v1",
        "stage": "STATIC_ONLY_PENDING_ROOT_REVIEW_FREEZE_AND_EXPLICIT_GO",
        "development_parent_source_commit": PARENT_COMMIT,
        "files": identities,
        "protocol_sha256": identities["PROTOCOL.json"]["sha256"],
        "inherited_fixture_sha256": protocol["source_binding"]["fixture_sha256"],
        "comparison_constructed_fixture_sha256": protocol["source_binding"]["comparison_constructed_fixture_sha256"],
        "new_profile_numeric_target_construction_count": 0,
        "new_profile_scientific_execution_count": 0,
        "count_scope": "This static-only adaptive draft. The parent fixed-damping attempt already ran and is retained as a separate failed qualification on the same task.",
    })
    write_json("STATIC_REVIEW.json", {
        "schema": "hepta.pft.multitarget-adaptive-static-review.v1",
        "development_parent_source_commit": PARENT_COMMIT,
        "method": "Standard-library byte hashing, JSON parsing, AST comparison and textual diff only. No imports of model/solver/audit/NumPy, no target construction, rank evaluation or scientific solve.",
        "checks": checks,
        "all_static_checks_passed": all(checks.values()),
        "reused_ast_nodes": reused,
        "reused_ast_node_count": len(reused),
        "unchanged_protocol_numeric_fields": numeric_fields(protocol),
        "qualify_declared_string_changes": QUALIFY_STRING_CHANGES,
        "source_hashes": identities,
        "source_diff_sha256": sha(diff.encode("utf-8")),
        "limitations": "AST reuse checks do not prove new solve/audit_case logic correct. Full textual review and explicit frozen GO are required before the single scientific attempt.",
    })
    print(json.dumps({
        "stage": "static-only", "static_checks": len(checks),
        "all_static_checks_passed": all(checks.values()),
        "reused_ast_nodes": len(reused), "files": identities,
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
