"""Exact visible grouping and complete-action legality before LP optimization."""
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
import re
from lp_arithmetic import AdmissionError

SCHEMA = "hepta.visible-gate.exact-input.v1"
IDENTITIES = {"generator", "law", "fees", "preference_clock", "visible_features", "budget_contract"}
TOP_KEYS = {"schema", "identities", "cap", "budget", "contexts"}
MAX_INPUT_BYTES = 262144
ZERO, ONE = Fraction(0), Fraction(1)


@dataclass(frozen=True)
class Action:
    ndu: Fraction
    external: Fraction
    max_work: int


@dataclass(frozen=True)
class Context:
    identifier: str
    visible: tuple
    weight: Fraction
    actions: tuple


@dataclass(frozen=True)
class Group:
    ordinal: int
    visible: tuple
    rows: tuple
    allowed: tuple


@dataclass(frozen=True)
class Problem:
    contexts: tuple
    groups: tuple
    cap: int
    budget: Fraction
    input_sha256: str
    identities: dict


def keys(value, expected, field):
    if type(value) is not dict or set(value) != expected:
        raise AdmissionError("keys", field+" must have exactly its declared keys")


def text(value, field, maximum=128):
    if type(value) is not str or not 1 <= len(value) <= maximum or not value.isascii():
        raise AdmissionError("text", field+" must be a nonempty bounded ASCII string")
    return value


def admit(raw, arithmetic):
    if type(raw) is not dict:
        raise AdmissionError("keys", "Input must be a plain JSON object")
    try:
        encoded = json.dumps(raw, sort_keys=True, separators=(",", ":"),
                             ensure_ascii=True, allow_nan=False).encode("ascii")
    except (TypeError, ValueError, OverflowError) as error:
        raise AdmissionError("json", "Input must be finite plain JSON") from error
    if len(encoded) > MAX_INPUT_BYTES:
        raise AdmissionError("input_bytes", "Input JSON exceeds the frozen byte cap")
    # Break all caller aliases before admission; this is not a hostile-object security API.
    value = json.loads(encoded)
    keys(value, TOP_KEYS, "input")
    if value["schema"] != SCHEMA:
        raise AdmissionError("schema", "Unknown exact LP input schema")
    keys(value["identities"], IDENTITIES, "identities")
    identities = {k: text(v, k) for k, v in value["identities"].items()}
    cap = value["cap"]
    if type(cap) is not int or not 0 <= cap <= 40:
        raise AdmissionError("cap", "Hard work cap must be an integer between zero and forty")
    budget = arithmetic.input(value["budget"], "budget")
    if arithmetic.cmp(budget, ZERO) <= 0:
        raise AdmissionError("budget", "External moment budget must be strictly positive")
    rows = value["contexts"]
    if type(rows) is not list or not 1 <= len(rows) <= 128:
        raise AdmissionError("context_count", "The profile admits one to 128 contexts")
    contexts, identifiers, width = [], set(), None
    for index, row in enumerate(rows):
        keys(row, {"id", "visible", "weight", "actions"}, "context")
        identifier = text(row["id"], "context id", 48)
        if re.fullmatch(r"[A-Za-z0-9_-]+", identifier) is None:
            raise AdmissionError("identifier", "Context id has unsupported characters")
        if identifier in identifiers:
            raise AdmissionError("duplicate_id", "Context ids must be distinct")
        identifiers.add(identifier)
        visible = row["visible"]
        if type(visible) is not list or len(visible) > 15:
            raise AdmissionError("feature_width", "At most fifteen exact visible coordinates are admitted")
        if width is None:
            width = len(visible)
        if len(visible) != width:
            raise AdmissionError("feature_width", "All contexts use the same feature width")
        features = tuple(arithmetic.input(x, "visible") for x in visible)
        weight = arithmetic.input(row["weight"], "weight")
        if arithmetic.cmp(weight, ZERO) <= 0:
            raise AdmissionError("weight", "Every declared context has positive weight")
        data = row["actions"]
        if type(data) is not dict or not data or not set(data) <= {"stop", "query"}:
            raise AdmissionError("actions", "Actions are a nonempty subset of stop/query")
        actions = []
        for name in ("stop", "query"):
            if name not in data:
                actions.append(None)
                continue
            action = data[name]
            keys(action, {"ndu", "external", "max_work"}, "action")
            ndu = arithmetic.input(action["ndu"], "ndu moment")
            external = arithmetic.input(action["external"], "external moment")
            if arithmetic.cmp(ndu, ZERO) <= 0 or arithmetic.cmp(external, ZERO) <= 0:
                raise AdmissionError("moment", "Complete action moments must be strictly positive")
            work = action["max_work"]
            if type(work) is not int or not 0 <= work <= 1000000:
                raise AdmissionError("work", "Declared whole-path work must be a bounded nonnegative integer")
            actions.append(Action(ndu, external, work))
        contexts.append(Context(identifier, features, weight, tuple(actions)))
    if arithmetic.cmp(arithmetic.total(row.weight for row in contexts), ONE) != 0:
        raise AdmissionError("weight_sum", "Exact context weights must sum to one")
    grouped = {}
    for index, row in enumerate(contexts):
        grouped.setdefault(row.visible, []).append(index)
    groups = []
    for ordinal, (visible, indices) in enumerate(grouped.items()):
        allowed = tuple(action for action in (0, 1) if all(
            contexts[i].actions[action] is not None and contexts[i].actions[action].max_work <= cap
            for i in indices))
        groups.append(Group(ordinal, visible, tuple(indices), allowed))
    problem = Problem(tuple(contexts), tuple(groups), cap, budget,
                      hashlib.sha256(encoded).hexdigest(), identities)
    arithmetic.event("admission_complete_before_optimization", input_sha256=problem.input_sha256,
                     context_count=len(contexts), group_count=len(groups),
                     groups=[{"ordinal": g.ordinal, "visible": g.visible, "rows": g.rows,
                              "allowed": g.allowed} for g in groups])
    return problem
