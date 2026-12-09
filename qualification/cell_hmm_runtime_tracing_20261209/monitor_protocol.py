"""Bounded CPython monitoring diagnostic; no Model, training, RNG, or network."""
import hashlib
import inspect
import json
from pathlib import Path
import platform
import sys

EVENTS = ("PY_START", "PY_RESUME", "PY_RETURN", "PY_YIELD", "PY_THROW",
          "PY_UNWIND", "RAISE", "RERAISE", "EXCEPTION_HANDLED", "STOP_ITERATION")
MASK = inspect.CO_GENERATOR | inspect.CO_COROUTINE | inspect.CO_ASYNC_GENERATOR


def return_value():
    return 42


def return_none():
    return None


def handled():
    try:
        raise ValueError("expected handled fixture")
    except ValueError:
        return 42


def raising_leaf():
    raise ValueError("propagated fixture")


def parent_handles():
    try:
        raising_leaf()
    except ValueError:
        return None


def bare_reraise():
    try:
        raising_leaf()
    except ValueError:
        raise


def yields():
    yield 7
    yield None
    return "done"


FUNCTIONS = (return_value, return_none, handled, raising_leaf, parent_handles, bare_reraise, yields)
TARGETS = {f.__code__: f.__name__ for f in FUNCTIONS}


def classify(events, expected, actual_version, verified_version):
    if actual_version != verified_version:
        return {"verdict": "UNKNOWN_FAIL_CLOSED", "reason": "UNVALIDATED_PYTHON_PROFILE"}
    if any(e["event"] not in EVENTS or not e["frame_matches_code"] for e in events):
        return {"verdict": "UNKNOWN_FAIL_CLOSED", "reason": "UNKNOWN_EVENT_OR_FRAME"}
    active, lifecycles, observations = {}, [], []
    for e in events:
        key = (e["frame_id"], e["name"])
        tag = e["event"]
        if tag == "PY_START":
            if key in active:
                return {"verdict": "UNKNOWN_FAIL_CLOSED", "reason": "DUPLICATE_START"}
            life = {"case": e["case"], "name": e["name"], "kind": e["kind"],
                    "start": 1, "resumes": 0, "throws": 0, "yields": 0, "terminal": None,
                    "suspended": False, "exception_events": []}
            active[key] = life
            lifecycles.append(life)
        elif key not in active:
            return {"verdict": "UNKNOWN_FAIL_CLOSED", "reason": "EVENT_WITHOUT_START"}
        else:
            life = active[key]
            if tag in ("PY_RESUME", "PY_THROW"):
                if life["kind"] != "generator" or not life["suspended"]:
                    return {"verdict": "UNKNOWN_FAIL_CLOSED", "reason": "INVALID_RESUME"}
                life["suspended"] = False
                life["resumes" if tag == "PY_RESUME" else "throws"] += 1
            elif tag == "PY_YIELD":
                if life["kind"] != "generator" or life["suspended"]:
                    return {"verdict": "UNKNOWN_FAIL_CLOSED", "reason": "INVALID_YIELD"}
                life["suspended"] = True
                life["yields"] += 1
            elif tag in ("PY_RETURN", "PY_UNWIND"):
                life["terminal"] = tag
                if tag == "PY_UNWIND":
                    life["unwind_type"] = e["value_type"]
                del active[key]
        if tag in ("RAISE", "RERAISE", "EXCEPTION_HANDLED", "STOP_ITERATION",
                   "PY_THROW", "PY_UNWIND"):
            detail = [e["case"], e["name"], tag, e["value_type"]]
            observations.append(detail)
            life["exception_events"].append(detail[2:])
    if active:
        return {"verdict": "UNKNOWN_FAIL_CLOSED", "reason": "UNFINISHED_LIFECYCLE"}
    # Permission is narrow: an observed exception kind is never exempted globally.
    unexpected = [o for o in observations if tuple(o) not in expected]
    return {"verdict": "REJECT_UNEXPECTED_EVENT" if unexpected else "CLASSIFIED",
            "unexpected_events": unexpected, "lifecycles": lifecycles,
            "observations": observations}


