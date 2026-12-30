"""Sixteen predeclared corruptions of an already produced actual native table.

This module does not invoke a native process or a neural model.  Raw mutations
and complete observations stay in its new private directory.  The caller owns
the outer qualification deadline and archives this directory as private.
"""
import hashlib
import json
import os
from pathlib import Path
import traceback


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def _identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def _write(path, raw):
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as handle:
        handle.write(raw); handle.flush(); os.fsync(handle.fileno())


def _snapshot(observe):
    value = observe()
    if (type(value) is not dict or type(value.get("runner_calls")) is not int
            or value["runner_calls"] < 0 or type(value.get("physical_meter")) is not dict):
        raise ValueError("observer must include runner_calls and physical_meter")
    raw = _canonical(value)
    if len(raw) > 1_048_576:
        raise ValueError("bounded pure-JSON observation required")
    # Decode a detached copy: subsequent mutation by observe's owner cannot
    # silently change the before observation used for the equality check.
    value = json.loads(raw)
    summary = dict(canonical_identity=_identity(raw), persisted_json_identity=_identity(raw+b"\n"),
                   runner_calls=value["runner_calls"],
                   physical_meter_identity=_identity(_canonical(value["physical_meter"])))
    return raw, summary


def _as_bytes(value):
    if type(value) is str:
        value = value.encode("ascii")
    if type(value) is not bytes or not 0 < len(value) <= 2_097_152:
        raise ValueError("bounded actual native table/input bytes required")
    return value


def _changed(raw, case):
    """Only mutate the already validated byte table; never manufacture a plan."""
    original = [line.split("\t") for line in raw.decode("ascii")[:-1].split("\n")]
    first = lambda tag: next(i for i, row in enumerate(original) if row[0] == tag)
    nodes = {node["id"]: node for node in case["nodes"]}
    states = [(i, row) for i, row in enumerate(original) if row[0] == "STATE"]
    nonroot = next(i for i, row in states if int(row[1]) != case["initial"])
    contradiction = next(i for i, row in states if int(row[1]) != case["initial"]
                         and float(row[6]) > -case["profile"][4])
    service = next(i for i, row in states if nodes[int(row[1])]["actions"])
    terminal = next(i for i, row in states
                    if nodes[int(row[1])]["layer"] == case["layers"]-1)

    def field(index, column, value):
        rows = [row[:] for row in original]; rows[index][column] = value
        return ("\n".join("\t".join(row) for row in rows)+"\n").encode("ascii")

    def removed(index):
        return ("\n".join("\t".join(row) for i, row in enumerate(original)
                          if i != index)+"\n").encode("ascii")

    def flip(word):
        return ("1" if word[0] == "0" else "0")+word[1:]

    for j, name in enumerate(("model", "state", "objective", "context"), 1):
        i = first("BIND")
        yield "bind_"+name, field(i, j, flip(original[i][j])), "input identity"
    i = first("INPUT")
    yield "input_sha", field(i, 1, flip(original[i][1])), "input identity"
    i = first("PROFILE")
    yield "profile_bits", field(i, 1, flip(original[i][1])), "profile identity"
    i = first("COUNTS")
    yield "counts", field(i, 2, str(int(original[i][2])+1)), "count identity"
    yield "missing_state", removed(nonroot), "output record mismatch: STATE"
    rows = [row[:] for row in original]
    rows[contradiction][4:6] = [format(-case["profile"][4], ".17e")]*2
    yield ("nonroot_contradiction",
           ("\n".join("\t".join(row) for row in rows)+"\n").encode("ascii"),
           "contradictory state intervals")
    count = len(nodes[int(original[service][1])]["actions"])
    yield "service_ordinal", field(service, 3, str(count)), "max-lower choice or optimal interval"
    i = first("TAIL")
    yield "missing_tail", removed(i), "output record mismatch: TAIL"
    yield "tail_remaining", field(i, 2, str(int(original[i][2])+1)), "tail identity"
    yield "terminal_tail", field(terminal, 3, "TAIL"), "terminal shape"
    yield "root_gate", field(first("ROOT"), 8, "0"), "root loss or precision flag"
    yield "authority", field(first("AUTHORITY"), 1, "ALLOW"), "authority"
    yield "missing_final_lf", raw[:-1], "output framing"


