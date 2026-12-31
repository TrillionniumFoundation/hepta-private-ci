"""Small synthetic fixtures and observed costs for new wrapper qualification."""
import dataclasses
import hashlib
import json
import os
import resource
import subprocess
import sys
import time
from fractions import Fraction as F
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from legacy_bindings import affine_exact as ex, ledger_model as model
from legacy_bindings import envelope_ledger as strict, binding_for_context_digest
from verified_handles import Arena
from handle_records import ArenaLimits, StateHandle, AdditionHandle, RemovalHandle

API_LOG, FIXTURE_LOG, CLI_LOG = [], [], []
COUNT = dict(api_attempted=0, api_completed=0, fixture_calls_attempted=0,
             fixture_calls_completed=0, expected_rejections=0,
             fixture_json_encodings=0, fixture_json_bytes=0)


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def raw(value):
    answer = model.canonical_json(value)
    COUNT["fixture_json_encodings"] += 1
    COUNT["fixture_json_bytes"] += len(answer)
    return answer


def api(fn, *args, trace_input=None, **kwargs):
    trace = {} if trace_input is None else trace_input
    row = dict(api=getattr(fn, "__qualname__", "call"), trace=trace,
               completed=False, error=None)
    API_LOG.append(row)
    COUNT["api_attempted"] += 1
    t0, c0 = time.monotonic(), time.process_time()
    try:
        answer = fn(*args, trace=trace, **kwargs)
        COUNT["api_completed"] += 1
        row["completed"] = True
        return answer
    except BaseException as error:
        row["error"] = dict(type=type(error).__name__, message=str(error))
        raise
    finally:
        row.update(wall_seconds=time.monotonic()-t0, cpu_seconds=time.process_time()-c0)


def fixture(fn, *args, **kwargs):
    trace = {}
    row = dict(api=fn.__name__, trace=trace, completed=False)
    FIXTURE_LOG.append(row)
    COUNT["fixture_calls_attempted"] += 1
    t0, c0 = time.monotonic(), time.process_time()
    try:
        answer = fn(*args, trace=trace, **kwargs)
        COUNT["fixture_calls_completed"] += 1
        row["completed"] = True
        return answer
    except BaseException as error:
        row["error"] = dict(type=type(error).__name__, message=str(error))
        raise
    finally:
        row.update(wall_seconds=time.monotonic()-t0, cpu_seconds=time.process_time()-c0)


def rejected(fn, kind=ex.Rejected, contains=None):
    try:
        fn()
    except kind as error:
        if contains is not None:
            check(contains in str(error), "unexpected rejection: " + str(error))
        COUNT["expected_rejections"] += 1
        return
    raise AssertionError("expected rejection absent")


def context(**overrides):
    values = dict(max_columns=2, max_batch_lines_per_column=8,
        max_union_lines_per_column=32, max_batch_segments_per_column=8,
        max_global_segments_per_column=16, max_additions=8, max_tombstones=8,
        max_fraction_bits=256, max_work_units=50000, max_state_bytes=65536,
        max_payload_bytes=32768, max_raw_bytes=65536, max_tag_bytes=64)
    values.update(overrides)
    ids = tuple(sorted((key, hashlib.sha256(("synthetic:"+key).encode()).hexdigest())
                       for key in model.IDENTITY_KEYS))
    return model.Context(ids, (4,), (F(0), F(1)), ex.Budget(**values))


def binding(c, limits=None):
    limits = ArenaLimits() if limits is None else limits
    return binding_for_context_digest(hashlib.sha256(raw(model.context_wire(c))).hexdigest(),
                                      dataclasses.asdict(limits))


def arena(c=None, limits=None):
    c = context() if c is None else c
    return api(Arena.open, raw(model.context_wire(c)), binding=binding(c, limits), limits=limits)


def batch(c, tag, height=1):
    return fixture(strict.prepare_batch, c, tag, "fixture",
                   ((ex.Line(F(height), F(0)),),))


def admit(a, message):
    return api(a.admit_message_json, raw(model.message_wire(message)))


def state_bytes(a, state):
    return api(a.export_state_json, state)


def no_rebuild(trace):
    check(trace["completed"] and not trace["registry_committed"], "no-op commit/status")
    check(trace["legacy_calls"] == [], "no-op invoked legacy")
    w = trace["wrapper_work"]
    for key in ("state_history_copy_attempted", "addition_mapping_copy_attempted",
                "state_index_record_attempted", "payload_identity_encoding_attempted",
                "state_byte_charge_proposed", "output_bytes_encoded"):
        check(w.get(key, 0) == 0, "no-op rebuilt or serialized: " + key)


def cli(request, out, name):
    """One owned CLI, no new process group; no CLI descendants exist in source."""
    inp, stdout, stderr = (out/(name+s) for s in (".input.json", ".stdout.json", ".stderr.txt"))
    inp.write_bytes(raw(request))
    row = dict(name=name, start_attempted=True, process_started=False,
               terminal_confirmed=False, timed_out=False, errors=[])
    CLI_LOG.append(row)
    t0 = time.monotonic()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    process = None
    try:
        with inp.open("rb") as src, stdout.open("wb") as dst, stderr.open("wb") as err:
            process = subprocess.Popen([sys.executable, "-I", "-B", str(BASE/"handle_cli.py")],
                stdin=src, stdout=dst, stderr=err, cwd=BASE)
            row["process_started"] = True
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                row["timed_out"] = True
    except BaseException as error:
        row["errors"].append(dict(stage="run", type=type(error).__name__, message=str(error)))
    finally:
        if process is not None and process.poll() is None:
            try:
                process.kill()
            except ProcessLookupError:
                pass
            except BaseException as error:
                row["errors"].append(dict(stage="kill", type=type(error).__name__, message=str(error)))
            try:
                process.wait(timeout=2)
            except BaseException as error:
                row["errors"].append(dict(stage="reap", type=type(error).__name__, message=str(error)))
        row["terminal_confirmed"] = process is not None and process.poll() is not None
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        observed = dict(user=after.ru_utime-before.ru_utime,
                        system=after.ru_stime-before.ru_stime)
        row.update(wall_seconds=time.monotonic()-t0, observed_reaped_cpu=observed,
            complete_cpu_seconds=sum(observed.values()) if row["terminal_confirmed"] else None,
            exit_code=process.returncode if process is not None else None)
    check(row["terminal_confirmed"] and not row["timed_out"] and not row["errors"],
          "CLI terminal/cost boundary failed")
    data = stdout.read_bytes()
    row.update(stdout_bytes=len(data), stdout_sha256=hashlib.sha256(data).hexdigest())
    reply = json.loads(data)
    row["result"] = reply
    return row["exit_code"], reply


def encode(value):
    if type(value) is F:
        return [str(value.numerator), str(value.denominator)]
    if dataclasses.is_dataclass(value):
        return encode(dataclasses.asdict(value))
    if type(value) is dict:
        return {str(k): encode(v) for k, v in value.items()}
    if type(value) in (list, tuple):
        return [encode(v) for v in value]
    return value