def main(output, verified_version, expected_sequences):
    assert platform.python_implementation() == "CPython"
    version = sys.version
    mon = sys.monitoring
    bits = {name: getattr(mon.events, name) for name in EVENTS}
    tool = 4
    assert mon.get_tool(tool) is None and mon.get_events(tool) == 0
    mon.use_tool_id(tool, "hepta-hmm-offline-event-diagnostic")
    raw, current, registered, seen = [], ["setup"], {}, {}
    def callback(tag):
        def observe(code, offset, *values):
            if code not in TARGETS:
                return
            frame = sys._getframe(1)
            value = values[0] if values else None
            # Exception text may contain application data; this fixture stores only class and object identity.
            raw.append({"case": current[0], "name": TARGETS[code], "event": tag,
                        "offset": offset, "frame_id": id(frame), "frame_matches_code": frame.f_code is code,
                        "kind": "generator" if code.co_flags & MASK else "ordinary",
                        "has_value_argument": bool(values), "value_type": type(value).__name__,
                        "exception_instance": id(value) if isinstance(value, BaseException) else None})
        return observe
    try:
        for name, bit in bits.items():
            previous = mon.register_callback(tool, bit, callback(name))
            registered[bit] = previous
            assert previous is None
        mask = 0
        for bit in bits.values():
            mask |= bit
        mon.set_events(tool, mask)
        current[0] = "normal_value"; seen[current[0]] = return_value()
        current[0] = "normal_none"; seen[current[0]] = return_none()
        current[0] = "handled"; seen[current[0]] = handled()
        current[0] = "parent_handles"; seen[current[0]] = parent_handles()
        current[0] = "unhandled"
        try:
            raising_leaf()
        except ValueError:
            seen[current[0]] = "outer_caught"
        current[0] = "reraise"
        try:
            bare_reraise()
        except ValueError:
            seen[current[0]] = "outer_caught"
        current[0] = "generator_close"
        gen = yields(); assert next(gen) == 7; gen.close(); seen[current[0]] = "closed"
        current[0] = "generator_exhaust"; seen[current[0]] = list(yields())
    finally:
        mon.set_events(tool, 0)
        for bit, previous in registered.items():
            mon.register_callback(tool, bit, previous)
        mon.free_tool_id(tool)
    # Predeclared classes per fixture and source function, never inferred from the observed rows.
    allow = set()
    for case, fn, typ in (("handled", "handled", "ValueError"),
                          ("parent_handles", "raising_leaf", "ValueError"),
                          ("parent_handles", "parent_handles", "ValueError"),
                          ("unhandled", "raising_leaf", "ValueError"),
                          ("reraise", "raising_leaf", "ValueError"),
                          ("reraise", "bare_reraise", "ValueError"),
                          ("generator_close", "yields", "GeneratorExit"),
                          ("generator_exhaust", "yields", "StopIteration")):
        for event in ("RAISE", "RERAISE", "EXCEPTION_HANDLED", "STOP_ITERATION", "PY_THROW", "PY_UNWIND"):
            allow.add((case, fn, event, typ))
    classified = classify(raw, allow, version, verified_version)
    empty_policy = classify(raw, set(), version, verified_version)
    unknown = classify(raw + [dict(raw[-1], event="UNSPECIFIED")], allow, version, verified_version)
    wrong = classify(raw, allow, version, "different interpreter")
    sequences = {}
    for row in raw:
        key = row["case"] + "/" + row["name"]
        sequences.setdefault(key, []).append([row["event"], row["value_type"]])
    mismatches = sorted(key for key in sequences.keys() | expected_sequences.keys()
                        if sequences.get(key) != expected_sequences.get(key))
    result = {"observed_sequences": sequences, "unmatched_sequences": mismatches,
              "schema": "hepta.formal-runtime-monitoring-diagnostic.v1", "python": version,
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "model_calls": 0, "rng_calls": 0, "cloud_calls": 0, "raw_events": raw,
              "outcomes": seen, "classified": classified, "empty_policy_verdict": empty_policy["verdict"],
              "unknown_event_verdict": unknown, "unverified_version_verdict": wrong,
              "passed": False}
    path = Path(output)
    try:
        assert classified["verdict"] == "CLASSIFIED", classified
        assert not mismatches, ("UNEXPLAINED_EVENT_SEQUENCE", mismatches)
        assert empty_policy["verdict"] == "REJECT_UNEXPECTED_EVENT"
        assert unknown["verdict"] == wrong["verdict"] == "UNKNOWN_FAIL_CLOSED"
        lives = {(v["case"], v["name"]): v for v in classified["lifecycles"]}
        for case, fn in (("normal_value","return_value"),("normal_none","return_none"),
                         ("handled","handled"),("parent_handles","parent_handles")):
            assert lives[(case, fn)]["terminal"] == "PY_RETURN"
        for case, fn in (("parent_handles","raising_leaf"),("unhandled","raising_leaf"),
                         ("reraise","raising_leaf"),("reraise","bare_reraise")):
            assert lives[(case, fn)]["terminal"] == "PY_UNWIND"
        assert any(v["event"] == "EXCEPTION_HANDLED" and v["name"] == "handled" for v in raw)
        leaf_ids = {v["exception_instance"] for v in raw if v["case"] == "parent_handles" and v["name"] == "raising_leaf" and v["event"] == "PY_UNWIND"}
        outer_ids = {v["exception_instance"] for v in raw if v["case"] == "parent_handles" and v["name"] == "parent_handles" and v["event"] == "EXCEPTION_HANDLED"}
        assert leaf_ids & outer_ids and None not in leaf_ids
        assert lives[("generator_close", "yields")]["yields"] == 1
        assert lives[("generator_exhaust", "yields")]["yields"] == 2
        assert lives[("generator_exhaust", "yields")]["terminal"] == "PY_RETURN"
        assert seen["normal_none"] is None and seen["normal_value"] == seen["handled"] == 42
        result["passed"] = True
    finally:
        with path.open("x") as stream:
            json.dump(result, stream, indent=2); stream.write("\n")
    print(json.dumps({"passed": result["passed"], "python": version, "raw_event_count": len(raw),
                      "verdict": classified["verdict"], "result_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}))



