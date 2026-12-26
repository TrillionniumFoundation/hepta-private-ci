"""Prefix-only typed candidates. Full-episode observations are confined to a timing audit."""
from collections import Counter
from dataclasses import dataclass
import json
import re

from prefix import task_root
from ..student_slots import learner as l

check, env = l.check, l.env
TOOLS = {env.LABELS[a]: a for a in l.SCHEMA}
CATEGORIES = ("user", "tool", "both", "absent", "empty")
NAME = re.compile(r"(?:^|(?i:\bmy (?:full )?name is|\bthis is|\bi am|\bi['’]m|"
                  r"\bit['’]s|\bname[:=]))\s*([A-Z][A-Za-z’'-]+)\s+([A-Z][A-Za-z’'-]+)\b")
ADDRESS = re.compile(r"\b\d{1,6}\s+(?:[A-Za-z0-9.'-]+\s+){1,5}(?:Street|St|Ave|Avenue|Way|"
                     r"Road|Rd|Lane|Ln|Boulevard|Blvd|Drive|Dr|Court|Ct|Parkway|Place)\b", re.I)
MATCH = {
    "user.mail": re.compile(r"(?<![\w.])[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}(?!\w)"),
    "user.postcode": re.compile(r"(?<!\w)\d{5}(?!\w)"),
    "user.order": re.compile(r"(?<!\w)#[A-Za-z]\d{5,}(?!\w)"),
    "user.reason": re.compile(r"\b(?:no longer needed|ordered by mistake)\b", re.I),
    "user.road": ADDRESS,
}


def raw(value):
    if isinstance(value, list):
        check(all(type(v) is str for v in value))
        return tuple(value)
    check(type(value) is str)
    return value


def norm(text):
    return " ".join(text.casefold().split())


def canonical(value):
    return tuple(norm(part) for part in value) if type(value) is tuple else norm(value)


def text_atoms(obj):
    if isinstance(obj, str):
        yield norm(obj)
    elif type(obj) in (int, float):
        yield norm(str(obj))
    elif isinstance(obj, list):
        for x in obj:
            yield from text_atoms(x)
    elif isinstance(obj, dict):
        for x in obj.values():
            yield from text_atoms(x)


def seen(value, texts):
    parts = value if type(value) is tuple else (value,)
    for part, required in Counter(parts).items():
        if not part:
            return False
        pattern = re.compile(r"(?<!\w)" + re.escape(part) + r"(?!\w)")
        total = 0
        for line in texts:
            if part in line:
                total += len(pattern.findall(line))
                if total >= required:
                    break
        if total < required:
            return False
    return bool(parts)


def classify(value, user, tool):
    v = canonical(value)
    if not v or (type(v) is tuple and any(not x for x in v)):
        return "empty"
    return ("absent", "user", "tool", "both")[int(seen(v, user)) + 2*int(seen(v, tool))]


def parse_tool(content):
    try:
        return json.loads(content)
    except (ValueError, TypeError):
        return content


class Prefix:
    def __init__(self):
        self.user, self.tool, self.fields = [], [], {}

    def put(self, key, val):
        if not (type(val) is str or (type(val) is tuple and val and all(type(v) is str for v in val))):
            return
        self.fields.setdefault(key + ".first", val)
        self.fields[key + ".last"] = val

    def say(self, text):
        self.user.append(norm(text))
        for key, rx in MATCH.items():
            for match in rx.finditer(text):
                value = match[0]
                self.put(key, value.lower() if key == "user.reason" else value)
        for m in NAME.finditer(text):
            self.put("user.given", m[1])
            self.put("user.family", m[2])

    def response(self, obj):
        self.tool.extend(text_atoms(obj))
        if not isinstance(obj, dict):
            return
        if "order_id" in obj:
            kind = "order"
            self.put("order.id", obj.get("order_id"))
            items = obj.get("items")
            if isinstance(items, list) and all(isinstance(v, dict) for v in items):
                ids = tuple(v.get("item_id") for v in items)
                self.put("order.items", ids)
                if ids:
                    self.put("order.head_item", ids[:1])
                    self.put("order.tail_item", ids[-1:])
            for item in obj.get("payment_history") or []:
                if isinstance(item, dict):
                    self.put("order.tender", item.get("payment_method_id"))
        elif "user_id" in obj:
            kind = "profile"
            self.put("profile.mail", obj.get("email"))
            name = obj.get("name")
            if isinstance(name, dict):
                self.put("profile.given", name.get("first_name"))
                self.put("profile.family", name.get("last_name"))
            for oid in obj.get("orders") or []:
                self.put("profile.order", oid)
        else:
            return
        address = obj.get("address")
        if isinstance(address, dict):
            for arg in l.ADDRESS:
                self.put(f"{kind}.{arg}", address.get(arg))

    def absorb(self, message):
        role = message["role"]
        if role == "user":
            self.say(message.get("content") or "")
        elif role == "tool" and not message["error"]:
            self.response(parse_tool(message.get("content")))


@dataclass(frozen=True)
class Call:
    task: str
    action: int
    fields: dict
    target: dict
    supported: dict
    hindsight: dict
    success: bool


def project(episode):
    task = task_root("retail", episode["task_id"])
    success = episode["reward_info"]["reward"] == 1
    history = Prefix()
    pending = []
    for message in episode["messages"]:
        if message["role"] != "assistant":
            history.absorb(message)
            continue
        # All same-message tool calls have the same input, never each other's arguments.
        snapshot = history.fields.copy()
        for call in message.get("tool_calls") or []:
            if call["name"] not in TOOLS:
                continue
            action = TOOLS[call["name"]]
            target = {arg: raw(value) for arg, value in call["arguments"].items()}
            check(set(target) == set(l.SCHEMA[action]))
            before = {arg: classify(v, history.user, history.tool) for arg, v in target.items()}
            pending.append((action, snapshot, target, before))
    for action, fields, target, before in pending:
        # Negative control only. Neither future values nor visibility labels become features.
        after = {arg: classify(v, history.user, history.tool) if before[arg] == "absent" else before[arg]
                 for arg, v in target.items()}
        yield Call(task, action, fields, target, before, after, success)
