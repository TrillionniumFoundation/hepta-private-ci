"""Check the actual provider-schema correction and exact unstarted-step loop."""

import ast
import copy
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIRECTORY = ROOT / "runtime/temporal_fitting_v2"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    old_path = DIRECTORY / "serial_driver_v1.py"
    new_path = DIRECTORY / "continue_original_pipeline_v1.py"
    reader = DIRECTORY / "recover_original_step000_v1.py"
    assert sha(old_path) == "83548cf833e47bcd45023f6769e1398994c777427ada8179d2a9853a3e35bde7"
    assert sha(new_path) == "b0ca6e349fcd6a031ad6bb94f0fe4e94b6c47b40a56066d3ca390be6ef2eeb8d"
    assert sha(reader) == "fc0f32581ab75109cc4da91f1466ee260e51bb2630a518b544344fdbc2282687"
    assert sha(DIRECTORY / "cloud_transport_v1.py") == "34db241823bad42dce08e68d33a88d61a8ed9952beeae52126771c29a8e70455"
    assert sha(DIRECTORY / "prepared_pipeline_v2/FROZEN_PIPELINE.json") == "8848c245c73360c1ad6ebe5a3389e5d137ab91dc98de5979a48f41fb7132d1aa"
    old, new = ast.parse(old_path.read_bytes()), ast.parse(new_path.read_bytes())
    oldfn = next(n for n in old.body if isinstance(n, ast.FunctionDef) and n.name == "execute_pipeline")
    newfn = next(n for n in new.body if isinstance(n, ast.FunctionDef) and n.name == "main")
    a = next(n for n in ast.walk(oldfn) if isinstance(n, ast.For) and isinstance(n.target, ast.Tuple)
             and any(isinstance(x, ast.Name) and x.id == "index" for x in n.target.elts))
    b = next(n for n in ast.walk(newfn) if isinstance(n, ast.For) and isinstance(n.target, ast.Name) and n.target.id == "index")
    assert ast.unparse(b.iter) == "range(1, 273)"

    class Normalize(ast.NodeTransformer):
        def visit_Name(self, node):
            if node.id == "args":
                node.id = "command"
            if node.id == "require":
                return ast.Attribute(value=ast.Name(id="transport", ctx=ast.Load()), attr="require", ctx=node.ctx)
            return node

        def visit_Attribute(self, node):
            node = self.generic_visit(node)
            if isinstance(node.value, ast.Name) and node.value.id in {"driver", "reader"}:
                return ast.Name(id=node.attr, ctx=node.ctx)
            return node

        def visit_Constant(self, node):
            if node.value == "Fixed logical key is not a pristine queued task":
                node.value = "New fixed logical key is not a pristine queued task"
            return node

    body = []
    for node in a.body:
        if isinstance(node, ast.If) and ast.unparse(node.test) == "index":
            body.extend(node.body)
        elif isinstance(node, ast.If) and ast.unparse(node.test) == "index == 0":
            body.extend(node.orelse)
        else:
            body.append(node)
    assert ast.unparse(b.body[0]) == "step = plan['steps'][index]"
    normalized_old = Normalize().visit(ast.Module(body=copy.deepcopy(body), type_ignores=[]))
    normalized_new = Normalize().visit(ast.Module(body=copy.deepcopy(b.body[1:]), type_ignores=[]))
    assert ast.dump(normalized_old, include_attributes=False) == ast.dump(normalized_new, include_attributes=False)
    assert not any(isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value in {"execute", "plan", "allocate"}
                   for n in ast.walk(new))
    assert not any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in {"exec", "eval", "setattr"}
                   for n in ast.walk(new))
    labels = [n.args[1].value for n in ast.walk(new) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
              and isinstance(n.func.value, ast.Name) and n.func.value.id == "driver" and n.func.attr == "call"
              and len(n.args) > 1 and isinstance(n.args[1], ast.Constant)]
    assert set(labels) == {"submit-once", "run-once", "final-normal-collect-and-release"} and len(labels) == 3
    plan = json.loads((DIRECTORY / "prepared_pipeline_v2/FROZEN_PIPELINE.json").read_bytes())
    assert len(plan["steps"]) == 273 and plan["steps"][0]["role"] == "kernel"
    assert sum(s["role"] == "train" for s in plan["steps"]) == 40
    assert sum(s["role"] == "evaluate" for s in plan["steps"]) == 224
    result = {
        "schema": "hepta.temporal-v2.executed-prefix-continuation.root-review.v1",
        "continuation_sha256": sha(new_path), "original_driver_sha256": sha(old_path), "receipt_reader_sha256": sha(reader),
        "unchanged_transport_sha256": sha(DIRECTORY / "cloud_transport_v1.py"),
        "unchanged_pipeline_sha256": sha(DIRECTORY / "prepared_pipeline_v2/FROZEN_PIPELINE.json"),
        "unstarted_step_range": [1, 273], "range_stop_exclusive": True,
        "all_unstarted_step_loop_normalized_AST_exact": True,
        "normalizations": ["explicit index-to-step assignment", "original index!=0 branch only", "driver/reader namespace qualification", "local command variable name", "one error message"],
        "inherited_actual_provider_schema_correction_review": "audit/TEMPORAL_V2_STEP000_RECOVERY_ROOT_REVIEW_V1.json",
        "same_capacity_gate_same40training_chains_same224TEST_order": True,
        "new_step_has_exactly_one_submit_and_run": True,
        "no_initial_plan_allocate_or_execute_entry": True,
        "final_collect_only_after_all273_verified": True,
        "manually_checked_admission": ["actual RECONCILED result exact SHA", "full original step000 VERIFIED/envelope/archive identities", "all step001..272 absent", "original owner PID stopped", "new durable exclusive continuation claim", "old driver and failure bytes retained"],
        "approval_is_conditional_on_actual_complete_step000_reconciliation": True,
        "actual_step000_full_archive_not_claimed_by_this_review": True,
        "root_scientific_calls": 0, "root_provider_calls": 0, "root_Torch_imports": 0,
        "reviewer_development_correction": "Initial AST normalization mutated nodes later inspected for driver.call labels; deep copies now preserve original AST. The actual frozen step-zero role label is kernel, not numeric. Candidate and frozen pipeline unchanged; initial reviewer retained separately.",
        "reviewer_sha256": sha(__file__),
    }
    output = ROOT / "audit/TEMPORAL_V2_CONTINUATION_ROOT_REVIEW_V1.json"
    with output.open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps({"path": str(output), "sha256": sha(output), "unstarted_steps": 272, "training_chunks": 40, "TEST_cohorts": 224}))


if __name__ == "__main__":
    main()
