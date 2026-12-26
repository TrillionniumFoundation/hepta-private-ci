"""Bounded features of public simulated assistant prefixes. Never dispatch a tool."""

from dataclasses import dataclass
from hashlib import sha1, sha256
from itertools import combinations
import json
from pathlib import Path
import re

import numpy as np

HERE = Path(__file__).resolve().parent
DOMAINS = ("airline", "retail")
TEACHERS = ("claude", "gpt", "mini", "o4")
TOOLS = {
    "airline": """book_reservation calculate cancel_reservation get_flight_status
        get_reservation_details get_user_details list_all_airports search_direct_flight
        search_onestop_flight send_certificate transfer_to_human_agents
        update_reservation_baggages update_reservation_flights update_reservation_passengers""",
    "retail": """calculate cancel_pending_order exchange_delivered_order_items
        find_user_id_by_email find_user_id_by_name_zip get_order_details get_product_details
        get_user_details list_all_product_types modify_pending_order_address
        modify_pending_order_items modify_pending_order_payment modify_user_address
        return_delivered_order_items transfer_to_human_agents"""
}
ACTIONS = {d: ("reply", *sorted(s.split())) for d, s in TOOLS.items()}
WORDS = """cancel change update order address zip email name account confirm yes no payment
credit card refund return exchange item items want need like flight flights book reservation
passengers baggage date class direct ticket price cheapest airport travel number id details
check find status help please thanks proceed correct instead other new same different""".split()
CHANNELS = ("last", "seen", "clock", "words", "result")
WIDTHS = (17, 16, 11, len(WORDS), 11)
PAIRS = tuple(combinations(range(len(CHANNELS)), 2))
EDGES = tuple(CHANNELS[i] + "*" + CHANNELS[j] for i, j in PAIRS)
BINS = 48
BASE = 1 + sum(WIDTHS)
WIDTH = BASE + len(EDGES) * BINS


def require(test, why):
    if not test:
        raise ValueError(why)


def file_bytes(folder, spec):
    p = Path(folder) / spec["name"]
    data = p.read_bytes()
    header = b"blob %d\0" % len(data)
    require(len(data) == spec["bytes"] and sha1(header + data).hexdigest() == spec["git_blob"],
            "unexpected public input")
    return data


def partition(domain, ids):
    ids = sorted(ids, key=lambda s: sha256(f"route-v1/{domain}/{s}".encode()).digest())
    n = len(ids)
    return {s: (i, "train" if i < 3*n//5 else "dev" if i < 4*n//5 else "score")
            for i, s in enumerate(ids)}


class History:
    """Keep no original messages, account identifiers, free text or tool arguments."""

    def __init__(self):
        self.last = 16
        self.seen = set()
        self.words = ()
        self.result = ()
        self.step = 0
        self.parallel = False
        self.role = None

    def context(self, message):
        role = message["role"]
        self.role = None
        self.result = ()
        if role == "user":
            if message.get("tool_calls"):
                return
            words = set(re.findall("[a-z]+", (message.get("content") or "").lower()))
            self.words = tuple(i for i, w in enumerate(WORDS) if w in words)
            self.role = 0
        elif role == "tool":
            require(message.get("requestor") in {"user", "assistant"}, "unbound return")
            if message["requestor"] != "assistant":
                return
            text = (message.get("content") or "").strip()
            bucket = sum(len(text) >= k for k in (1, 32, 128, 512, 2048, 8192))
            self.result = (bucket, 7 + int(text.startswith("{")) + 2*int(text.startswith("[")))
            if message.get("error"):
                self.result += (10,)
            self.role = 1
        else:
            raise ValueError("unexpected speaker")

    def before(self):
        if self.role is None:
            return None
        bucket = sum(self.step >= n for n in (1, 2, 3, 5, 9, 15, 24))
        clock = (self.role, 2 + bucket) + ((10,) if self.parallel else ())
        return ((self.last,), tuple(sorted(self.seen)), clock, self.words, self.result)

    def observe(self, code, parallel):
        require(type(code) is int and 0 <= code < 16, "action range")
        self.seen.add(code)
        self.last, self.parallel, self.role = code, parallel, None
        self.step += 1


def project(episode, domain):
    h = History()
    for j, m in enumerate(episode["messages"]):
        if m["role"] != "assistant":
            h.context(m)
            continue
        prefix = h.before()
        calls = m.get("tool_calls") or []
        code = ACTIONS[domain].index(calls[0]["name"] if calls else "reply")
        if prefix is not None:
            yield j, prefix, code
        h.observe(code, len(calls) > 1)


def encode(channels):
    """OR pooling of bounded conjunctions. Edges each have their own disjoint bins."""
    x = np.zeros(WIDTH, np.uint8)
    x[0] = 1
    start = 1
    for group, size in zip(channels, WIDTHS, strict=True):
        for i in group:
            require(0 <= i < size, "prefix range")
            x[start + i] = 1
        start += size
    for a, b in PAIRS:
        for u in channels[a]:
            for v in channels[b]:
                x[start + ((u+1)*31 + (v+1)*17 + 7*u*v) % BINS] = 1
        start += BINS
    return x


@dataclass
class Panel:
    x: np.ndarray
    y: np.ndarray
    group: np.ndarray
    source: np.ndarray
    trial: np.ndarray
    phase: np.ndarray
    success: np.ndarray
    actions: int

    def subset(self, keep):
        values = (self.x, self.y, self.group, self.source, self.trial, self.phase, self.success)
        return Panel(*(v[keep] for v in values), self.actions)


def load(folder, domain, phases=("train", "dev")):
    require(domain in DOMAINS, "domain")
    meta = json.loads((HERE / "sources.json").read_text())
    files = [f for f in meta["objects"] if f"_{domain}_" in f["name"]]
    require(len(files) == 4, "coverage")
    ids, rows = None, []
    for source, f in enumerate(files):
        data = json.loads(file_bytes(folder, f))
        current = {task["id"] for task in data["tasks"]}
        if ids is None:
            ids = current
            parts = partition(domain, ids)
        require(ids == current and len(ids) == len(data["tasks"]), "mismatched tasks")
        seen = set()
        for episode in data["simulations"]:
            task, attempt = episode["task_id"], episode["trial"]
            key = task, attempt
            require(key not in seen and task in ids and attempt in range(4), "duplicate/bad run")
            seen.add(key)
            g, phase = parts[task]
            if phase not in phases:
                continue
            ok = episode["reward_info"]["reward"] == 1
            for _, channels, y in project(episode, domain):
                rows.append((encode(channels), y, g, source, attempt, phase, ok))
        require(len(seen) == 4 * len(ids), "incomplete attempts")
    x, *meta = zip(*rows, strict=True)
    return Panel(np.stack(x), *(np.array(c) for c in meta), len(ACTIONS[domain]))
