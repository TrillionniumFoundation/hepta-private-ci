"""Frozen mechanical refusals for the separate arbitrary-prior compiler."""
from dataclasses import replace
from fractions import Fraction as F
import json


def callbacks(field, head, state):
    # Build task kwargs explicitly; do not normalize invalid numeric types.
    def t(name, value):
        args = dict(b=F(1, 2), p=F(3, 4), c=F(1, 64))
        args[name] = value
        return field.Task(**args)

    out = []
    for name, key, value in [("p-half", "p", F(1, 2)), ("p-one", "p", F(1)),
            ("p-zero", "p", F(0)), ("cost-zero", "c", F(0)), ("cost-negative", "c", F(-1)),
            ("prior-negative", "b", F(-1)), ("prior-large", "b", F(2)),
            ("prior-float", "b", 0.5), ("likelihood-bool", "p", True),
            ("cost-integer", "c", 1), ("wide-input", "b", F(1, 2**32))]:
        out.append((name, lambda key=key, value=value: t(key, value)))
    for name, key, value in [("profile-bool", "max_internal", True),
            ("profile-negative", "max_internal", -1), ("profile-internal", "max_internal", 32),
            ("profile-grid", "max_grid_steps", 513), ("profile-bits-low", "max_fraction_bits", 31),
            ("profile-bits-high", "max_fraction_bits", 8193),
            ("profile-policy-zero", "max_policy_evaluations", 0),
            ("profile-policy-high", "max_policy_evaluations", 65)]:
        out.append((name, lambda key=key, value=value: field.Profile(**{key: value})))
    for name, prior, options in [("internal-budget", F(1, 2), {"max_internal": 1}),
            ("grid-budget", F(1, 2), {"max_grid_steps": 0}),
            ("bit-budget", F(1, 2**32 - 1), {"max_fraction_bits": 32}),
            ("policy-budget", F(1, 2), {"max_policy_evaluations": 1})]:
        out.append((name, lambda prior=prior, options=options: field.compile_head(
            field.Task(prior, F(3, 4), F(1, 64)), field.Profile(**options))))

    def altered(kind):
        obj = json.loads(head.payload)
        if kind in ("source_sha256", "runtime_id", "task_id"):
            obj[kind] = "0" * 64
        elif kind == "prior":
            obj["task"]["prior_h0"] = "1/3"
        elif kind == "weight":
            obj["rows"][obj["initial_state"]]["weights"][2] = "0/1"
        elif kind == "action-bool":
            obj["rows"][obj["initial_state"]]["action"] = True
        elif kind == "initial-bool":
            obj["initial_state"] = True
        elif kind == "child":
            obj["rows"][obj["initial_state"]]["children"][0] = 9999
        elif kind == "extra":
            obj["extra"] = 0
        payload = field.canonical(obj) + (b"\n" if kind == "noncanonical" else b"")
        return field.LoadedHead(payload)

    for kind in ("source_sha256", "runtime_id", "task_id", "prior", "weight",
                 "action-bool", "initial-bool", "child", "extra", "noncanonical"):
        out.append(("payload-" + kind, lambda kind=kind: altered(kind)))
    for name, key, value in [("foreign-head", "head_sha256", "0" * 64),
            ("foreign-task", "task_id", "0" * 64), ("foreign-runtime", "runtime_id", "0" * 64),
            ("nonstring-head", "head_sha256", 1), ("nonstring-task", "task_id", True),
            ("nonstring-runtime", "runtime_id", []), ("row-bool", "row", True), ("row-large", "row", 9999)]:
        out.append((name, lambda key=key, value=value: head.forward(replace(state, **{key: value}))))
    for name, observation in [("observe-bool", True), ("observe-zero", 0),
                              ("observe-two", 2), ("observe-string", "+1"),
                              ("observe-fraction", F(1))]:
        out.append((name, lambda observation=observation: head.observe(state, observation)))
    parser = [("utf16le-bom", b"\xff\xfe" + b"[]".decode().encode("utf-16-le")),
              ("utf16be-bom", b"\xfe\xff" + b"[]".decode().encode("utf-16-be")),
              ("utf32le-bom", b"\xff\xfe\x00\x00" + "[]".encode("utf-32-le")),
              ("utf32be-bom", b"\x00\x00\xfe\xff" + "[]".encode("utf-32-be")),
              ("utf16le-no-bom", "[]".encode("utf-16-le")),
              ("utf32le-no-bom", "[]".encode("utf-32-le")),
              ("non-ascii", b'"\xc3\xa9"'), ("depth33", b"[" * 33 + b"0" + b"]" * 33),
              ("depth10000", b"[" * 10000 + b"0" + b"]" * 10000),
              ("integer11", b"10000000000"), ("duplicate", b'{"x":0,"x":0}'),
              ("float", b"0.5"), ("nonfinite", b"NaN")]
    out.extend((name, lambda payload=payload: field.strict_json(payload)) for name, payload in parser)
    if len(out) != 59 or len({name for name, _ in out}) != 59:
        raise AssertionError("frozen unique negative budget")
    return out
