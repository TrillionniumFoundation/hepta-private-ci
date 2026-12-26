"""Lagged request fields for an offline pre-assistant snapshot."""
from dataclasses import dataclass
import re

from prefix import task_root
from ..student_trigger import router as r

check = r.check
USER = ("u_reference", "u_multiple", "u_manage", "u_reverse", "u_brief", "u_confirm",
        "u_selection", "u_recent_reference", "u_latest_manage", "u_latest_reverse")
TOOL = ("t_read_one", "t_read_many", "t_batch", "t_waiting", "t_last_unread", "t_multiple_unread",
        "t_has_pending", "t_has_delivered", "t_last_pending", "t_last_delivered", "t_mentions_read",
        "t_product_overlap", "t_product_complete", "t_matches_manage", "t_matches_reverse",
        "t_last_matches", "t_product_and_status", "t_after_product", "t_repeat", "t_complete_calls")
FLAG = {
    "multiple": re.compile(r"\b(all|both|orders|multiple|every|each|everything|several)\b"),
    "manage": re.compile(r"\b(cancel\w*|modif\w*|chang\w*|address|pending|payment|redirect\w*)\b"),
    "reverse": re.compile(r"\b(return\w*|refund\w*|exchang\w*|delivered|send back)\b"),
    "confirm": re.compile(r"\b(yes|yeah|no|correct|confirm\w*|sure|ok|okay|please do)\b"),
    "selection": re.compile(r"\b(item\w*|product\w*|color|size|model|brand|version|pair|piece)\b"),
}


@dataclass(frozen=True)
class Example:
    task: str
    context: r.Context
    target: frozenset
    flags: frozenset


class Fields:
    def __init__(self):
        self.user = []
        self.outstanding = set()
        self.requests = []
        self.last_width = 0
        self.orders = []

    def add(self, message):
        role = message["role"]
        if role == "user":
            self.user.append((message.get("content") or "").lower())
        elif role == "assistant":
            reads = [c for c in message.get("tool_calls") or () if c["name"] == r.batch.READ]
            if reads:
                self.requests.extend(c["arguments"]["order_id"] for c in reads)
                self.last_width = len(reads)
                self.outstanding.update(c["id"] for c in reads)
        elif role == "tool" and message["id"] in self.outstanding:
            self.outstanding.remove(message["id"])
            if not message["error"]:
                obj = r.batch.source.v.parse_tool(message.get("content"))
                if isinstance(obj, dict) and "order_id" in obj:
                    self.orders.append(obj)

    def snapshot(self, obs):
        latest = self.user[-1] if self.user else ""
        text = " ".join(self.user)
        manage = bool(FLAG["manage"].search(text))
        reverse = bool(FLAG["reverse"].search(text))
        words = r.host.words(text)
        user = (bool(obs.references), FLAG["multiple"].search(text), manage, reverse,
                bool(latest) and len(r.host.words(latest)) <= 5, FLAG["confirm"].search(latest),
                FLAG["selection"].search(text),
                any(r.host.mentioned(latest, oid) for oid in obs.roster),
                FLAG["manage"].search(latest), FLAG["reverse"].search(latest))
        orders = [x for x in self.orders if x["order_id"] in obs.roster]
        statuses = [x.get("status") for x in orders]
        head = statuses[-1] if statuses else None
        def relevant(status):
            return (status == "pending" and manage) or (status == "delivered" and reverse)
        overlap = complete = strongest = False
        for x in orders:
            for line in x.get("items") or ():
                product = r.host.words(line.get("name", ""))
                overlap |= bool(product & words)
                complete |= bool(product and product <= words)
                strongest |= bool(product & words and relevant(x.get("status")))
        remaining = len(set(obs.roster) - obs.past)
        queried = set(self.requests)
        tool = (len(self.requests) == 1, len(self.requests) >= 2, self.last_width > 1,
                bool(self.outstanding), remaining == 1, remaining >= 2, "pending" in statuses,
                "delivered" in statuses, head == "pending", head == "delivered",
                bool(set(obs.references) & queried), overlap, complete, manage and "pending" in statuses,
                reverse and "delivered" in statuses, relevant(head), strongest,
                any(r.host.words(line.get("name", "")) & words for line in
                    (orders[-1].get("items") or ()) if line.get("name")) if orders else False,
                len(self.requests) > len(queried), bool(obs.roster) and set(obs.roster) <= queried)
        return frozenset(name for name, flag in zip(USER + TOOL, user + tool, strict=True) if flag)


def project(ep):
    visible = Fields()
    old = iter(r.prefix(ep))
    for msg in ep["messages"]:
        if msg["role"] == "assistant":
            row = next(old)
            flags = visible.snapshot(row.context.observed)
            yield Example(row.task, row.context, row.target, flags)
        visible.add(msg)
    check(next(old, None) is None)


def cases(episodes, owners, training):
    records = []
    for ep in episodes:
        if task_root("retail", ep["task_id"]) not in owners:
            continue
        if training and ep["reward_info"]["reward"] != 1:
            continue
        records.extend(project(ep))
    return records
