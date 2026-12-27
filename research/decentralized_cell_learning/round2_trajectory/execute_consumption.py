"""Execute the selected native head's actual next-use tool actions."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

from task_domain import canonical, digest, reference
from prepare_native import measured, write

HERE = Path(__file__).resolve().parent


def execute(args):
    sys.path.insert(0, str(args.chain_repo / "scripts"))
    import dev_native_head_evaluation as reader
    reviewed = reader.review(args.archive, args.admission_sha256)
    args.output.mkdir(parents=True, exist_ok=False)
    tasks = {t["task_id"]: t for t in json.loads(args.tasks.read_bytes())}
    scores = reviewed["next_use"]["scores"]
    requests = []
    for row in scores:
        task = tasks[row["task_id"]]
        if task["split"] != "next_use" or row["expected_action_id"] != task["expected_action"]:
            raise ValueError("next-use task/outcome binding differs")
        if row["predicted_action_id"] is not None:
            requests.append({"task_id": task["task_id"], "action": row["predicted_action_id"],
                             "values": task["values"]})
    output, observation = measured([sys.executable, HERE / "task_tool.py", canonical(requests).decode()])
    results = [json.loads(line.removeprefix("HEPTA_TOOL_RESULT "))
               for line in output.decode().splitlines()]
    if len(results) != len(requests):
        raise ValueError("executed action count differs")
    rows = []
    for request, result in zip(requests, results):
        task = tasks[request["task_id"]]
        if (result["task_id"] != task["task_id"] or result["request_sha256"] != digest(request)
                or canonical(result["result"]) != canonical(reference(request["action"], request["values"]))):
            raise ValueError("actual tool execution replay differs")
        rows.append({"task_id": task["task_id"], "expected_action": task["expected_action"],
                     "selected_action": request["action"],
                     "action_correct": request["action"] == task["expected_action"],
                     "outcome_correct": canonical(result["result"]) == canonical(task["expected_result"]),
                     "result": result["result"], "expected_result": task["expected_result"],
                     "outcome_receipt_sha256": digest(result)})
    write(args.output / "SELECTED_ACTIONS.json", requests)
    write(args.output / "ACTUAL_TOOL_RESULTS.json", results)
    write(args.output / "ACTUAL_EXECUTION.json", observation)
    summary = {"profile": "hepta.selected-head.actual-tool-consumption.v1",
               "admission_sha256": args.admission_sha256,
               "reviewed_completion_sha256": digest(reviewed),
               "selected_head_digest": reviewed["next_use"]["head_digest"],
               "decision": reviewed["selection"]["decision"], "total": len(scores),
               "actual_tool_calls": len(requests), "abstentions": len(scores) - len(requests),
               "correct_actions": sum(r["action_correct"] for r in rows),
               "correct_outcomes": sum(r["outcome_correct"] for r in rows),
               "rows": rows, "tool_execution_wall_nanos": observation["wall_nanos"],
               "independent_user_evidence": False, "production_adoption": False}
    write(args.output / "CONSUMPTION.json", summary)
    print(json.dumps({k: v for k, v in summary.items() if k != "rows"}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("chain-repo", "archive", "tasks", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--admission-sha256", required=True)
    execute(parser.parse_args())
