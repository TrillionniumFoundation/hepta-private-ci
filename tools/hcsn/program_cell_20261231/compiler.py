"""Compile an explicitly authored finite program into integer network weights."""
from dataclasses import dataclass
import hashlib
import json
import re

from .numeric import Weights, _unique_object


SOURCE_SCHEMA = "hepta.program-cell.source.v1"
NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,63}\Z")


def _names(values, limit, label):
    if type(values) is not list or not 1 <= len(values) <= limit:
        raise ValueError(f"{label}: invalid name count")
    if any(type(x) is not str or NAME.fullmatch(x) is None for x in values):
        raise ValueError(f"{label}: invalid identifier")
    if len(set(values)) != len(values):
        raise ValueError(f"{label}: duplicate identifier")
    return tuple(values)


@dataclass(frozen=True)
class Compilation:
    weights: Weights
    state_names: tuple
    event_names: tuple
    output_names: tuple
    rule_names: tuple
    source_sha256: str

    def source_map(self):
        return dict(schema="hepta.program-cell.source-map.v1", source_sha256=self.source_sha256,
                    weights_sha256=self.weights.identity, state=list(self.state_names),
                    events=list(self.event_names), outputs=list(self.output_names),
                    rules=list(self.rule_names), gradients=0, optimizer_steps=0,
                    knowledge_source="explicit authored transition program")


def compile_program(source):
    if type(source) is bytes:
        if len(source) > 1_048_576:
            raise ValueError("source exceeds byte cap")
        source = json.loads(source, object_pairs_hook=_unique_object)
    if type(source) is not dict or set(source) != {
            "schema", "state", "events", "outputs", "initial", "rules"}:
        raise ValueError("source keys mismatch")
    if source["schema"] != SOURCE_SCHEMA:
        raise ValueError("source schema mismatch")
    states = _names(source["state"], 32, "state")
    events = _names(source["events"], 16, "events")
    outputs = _names(source["outputs"], 32, "outputs")
    n, e, o = len(states), len(events), len(outputs)
    initial = source["initial"]
    if type(initial) is not list or len(initial) != n or any(
            type(x) is not int or x not in (0, 1) for x in initial):
        raise ValueError("initial must list every binary state coordinate")
    rules = source["rules"]
    if type(rules) is not list or not 1 <= len(rules) <= 128:
        raise ValueError("rule count outside fixed capacity")
    r = len(rules)
    guard, bias = [], []
    update, output = [0] * (n * r), [0] * (o * r)
    rule_names = []
    for i, rule in enumerate(rules):
        if type(rule) is not dict or set(rule) != {"id", "event", "when", "set", "emit"}:
            raise ValueError("rule keys mismatch")
        name = _names([rule["id"]], 1, "rule id")[0]
        if name in rule_names:
            raise ValueError("duplicate rule id")
        rule_names.append(name)
        if type(rule["event"]) is not str or rule["event"] not in events:
            raise ValueError("unknown rule event")
        for key in ("when", "set"):
            mapping = rule[key]
            if type(mapping) is not dict or any(
                    name not in states or type(value) is not bool
                    for name, value in mapping.items()):
                raise ValueError(f"{key}: unknown state or non-Boolean literal")
        emitted = rule["emit"]
        if type(emitted) is not list or any(type(x) is not str or x not in outputs for x in emitted):
            raise ValueError("unknown emitted output")
        if len(set(emitted)) != len(emitted):
            raise ValueError("duplicate emitted output")
        row = [0] * (n + e)
        row[n + events.index(rule["event"])] = 1
        for name, value in rule["when"].items():
            row[states.index(name)] = 1 if value else -1
        guard.extend(row)
        bias.append(-sum(value is True for value in rule["when"].values()))
        for name, value in rule["set"].items():
            update[states.index(name) * r + i] = 1 if value else -1
        for name in emitted:
            output[outputs.index(name) * r + i] = 1
    weights = Weights(n, e, o, r, initial, guard, bias, update, output)
    source_bytes = json.dumps(source, sort_keys=True, separators=(",", ":")).encode()
    return Compilation(weights, states, events, outputs, tuple(rule_names),
                       hashlib.sha256(source_bytes).hexdigest())
