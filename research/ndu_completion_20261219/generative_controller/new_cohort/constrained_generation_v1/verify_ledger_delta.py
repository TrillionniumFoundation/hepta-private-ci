"""Execute exact actor ledger branches with fixtures, without network or model calls."""
import ast
import copy
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

SOURCE = Path(__file__).with_name("run_cloud.py")
tree = ast.parse(SOURCE.read_text())
main = next(node for node in tree.body if isinstance(node, ast.Try))
packet_loop = next(node for node in main.body if isinstance(node, ast.For)
    and any(isinstance(child, ast.For) and isinstance(child.target, ast.Tuple)
            and [name.id for name in child.target.elts] == ["action", "seed_base"] for child in node.body))
action_loop = next(node for node in packet_loop.body if isinstance(node, ast.For))


def execute(nodes, namespace):
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE), "exec"), namespace)


def base(attempt, state):
    return {"manifest": {"passed": False}, "error": OSError("injected fixture failure"),
            "bounded_failure": lambda error: {"type": type(error).__name__},
            "active_attempt": attempt, "active_prepared": SimpleNamespace(execution_state=state),
            "time": SimpleNamespace(perf_counter=lambda: 100.0), "call_started": 80.0,
            "persistence_started": None, "stage": "generate"}


state = dict(model_dispatch_started=True, model_generate_returned=False,
             synchronized_completed=False, output_validated=False)
namespace = base({"action": "initial", "output_retained": False}, state)
execute(main.handlers[0].body, namespace)
assert namespace["active_attempt"] == {"action": "initial", "output_retained": False, **state,
    "known_not_dispatched": False, "failed": True, "failure_phase": "generate",
    "elapsed_since_call_start_to_failure_seconds": 20.0}

decoded = {"output_token_count": 5, "output_token_ids": [1, 1, 2, 3, 99], "raw_text": "aa b",
           "score_reduction_wall_seconds": 0.2, "whole_output_validation_wall_seconds": 0.3}
state = dict(model_dispatch_started=True, model_generate_returned=True,
             synchronized_completed=True, output_validated=True)
namespace = base({"action": "initial", "output_retained": False, "cuda_event_span_milliseconds": 1.0}, state)
namespace.update(decoded=decoded, sha=lambda raw: hashlib.sha256(raw).hexdigest(), index=0,
    packet={"experimental_split": "fixture", "input_sha256": "b"*64}, action="initial", prompt="fixture",
    tokens={"input_ids": SimpleNamespace(shape=(1, 10))}, token_table_sha="a"*64,
    admission=SimpleNamespace(eos_ids=(99,)), termination_record=lambda *args: {"fixture": True})
namespace["active_prepared"].machine = object()
checkpoints = []
namespace["checkpoint"] = lambda phase: checkpoints.append((phase, copy.deepcopy(namespace["active_attempt"])))
decode_index = next(i for i, node in enumerate(action_loop.body) if isinstance(node, ast.Assign)
    and isinstance(node.targets[0], ast.Name) and node.targets[0].id == "decoded")
store_index = next(i for i, node in enumerate(action_loop.body) if isinstance(node, ast.Assign)
    and isinstance(node.targets[0], ast.Name) and node.targets[0].id == "record_index")
execute(action_loop.body[decode_index+1:store_index], namespace)
assert checkpoints[-1][0] == "persist_output"
assert checkpoints[-1][1]["output_retained"] is False
assert checkpoints[-1][1]["output_token_ids"] == decoded["output_token_ids"]
assert checkpoints[-1][1]["output_token_count"] == 5
assert checkpoints[-1][1]["raw_text_sha256"] == hashlib.sha256(b"aa b").hexdigest()
namespace.update(stage="persist_output", persistence_started=90.0)
execute(main.handlers[0].body, namespace)
assert namespace["active_attempt"]["output_token_count"] == 5
assert namespace["active_attempt"]["elapsed_since_call_start_to_failure_seconds"] == 20.0
assert namespace["active_attempt"]["observed_output_persistence_until_failure_seconds"] == 10.0
assert namespace["active_attempt"]["output_retained"] is False

# Execute the actual tail after the successful call's final checkpoint.
print_index = next(i for i, node in enumerate(action_loop.body) if isinstance(node, ast.Expr)
    and isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Name) and node.value.func.id == "print")
successful = {"action": "refine", "output_retained": True, "synchronized_completed": True}
namespace = base(successful, state)
namespace["checkpoint"] = lambda phase: None
execute(action_loop.body[print_index-3:print_index], namespace)
assert namespace["active_attempt"] is namespace["active_prepared"] is None
assert namespace["call_started"] is namespace["persistence_started"] is None
namespace.update(stage="finalize", error=OSError("injected final marker write failure"))
execute(main.handlers[0].body, namespace)
assert successful == {"action": "refine", "output_retained": True, "synchronized_completed": True}
assert namespace["manifest"]["passed"] is False
print(json.dumps({"schema": "hepta.ndu.constrained-actor-ledger-delta-checks.v1",
    "source_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(), "checks": 3, "passed": 3,
    "scope": ["pre-sync failure retains observed wall and unknown physical cost",
              "pre-gzip checkpoint retains known IDs/count and observation cost; persistence failure retains elapsed",
              "global finalization failure does not mark last retained call failed"],
    "model_calls": 0, "gpu_calls": 0, "remote_tasks": 0}))
