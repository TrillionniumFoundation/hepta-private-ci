"""A separate CPython tracing diagnostic; never imports or executes a Model."""
import dis
import hashlib
import inspect
import json
from pathlib import Path
import platform
import sys


def normal_value():
    return 42


def normal_none():
    return None


def handled_exception():
    try:
        next(iter(()))
    except StopIteration:
        pass
    return 42


def unhandled_exception():
    raise ValueError("deliberate diagnostic exception")


def two_yields():
    yield 7
    yield None
    return "done"


GENERATOR_FLAGS = inspect.CO_GENERATOR | inspect.CO_COROUTINE | inspect.CO_ASYNC_GENERATOR
FUNCTIONS = (normal_value, normal_none, handled_exception, unhandled_exception, two_yields)
CODES = {function.__code__: function.__name__ for function in FUNCTIONS}
OPCODES = {code: {item.offset: item.opname for item in dis.get_instructions(code, show_caches=True)} for code in CODES}
EVENTS = []
CURRENT = None


def primary_exit(code, opcode, exception_events):
    if code.co_flags & GENERATOR_FLAGS:
        return "EXCLUDED_GENERATOR_OR_COROUTINE"
    if opcode in ("RETURN_VALUE", "RETURN_CONST"):
        return "normal_return"
    if opcode is None:
        return "UNKNOWN_FAIL_CLOSED"
    # This limited diagnostic observes RAISE_VARARGS directly. Other shapes are not silently admitted.
    if opcode == "RAISE_VARARGS" and exception_events:
        return "exception_unwind"
    return "UNKNOWN_FAIL_CLOSED"


def trace(frame, event, value):
    if frame.f_code not in CODES:
        return None
    frame.f_trace_lines = False
    frame.f_trace_opcodes = False
    row = {"case": CURRENT, "frame": id(frame), "function": CODES[frame.f_code],
           "event": event, "offset": frame.f_lasti, "opcode": OPCODES[frame.f_code].get(frame.f_lasti),
           "generator_or_coroutine": bool(frame.f_code.co_flags & GENERATOR_FLAGS)}
    if event == "exception":
        row.update(exception_type=value[0].__name__, exception_message=str(value[1]))
    elif event == "return":
        row["value_repr"] = repr(value)
    EVENTS.append(row)
    return trace


def main():
    global CURRENT
    assert platform.python_implementation() == "CPython"
    outcomes = {}
    sys.settrace(trace)
    try:
        CURRENT = "normal_value"; outcomes[CURRENT] = repr(normal_value())
        CURRENT = "normal_none"; outcomes[CURRENT] = repr(normal_none())
        CURRENT = "handled_exception"; outcomes[CURRENT] = repr(handled_exception())
        CURRENT = "unhandled_exception"
        try:
            unhandled_exception()
        except ValueError as error:
            outcomes[CURRENT] = "caught by diagnostic caller: " + str(error)
        CURRENT = "generator_close"
        first = two_yields()
        assert next(first) == 7
        first.close()
        outcomes[CURRENT] = "yielded once, then explicitly closed"
        CURRENT = "generator_exhaust"
        second = two_yields()
        outcomes[CURRENT] = repr(list(second))
    finally:
        sys.settrace(None)
    summary = {}
    for case, outcome in outcomes.items():
        events = [row for row in EVENTS if row["case"] == case]
        exceptions = [row for row in events if row["event"] == "exception"]
        returns = [row for row in events if row["event"] == "return"]
        code = next(code for code, name in CODES.items() if name == events[0]["function"])
        # Replicate the frozen logger's per-call/resume reset only as an offline event calculation.
        seen_exception, legacy_returns = False, 0
        for row in events:
            if row["event"] == "call":
                seen_exception = False
            elif row["event"] == "exception":
                seen_exception = True
            elif row["event"] == "return":
                legacy_returns += int(not seen_exception)
        summary[case] = {"outcome": outcome, "call_or_resume_events": sum(row["event"] == "call" for row in events),
                         "exception_events": len(exceptions), "return_or_yield_events": len(returns),
                         "legacy_returned": legacy_returns,
                         "primary_classifier": primary_exit(code, returns[-1]["opcode"], exceptions),
                         "unique_frames": len({row["frame"] for row in events})}
    assert summary["normal_value"]["primary_classifier"] == "normal_return"
    assert summary["normal_none"]["primary_classifier"] == "normal_return"
    assert summary["handled_exception"]["legacy_returned"] == 0
    assert summary["handled_exception"]["primary_classifier"] == "normal_return"
    assert summary["unhandled_exception"]["primary_classifier"] == "exception_unwind"
    assert summary["generator_close"]["primary_classifier"] == "EXCLUDED_GENERATOR_OR_COROUTINE"
    assert summary["generator_exhaust"]["primary_classifier"] == "EXCLUDED_GENERATOR_OR_COROUTINE"
    assert primary_exit(normal_none.__code__, "UNRECOGNIZED_OPCODE", []) == "UNKNOWN_FAIL_CLOSED"
    record = {"schema": "hepta.python-trace-protocol-diagnostic.v1", "python": sys.version,
              "implementation": platform.python_implementation(), "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "model_imports": 0, "model_calls": 0, "data_rng_calls": 0, "optimizer_calls": 0,
              "cases": summary, "raw_events": EVENTS,
              "scope": "Separate local interpreter diagnostic. It establishes the general logger defect, not the cause of the original HMM failure. Original source, FAIL and thresholds remain unchanged. Opcode profile is observed on this exact CPython version; unknown forms fail closed."}
    Path(__file__).with_name("RESULT.json").write_text(json.dumps(record, indent=2)+"\n")
    print(json.dumps(record, indent=2))


if __name__ == "__main__":
    main()
