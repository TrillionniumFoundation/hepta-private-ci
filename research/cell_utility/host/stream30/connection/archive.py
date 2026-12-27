"""Task-disjoint inventory. Never expose the next historical action to a decision."""
from collections import Counter
from datetime import date
from pathlib import Path
import re

from prefix import read, split, task_root
from stream_owner import require
from .public import DIRECT, CONNECTION

TEACHERS = ("gpt", "claude", "o4")
INSPECT = {CONNECTION, "get_flight_status", "list_all_airports",
           "get_user_details", "get_reservation_details", "calculate"}


def key_of(call):
    args = call.get("arguments")
    if not isinstance(args, dict) or set(args) != {"origin", "destination", "date"}:
        return None
    a, b, day = [args[k] for k in ("origin", "destination", "date")]
    if a == b or not all(isinstance(v, str) and re.fullmatch("[A-Z]{3}", v) for v in (a, b)):
        return None
    try:
        if date.fromisoformat(day).isoformat() == day:
            return a, b, day
    except (ValueError, TypeError):
        pass
    return None


def project(messages):
    previous = False
    turns = 0
    for i, record in enumerate(messages):
        if record["role"] != "assistant":
            continue
        calls = record.get("tool_calls") or []
        methods = {call["name"] for call in calls}
        if DIRECT in methods:
            if len(calls) != 1:
                return "parallel", None
            key = key_of(calls[0])
            if not key:
                return "malformed", None
            out = messages[i+1] if i+1 < len(messages) else {}
            if (out.get("role") != "tool" or out.get("error") is not False or
                    not out.get("id") or out["id"] != calls[0].get("id")):
                return "unconfirmed", None
            nxt = messages[i+2] if i+2 < len(messages) else {}
            group = (nxt.get("tool_calls") or []) if nxt.get("role") == "assistant" else []
            if len(group) != 1 or group[0]["name"] != CONNECTION:
                status = "other"
            elif key_of(group[0]) != key:
                status = "different"
            else:
                status = "demand"
            return status, (key, (int(previous), min(turns//3, 2)), status == "demand")
        if methods - INSPECT:
            return "boundary", None
        previous |= bool(methods & (INSPECT - {"calculate"}))
        turns += 1
    return "absent", None


def independently(messages, query):
    calls = [(i, m.get("tool_calls") or []) for i, m in enumerate(messages)
             if m["role"] == "assistant"]
    j, first = next((i, batch) for i, batch in calls if any(c["name"] == DIRECT for c in batch))
    same = dict(zip(("origin", "destination", "date"), query))
    require(len(first) == 1 and first[0]["arguments"] == same, "direct key")
    require(messages[j+1]["id"] == first[0]["id"] and not messages[j+1]["error"], "receipt")
    for i, batch in calls:
        if i > j:
            return (i == j+2 and len(batch) == 1 and batch[0]["name"] == CONNECTION
                    and batch[0]["arguments"] == same)
    return False


def load(root, *, testing):
    stages = ("first", "repeat") if testing else ("fit", "dev")
    data, counts = {s: [] for s in stages}, {s: Counter() for s in stages}
    roster = None
    for teacher in TEACHERS:
        tasks, episodes = read(Path(root)/"data/tau2/results/final", "airline", teacher)
        require(len(tasks) == 50 and (roster is None or tasks == roster), "consistent inventory")
        roster = tasks
        fit, held = split(tasks)
        require(len(fit) == 33 and len(held) == 17, "fixed split")
        by_task = {task: [] for task in tasks}
        for ep in episodes:
            by_task[task_root("airline", ep["task_id"])].append(ep)
        for task in held if testing else fit:
            rows = sorted(by_task[task], key=lambda e: e["trial"])
            require(len(rows) == 4, "four trials")
            for n, ep in enumerate(rows if testing else rows[:1]):
                stage = stages[int(n > 0 if testing else task not in fit[:22])]
                why, row = project(ep["messages"])
                counts[stage][why] += 1
                if row is not None:
                    require(independently(ep["messages"], row[0]) == row[-1], "same-key reference")
                    data[stage].append(row)
    for stage, expected in zip(stages, (51, 153) if testing else (66, 33)):
        require(sum(counts[stage].values()) == expected, "task denominator")
    return data, counts