def qualify_mutants(raw, case, input_raw, directory, observe):
    """Reject all 16 malformed tables without any native/model/owner change.

    ``observe`` returns pure JSON with runner_calls:int, physical_meter:dict,
    and the caller's owner-ledger summary.  All keys participate in equality.
    This function accepts either exact ASCII strings or bytes from run A.
    It does not import or run a model, rebuild the graph, or re-solve it.
    """
    from four_modal_ndu_tail_calls4_v1.qualified_tail_codec import decode

    raw, input_raw = _as_bytes(raw), _as_bytes(input_raw)
    root = Path(directory); root.mkdir(mode=0o700, exist_ok=False)
    records, stage, current = [], "baseline", None
    initial, initial_summary = _snapshot(observe)
    _write(root/"OBSERVER_INITIAL.json", initial+b"\n")
    _write(root/"ACTUAL_SOURCE_IDENTITIES.json",
           _canonical(dict(output=_identity(raw), input=_identity(input_raw)))+b"\n")

    def emit(record):
        with os.fdopen(os.open(root/"REJECTIONS.partial.jsonl",
                os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600), "ab") as handle:
            handle.write(_canonical(record)+b"\n"); handle.flush(); os.fsync(handle.fileno())
        records.append(record)

    try:
        baseline = decode(raw, case, input_raw)
        after_baseline, _ = _snapshot(observe)
        if not baseline["precision"] or after_baseline != initial:
            raise AssertionError("actual baseline precision and unchanged observation required")
        stage = "mutants"
        for index, (name, mutation, expected) in enumerate(_changed(raw, case), 1):
            current = dict(index=index, name=name)
            if mutation == raw:
                raise AssertionError("mutant did not change the actual output")
            prefix = f"{index:02d}_{name}"
            # Preserve the exact malformed bytes before the decoder sees them.
            _write(root/(prefix+".tsv"), mutation)
            before, before_summary = _snapshot(observe)
            _write(root/(prefix+".before.json"), before+b"\n")
            caught = None
            try:
                decode(mutation, case, input_raw)
            except BaseException as exc:
                caught = exc
            try:
                after, after_summary = _snapshot(observe)
                _write(root/(prefix+".after.json"), after+b"\n")
            except BaseException:
                if caught is not None and not isinstance(caught, ValueError):
                    raise caught
                raise
            matched = isinstance(caught, ValueError) and expected in str(caught)
            record = dict(index=index, name=name, raw=_identity(mutation),
                input_sha256=hashlib.sha256(input_raw).hexdigest(),
                expected_guard=expected, rejected=isinstance(caught, ValueError),
                matched_guard=matched, error_type=None if caught is None else type(caught).__name__,
                error=None if caught is None else str(caught)[:512],
                before=before_summary, after=after_summary,
                observation_unchanged=before == after == initial,
                native_or_model_calls_added=0 if before == after else None,
                passed=matched and before == after == initial)
            try:
                emit(record)
            except BaseException:
                if caught is not None and not isinstance(caught, ValueError):
                    raise caught
                raise
            if caught is not None and not isinstance(caught, ValueError):
                raise caught
            if not record["passed"]:
                raise AssertionError("predeclared malformed native table qualification failed: "+name)
        stage = "completion"
        final, final_summary = _snapshot(observe)
        if len(records) != 16 or final != initial:
            raise AssertionError("sixteen rejects and unchanged final observation required")
        result = dict(schema="hepta.calls4-ndu-native-decoder-mutants.v1",
            records=records, passed=True, native_or_model_calls_added=0,
            source_output=_identity(raw), source_input=_identity(input_raw),
            baseline_precision=True, observation_before=initial_summary,
            observation_after=final_summary, private_raw_mutants=16)
        _write(root/"RESULT.json", _canonical(result)+b"\n")
        return result
    except BaseException as exc:
        failure = dict(schema="hepta.calls4-ndu-native-decoder-mutants-failure.v1",
            stage=stage, current=current, durable_records=len(records),
            records=records, error_type=type(exc).__name__, error=str(exc)[:1024],
            traceback=traceback.format_exc()[-4096:])
        try:
            observation, summary = _snapshot(observe)
            failure["observation"] = summary
            _write(root/"OBSERVER_FAILURE.json", observation+b"\n")
        except BaseException as context_error:
            failure["observation_error"] = type(context_error).__name__+": "+str(context_error)[:512]
        try:
            _write(root/"FAILED.json", _canonical(failure)+b"\n")
        except BaseException:
            pass
        raise
