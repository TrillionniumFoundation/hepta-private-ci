"""Prefix-only projection of six pinned public simulations. No session discovery."""

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re

Q = 1 << 24
DOMAINS = ("airline", "retail")
TOOLS = {
    "airline": """book_reservation calculate cancel_reservation get_flight_status
    get_reservation_details get_user_details list_all_airports search_direct_flight
    search_onestop_flight send_certificate transfer_to_human_agents
    update_reservation_baggages update_reservation_flights update_reservation_passengers""",
    "retail": """calculate cancel_pending_order exchange_delivered_order_items
    find_user_id_by_email find_user_id_by_name_zip get_order_details get_product_details
    get_user_details list_all_product_types modify_pending_order_address
    modify_pending_order_items modify_pending_order_payment modify_user_address
    return_delivered_order_items transfer_to_human_agents""",
}
ACTIONS = {d: ["reply", *s.split()] for d, s in TOOLS.items()}
CUES = ("cancel change return exchange address payment order item product flight "
        "reservation book ticket baggage refund status yes confirm email zip name "
        "help human date").split()
PINS = json.loads(Path(__file__).with_name("inputs.json").read_bytes())


def encoded(obj):
    return json.dumps(obj, separators=(",", ":"), sort_keys=True, allow_nan=False).encode()


def root(obj):
    return hashlib.sha256(encoded(obj)).hexdigest()


def task_root(domain, task):
    return hashlib.sha256(f"cell-v1/{domain}/{task}".encode()).hexdigest()


@dataclass(frozen=True)
class Step:
    source: str
    sample: str
    teacher: str
    success: bool
    x: tuple
    y: int
    parallel: bool


class Prefix:
    """One trajectory, no future turns or rewards in the representation."""

    def __init__(self):
        self.last = None
        self.seen = set()
        self.parallel = self.repeated = False
        self.cues = set()
        self.turn = 0

    def observe_user(self, text):
        self.cues = set(CUES).intersection(re.findall(r"[a-z]+", (text or "").lower()))

    def before(self, role):
        if role not in ("tool", "user"):
            raise ValueError("unscorable prefix")
        flags = [role == "tool", self.turn < 2, self.turn >= 4, self.turn >= 8,
                 self.turn >= 12, self.parallel, self.repeated, self.last == 0]
        return tuple(map(int, flags + [self.last == i for i in range(16)]
                         + [i in self.seen for i in range(16)]
                         + [cue in self.cues for cue in CUES]))

    def observe_action(self, index, parallel):
        self.repeated = self.last == index
        self.last, self.parallel = index, parallel
        self.seen.add(index)
        self.turn += 1


def project(domain, teacher, episode):
    history, prev = Prefix(), None
    source = task_root(domain, episode["task_id"])
    success = episode["reward_info"]["reward"] == 1
    for i, message in enumerate(episode["messages"]):
        role = message["role"]
        if role == "user":
            history.observe_user(message.get("content"))
        elif role == "assistant":
            features = history.before(prev) if prev in ("user", "tool") else None
            calls = message.get("tool_calls") or []
            name = calls[0]["name"] if calls else "reply"
            index = ACTIONS[domain].index(name)
            if features is not None:
                sample = root([source, teacher, episode["trial"], i])
                yield Step(source, sample, teacher, success, features, index, len(calls) > 1)
            history.observe_action(index, len(calls) > 1)
        elif role != "tool":
            raise ValueError("unexpected event role")
        prev = role


def read(archive, domain, teacher):
    [name] = [n for n in PINS if n.startswith(teacher + "-") and f"_{domain}_" in n]
    path = Path(archive) / name
    if path.stat().st_size > 32 * 1024**2:
        raise ValueError("oversize archive")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PINS[name]:
        raise ValueError("unrecognized archive")
    episodes = json.loads(raw)["simulations"]
    tasks = sorted({task_root(domain, ep["task_id"]) for ep in episodes})
    if len(episodes) != 4 * len(tasks) or len({(e["task_id"], e["trial"]) for e in episodes}) != len(episodes):
        raise ValueError("episode inventory")
    return tasks, episodes


def split(tasks):
    k = len(tasks) * 2 // 3
    return tasks[:k], tasks[k:]


def rows(archive, domain, teacher, training):
    tasks, episodes = read(archive, domain, teacher)
    selected = set(split(tasks)[0 if training else 1])
    result = []
    for ep in episodes:
        if task_root(domain, ep["task_id"]) in selected:
            if not training or ep["reward_info"]["reward"] == 1:
                result.extend(project(domain, teacher, ep))
    if len({s.sample for s in result}) != len(result):
        raise ValueError("duplicate sample")
    return tasks, result
