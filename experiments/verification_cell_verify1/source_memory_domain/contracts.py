"""A bounded public description of a target, never the hidden test instances."""

import json
import math
import re

from ..model_protocol import canonical


SCHEMA = "hepta.source-memory-public-target.recovery-v2"
EVENTS = {"finite_test_failure", "universal_semantic_claim"}


def fields(value, expected):
    if type(value) is not dict or set(value) != set(expected):
        raise ValueError("exact registered fields required")


def sha256(value):
    if type(value) is not str or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise ValueError("complete SHA256 required")
    return value


def _length(value, optional=False):
    if value is None and optional:
        return
    if type(value) is not int or not 0 <= value <= 1_000_000:
        raise ValueError("bounded nonnegative public length required")


def _type(value, depth=0):
    if type(value) is not dict or depth > 3:
        raise ValueError("bounded public argument type required")
    kind = value.get("type")
    if kind in ("integer", "number"):
        fields(value, ("type", "minimum", "maximum"))
        for key in ("minimum", "maximum"):
            number = value[key]
            allowed = (int,) if kind == "integer" else (int, float)
            if number is not None:
                if type(number) not in allowed or abs(number) > 1e308 or not math.isfinite(number):
                    raise ValueError("finite numeric public bound required")
        low, high = value["minimum"], value["maximum"]
    elif kind in ("string", "array"):
        fields(value, ("type", "min_length", "max_length", "items") if kind == "array"
               else ("type", "min_length", "max_length"))
        _length(value["min_length"])
        _length(value["max_length"], optional=True)
        low, high = value["min_length"], value["max_length"]
        if kind == "array":
            _type(value["items"], depth+1)
    else:
        raise ValueError("unregistered public argument type")
    if low is not None and high is not None and low > high:
        raise ValueError("ordered public bounds required")


def validate_contract(value):
    fields(value, ("schema", "event", "domain"))
    if value["schema"] != SCHEMA or type(value["event"]) is not str or value["event"] not in EVENTS:
        raise ValueError("registered target event required")
    domain = value["domain"]
    if type(domain) is not dict:
        raise ValueError("public domain object required")
    if domain.get("status") == "unknown":
        fields(domain, ("status",))
    else:
        fields(domain, ("status", "arguments", "distribution"))
        if domain["status"] != "declared" or type(domain["arguments"]) is not list or not 1 <= len(domain["arguments"]) <= 4:
            raise ValueError("bounded declared argument domain required")
        for argument in domain["arguments"]:
            _type(argument)
        fields(domain["distribution"], ("id", "version"))
        for identifier in domain["distribution"].values():
            if type(identifier) is not str or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,127}", identifier) is None:
                raise ValueError("bounded public distribution identifier required")
    return json.loads(canonical(value))


def unknown_finite_contract():
    return dict(schema=SCHEMA, event="finite_test_failure", domain=dict(status="unknown"))
