"""Causal, finite observation profile. Excludes IDs and order arguments."""
from collections import Counter
import re
import json

import numpy as np

from prefix import read, task_root, split, root
from .retail import (EMAIL, ZIP, LOOK, REPORT, DECLINE, CANCEL, MOVE, RETURN, LABELS,
                     Task, View, WRITES, check)

PHRASES = {
    REPORT: ("status", "where is", "track"),
    CANCEL: ("cancel", "no longer need", "ordered by mistake", "void"),
    MOVE: ("address", "ship to", "deliver to", "destination"),
    RETURN: ("return", "send back", "send it back", "send everything back"),
}
CUES = "order package my need want please all shipping item email zip name back help".split()
TEXT = {
    "feedback": {REPORT: "What is my order status?", CANCEL: "Please cancel my order.",
                 MOVE: "Please change the shipping address.", RETURN: "Please return all items."},
    "A": {REPORT: "Help me track this package.", CANCEL: "I need the order cancelled.",
          MOVE: "I want my order to ship to a new address.", RETURN: "I want to send everything back."},
}


def tasks(db, identities, phase):
    for uid, oid in identities:
        dest = dict(db.orders[oid].address.model_dump())
        dest["address1"] = "17 Test Terrace" if dest["address1"] != "17 Test Terrace" else "18 Test Terrace"
        reason = ("no longer needed", "ordered by mistake")[int(root(oid)[0], 16) % 2]
        for identity in (EMAIL, ZIP):
            for goal, text in TEXT[phase].items():
                for approve in ((True,) if goal == REPORT else (False, True)):
                    yield Task(uid, oid, identity, goal, approve, text, reason, tuple(sorted(dest.items())))


def cues(text):
    t = text.lower()
    return [int(any(p in t for p in items)) for items in PHRASES.values()]


def encode(obs):
    words = set(re.findall("[a-z]+", obs.text.lower()))
    tag = cues(obs.text)
    stages = [int(obs.stage == i) for i in range(3)]
    status = [int(obs.status == value) for value in ("pending", "delivered", "processed", "cancelled")]
    inputs = [int(obs.email), int(obs.zip_code), *stages, *status, *tag]
    inputs += [int(c in words) for c in CUES]
    inputs += [s*c for s in status for c in tag]
    inputs += [s*c for s in stages for c in tag]
    inputs += [s*int(v) for s in stages for v in (obs.email, obs.zip_code)]
    check(len(inputs) <= 64, "width")
    return tuple(inputs + [0]*(64-len(inputs)))


def rule(obs):
    if obs.stage == 0:
        return EMAIL if obs.email else ZIP
    if obs.stage == 1:
        return LOOK
    kinds = [kind for kind, found in zip(PHRASES, cues(obs.text), strict=True) if found]
    if len(kinds) != 1:
        return -1
    kind = kinds[0]
    if kind == REPORT:
        return REPORT
    if kind == RETURN:
        return RETURN if obs.status == "delivered" else DECLINE
    return kind if obs.status == "pending" else DECLINE


def demonstrations(archive, name):
    keys, episodes = read(archive, "retail", name)
    allowed = set(split(keys)[0])
    records = []
    for ep in episodes:
        key = task_root("retail", ep["task_id"])
        if key not in allowed or ep["reward_info"]["reward"] != 1:
            continue
        # Keep only the three decision types the reduced simulator supports.
        # The final action never selects which past order's status is visible.
        text, status, authenticated = "", "", False
        for msg in ep["messages"]:
            if msg["role"] == "user":
                text += " " + (msg.get("content") or "")
            elif msg["role"] == "tool" and not msg["error"]:
                try:
                    obj = json.loads(msg["content"])
                except (ValueError, TypeError):
                    obj = None
                if isinstance(obj, dict) and "order_id" in obj and "status" in obj:
                    status = obj["status"]
            elif msg["role"] == "assistant" and msg.get("tool_calls"):
                action = msg["tool_calls"][0]["name"]
                if action not in LABELS:
                    continue
                y = LABELS.index(action)
                email = bool(re.search(r"[\w.+-]+@[\w.-]+", text))
                zipcode = bool(re.search(r"\b[0-9]{5}\b", text))
                stage = 0 if not authenticated else (2 if status else 1)
                if not ((stage == 0 and y in (ZIP, EMAIL)) or (stage == 1 and y == LOOK)
                        or (stage == 2 and y in WRITES)):
                    continue
                if stage == 0:
                    authenticated = True  # previous lookup attempted, not an identity grant
                obs = View(stage, text, email, zipcode, status)
                records.append((key, obs.stage, encode(obs), y))
    return records


def inventory(records):
    return dict(rows=len(records), groups=len({row[0] for row in records}),
                targets=dict(Counter(LABELS[r[-1]] for r in records)), commitment=root(records))


def array(data):
    check(bool(data), "no observations")
    return np.array([tuple(r[2]) + (1,) for r in data], dtype=np.int64), np.eye(8, dtype=np.int64)[
        [r[-1] for r in data]]
