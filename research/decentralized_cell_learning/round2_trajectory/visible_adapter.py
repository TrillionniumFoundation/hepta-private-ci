"""Project public CLI events and independently admit controlled outcomes.

Imported logs are observations, not authorization or authenticated execution.
"""
import hashlib
import json
from pathlib import Path
import shlex

from task_domain import ACTIONS, Q24, canonical, digest, reference

MAX_EVENT_BYTES = 262144


def tool_requests(command):
    if not isinstance(command, str) or len(command) > 131200:
        raise ValueError("invalid bounded command")
    tokens = shlex.split(command)
    if (len(tokens) == 3 and Path(tokens[0]).name in ("sh", "bash", "zsh")
            and tokens[1] in ("-c", "-lc")):
        tokens = shlex.split(tokens[2])
    if (len(tokens) != 3 or Path(tokens[0]).name != "python3"
            or tokens[1] != "task_tool.py"):
        raise ValueError("command is not the declared tool invocation")
    requests = json.loads(tokens[2])
    if not isinstance(requests, list) or not 1 <= len(requests) <= 128:
        raise ValueError("invalid tool request count")
    if any(not isinstance(r, dict) or set(r) != {"task_id", "action", "values"}
           for r in requests):
        raise ValueError("invalid tool request fields")
    if any(not isinstance(r["task_id"], str) or not 1 <= len(r["task_id"]) <= 96
           or r["action"] not in ACTIONS or not isinstance(r["values"], list)
           or not 1 <= len(r["values"]) <= 32
           or any(type(v) is not int or abs(v) > 1000 for v in r["values"])
           for r in requests):
        raise ValueError("invalid bounded tool values")
    if len({r["task_id"] for r in requests}) != len(requests):
        raise ValueError("duplicate tool task")
    return requests


def project(raw):
    if len(raw) > MAX_EVENT_BYTES:
        raise ValueError("event exceeds projection bound")
    event = json.loads(raw)
    kind = event.get("type")
    if kind in ("thread.started", "turn.started", "turn.completed"):
        result = {"type": kind}
        if kind == "thread.started":
            result["thread_id"] = event["thread_id"]
        if kind == "turn.completed":
            result["usage"] = {k: v for k, v in event.get("usage", {}).items()
                               if k in ("input_tokens", "cached_input_tokens", "output_tokens",
                                        "reasoning_output_tokens", "cache_write_input_tokens")
                               and type(v) is int and v >= 0}
        return result
    if kind in ("turn.failed", "error"):
        return {"type": kind, "event_sha256": hashlib.sha256(raw).hexdigest()}
    if kind != "item.completed":
        return None
    item = event.get("item", {})
    if item.get("type") == "agent_message":
        return {"type": kind, "item": {k: item[k] for k in ("id", "type", "text")}}
    if item.get("type") != "command_execution":
        return None
    try:
        tool_requests(item.get("command"))
    except (ValueError, KeyError, TypeError):
        return None
    return {"type": kind, "item": {k: item[k] for k in
            ("id", "type", "command", "aggregated_output", "exit_code", "status")}}


def admit(events, tasks, expected_tool_sha256, split):
    eligible = {t["task_id"]: t for t in tasks if t["split"] == split}
    admitted, rejected, seen = [], [], set()
    if not any(event.get("type") == "turn.completed" for event in events):
        return {"admitted": [], "rejected": [{"reason": "no_completed_turn"}],
                "missing_task_ids": sorted(eligible)}
    for event in events:
        item = event.get("item", {})
        if item.get("type") != "command_execution":
            continue
        event_id = digest(event)
        try:
            if item.get("status") != "completed" or type(item.get("exit_code")) is not int or item["exit_code"] != 0:
                raise ValueError("tool_did_not_complete_successfully")
            requests = tool_requests(item["command"])
            outputs = []
            for line in item["aggregated_output"].splitlines():
                if not line.startswith("HEPTA_TOOL_RESULT "):
                    raise ValueError("unexpected_tool_output")
                outputs.append(json.loads(line[len("HEPTA_TOOL_RESULT "):]))
            if len(outputs) != len(requests):
                raise ValueError("incomplete_tool_outputs")
            for request, output in zip(requests, outputs):
                task_id = request["task_id"]
                try:
                    if task_id in seen or task_id not in eligible:
                        raise ValueError("duplicate_or_ineligible_task")
                    seen.add(task_id)
                    task = eligible[task_id]
                    expected = {"profile": "hepta.controlled-tool.result.v1",
                                "task_id": task_id, "action": request["action"],
                                "values": request["values"],
                                "result": reference(request["action"], request["values"]),
                                "request_sha256": digest(request),
                                "tool_source_sha256": expected_tool_sha256}
                    if canonical(output) != canonical(expected):
                        raise ValueError("tool_replay_or_source_mismatch")
                    if request["values"] != task["values"]:
                        raise ValueError("task_input_mismatch")
                    if request["action"] != task["expected_action"]:
                        raise ValueError("wrong_selected_action")
                    if output["result"] != task["expected_result"]:
                        raise ValueError("outcome_mismatch")
                    admitted.append({"task_id": task_id, "cluster_id": task["cluster_id"],
                                     "source_event_sha256": event_id,
                                     "outcome_receipt_sha256": digest(output),
                                     "sample_id": digest(["visible-tool-row-v1", task_id, event_id]),
                                     "features_q24": task["features_q24"],
                                     "targets_q24": [Q24 * int(a == request["action"]) for a in ACTIONS],
                                     "observed_action": request["action"]})
                except (ValueError, KeyError, TypeError, IndexError) as error:
                    rejected.append({"source_event_sha256": event_id, "task_id": task_id,
                                     "reason": str(error)})
        except (ValueError, KeyError, TypeError) as error:
            rejected.append({"source_event_sha256": event_id, "reason": str(error)})
    return {"admitted": admitted, "rejected": rejected,
            "missing_task_ids": sorted(set(eligible) - {r["task_id"] for r in admitted})}


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("events", type=Path)
    parser.add_argument("tasks", type=Path)
    parser.add_argument("tool_source", type=Path)
    parser.add_argument("split", choices=("smoke", "teacher_train"))
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    events = [json.loads(line) for line in args.events.read_bytes().splitlines()]
    result = admit(events, json.loads(args.tasks.read_bytes()),
                   hashlib.sha256(args.tool_source.read_bytes()).hexdigest(), args.split)
    args.output.write_bytes(canonical(result) + b"\n")
    print(json.dumps({"admitted": len(result["admitted"]), "rejected": result["rejected"],
                      "missing_task_ids": result["missing_task_ids"]}))
