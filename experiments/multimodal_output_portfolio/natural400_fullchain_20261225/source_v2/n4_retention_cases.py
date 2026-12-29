"""Eight fixed storage-only groups; no model, codec, QP or retained dataset."""
from dataclasses import dataclass
from fractions import Fraction as Q
import hashlib
import os
from pathlib import Path
import struct
import numpy as np
import n4_fraction
from n4_retention import Store, encoded, write_complete
from n4_return_pack import (
    MAGIC, FRAME, FILE, CAPTURE, MAX_META, FrameLog, compact, content_key, scan_log)
from n4_return_reader import read_capture, read_captures, read_events

CASE_NAMES=("typed_words_fraction_alias", "cross_capture_fresh_reuse",
            "fraction_canonical_refusals", "logical_failure_prefix",
            "frame_integrity_refusals", "short_writes_single_sync",
            "partial_write_and_fsync", "acknowledgement_and_cap")


@dataclass(frozen=True)
class MemoryFixture:
    mode: int
    raw: bytes
    values: tuple
    missing: tuple


def qualify(output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    rows = []
    def before(name):
        write_complete(output / (name + ".before.json"), encoded({"case": name}))
    def after(name, detail, passed):
        row = {"case": name, "detail": detail, "passed": bool(passed)}
        write_complete(output / (name + ".returned.json"), encoded(row))
        rows.append(row)
        if not passed:
            raise AssertionError("Aggregate storage qualification failed: " + name)
    def refusal(function):
        try:
            result = function()
        except (ValueError, TypeError, OSError, RuntimeError, FileNotFoundError) as error:
            return {"rejected": True, "type": type(error).__name__, "message": str(error)}
        return {"rejected": False, "returned_type": type(result).__name__}
    def sha(raw):
        return hashlib.sha256(raw).hexdigest()
    def fractions(value):
        found = []
        def walk(x):
            if type(x) is dict:
                if set(x) == n4_fraction.FIELDS:
                    found.append(n4_fraction.decode(x))
                for v in x.values(): walk(v)
            elif type(x) is list:
                for v in x: walk(v)
        walk(value)
        return found

    before(CASE_NAMES[0])
    raw = bytes(range(256)) * 257 + b"\x00\xff"
    words = struct.pack("<5Q", 0, 1 << 63, 0x7ff0000000000000,
                        0xfff0000000000000, 0x7ff8000000000001)
    shared = np.frombuffer(words, dtype="<f8").copy()
    cycle = []
    cycle.append(cycle)
    value = {"memory": MemoryFixture(0, raw, (1, 2), (1,)), "array": [shared, shared],
             "cycle": cycle, "empty": b"", "fraction": (Q(-3, 7), Q(0), Q((1 << 4096) - 1, 2)),
             "path_map": {((1, -1),): shared}}
    store = Store(output / "typed", seconds=60., raw_cap=8 << 20)
    store.event("fraction_event", {"exact": Q(-3, 7), "model_calls": 0})
    store.capture("first", value, completed_call={"id": 1, "role": "storage_only_return"})
    one = read_capture(store.root, "first")
    events = list(read_events(store.root))
    expected_bytes = {content_key("bytes", raw): raw, content_key("bytes", b""): b""}
    fields = {key: item for key, item in one["value"]["dict_items"]}
    array_items = fields["array"]["list"]
    alias_preserved = array_items[1] == {"object_ref": array_items[0]["object_id"]}
    cycle_preserved = fields["cycle"]["list"] == [{"object_ref": fields["cycle"]["object_id"]}]
    after(CASE_NAMES[0], {"manifest": one["manifest"], "value": one["value"],
        "array_sha256": {k: sha(v) for k, v in one["array_bytes"].items()},
        "byte_sha256": {k: sha(v) for k, v in one["byte_values"].items()},
        "events": events},
        one["byte_values"] == expected_bytes and len(one["array_bytes"]) == 1
        and next(iter(one["array_bytes"].values())).endswith(words)
        and fractions(one["value"]) == [Q(-3, 7), Q(0), Q((1 << 4096) - 1, 2)]
        and fractions(events) == [Q(-3, 7)] and alias_preserved and cycle_preserved)

    before(CASE_NAMES[1])
    store.capture("same", value, completed_call={"id": 2, "role": "storage_only_return"})
    shared[0] = 1.0
    store.capture("mutated_same_object", value, completed_call={"id": 3, "role": "storage_only_return"})
    many = list(read_captures(store.root, ("first", "same", "mutated_same_object")))
    after(CASE_NAMES[1], {"manifests": [item["manifest"] for _, item in many]},
        many[1][1]["manifest"]["new_content_records"] == 0
        and many[2][1]["manifest"]["new_content_records"] > 0
        and many[0][1]["array_bytes"] == many[1][1]["array_bytes"]
        and many[0][1]["array_bytes"] != many[2][1]["array_bytes"]
        and store.captures_retained == 3)
    store.close()

    before(CASE_NAMES[2])
    class FractionSubclass(Q):
        pass
    malformed = [
        {"fraction_numerator_decimal": "00", "fraction_denominator_decimal": "1"},
        {"fraction_numerator_decimal": "-0", "fraction_denominator_decimal": "1"},
        {"fraction_numerator_decimal": "+1", "fraction_denominator_decimal": "1"},
        {"fraction_numerator_decimal": "1", "fraction_denominator_decimal": "0"},
        {"fraction_numerator_decimal": "1", "fraction_denominator_decimal": "-1"},
        {"fraction_numerator_decimal": "1", "fraction_denominator_decimal": "01"},
        {"fraction_numerator_decimal": "0", "fraction_denominator_decimal": "2"},
        {"fraction_numerator_decimal": "2", "fraction_denominator_decimal": "4"},
        {"fraction_numerator_decimal": str(1 << 4096), "fraction_denominator_decimal": "1"},
        {"fraction_numerator_decimal": "1", "fraction_denominator_decimal": str(1 << 4096)},
        {"fraction_numerator_decimal": "1", "fraction_denominator_decimal": "2", "extra": 0}]
    bad = [refusal(lambda x=x: n4_fraction.decode(x)) for x in malformed]
    bad += [refusal(lambda x=x: n4_fraction.encode(x))
            for x in (True, 1, FractionSubclass(1, 2), Q(1 << 4096), Q(1, 1 << 4096))]
    after(CASE_NAMES[2], {"refusals": bad, "count": len(bad)}, all(x["rejected"] for x in bad))

    before(CASE_NAMES[3])
    logical = Store(output / "logical", seconds=60., raw_cap=2 << 20)
    returned = {"id": 4, "actual_function_returned": True}
    rejected = refusal(lambda: logical.capture("bad", [b"already written original", bytearray(b"unsupported")],
                                               completed_call=returned))
    observed = scan_log(logical.root / FILE, allow_failed=True)
    marker = (logical.root / "STORAGE_FAILURE.json").read_bytes()
    regular_rejected = refusal(lambda: read_capture(logical.root, "bad"))
    after(CASE_NAMES[3], {"error": rejected, "marker_hex": marker.hex(),
        "failed_frame": observed["captures"]["bad"], "regular_reader": regular_rejected,
        "retained_raw_keys": sorted(observed["records"])},
        rejected["type"] == "TypeError" and regular_rejected["rejected"]
        and logical.captures_retained == 0 and logical.capture_sequence == 1
        and observed["captures"]["bad"]["status"] == "failed"
        and content_key("bytes", b"already written original") in observed["records"])
    logical.close()

    def direct_capture(log, name, number, root, previous, raw_records=()):
        log.begin(CAPTURE, {"capture_sequence": number, "name": name,
            "computation_returned": {"role": "malformed_fixture"},
            "role": "actual_capture_begin_not_a_success_ack"})
        for kind, body in raw_records:
            log.append(kind, body)
        graph = log.append("graph", compact({"root": root, "nodes": []}))
        return log.finish({"schema": "hepta.natural400.return.v2", "status": "complete",
            "name": name, "capture_sequence": number, "graph": graph,
            "previous_return_sha256": previous, "reused_content_records": 0,
            "array_objects": 0, "unique_array_contents": 0})

    before(CASE_NAMES[4])
    good = (store.root / FILE).read_bytes()
    altered = {}
    altered["partial_tail"] = good + b"?"
    changed = bytearray(good); changed[len(MAGIC) + 8] = 99
    altered["unknown_frame_kind"] = bytes(changed)
    changed = bytearray(good); changed[len(MAGIC) + FRAME.size] ^= 1
    altered["begin_hash"] = bytes(changed)
    header = list(FRAME.unpack(good[len(MAGIC):len(MAGIC) + FRAME.size]))
    header[3] = MAX_META + 1
    altered["declared_length"] = good[:len(MAGIC)] + FRAME.pack(*header) + good[len(MAGIC)+FRAME.size:]
    header = list(FRAME.unpack(good[len(MAGIC):len(MAGIC) + FRAME.size]))
    header[-1] = b"x" * 32
    altered["previous_chain"] = good[:len(MAGIC)] + FRAME.pack(*header) + good[len(MAGIC)+FRAME.size:]
    checks = []
    for name, blob in altered.items():
        path = output / ("integrity_" + name); path.mkdir()
        write_complete(path / FILE, blob)
        checks.append({"name": name, **refusal(lambda p=path: read_capture(p, "first"))})
    for name, kind, length in (("byte_length", "bytes", 2), ("typed_kind", "npy", 1)):
        path = output / ("integrity_" + name); path.mkdir()
        log = FrameLog(path / FILE)
        key = content_key(kind, b"x")
        direct_capture(log, "one", 1, {"python_bytes": key, "length": length}, None, ((kind, b"x"),))
        log.close()
        checks.append({"name": name, **refusal(lambda p=path: read_capture(p, "one"))})
    path = output / "integrity_future_reference"; path.mkdir()
    log = FrameLog(path / FILE)
    key = content_key("bytes", b"future")
    _, first = direct_capture(log, "one", 1, {"python_bytes": key, "length": 6}, None)
    direct_capture(log, "two", 2, None, first["manifest_sha256"], (("bytes", b"future"),))
    log.close()
    checks.append({"name": "future_reference", **refusal(lambda: read_capture(path, "one"))})
    after(CASE_NAMES[4], {"refusals": checks, "count": len(checks)},
          all(row["rejected"] for row in checks))

    before(CASE_NAMES[5])
    short = Store(output / "short", seconds=60., raw_cap=2 << 20)
    calls, syncs = [], []
    def short_write(fd, value):
        calls.append(len(value))
        return os.write(fd, value[:1023])
    def counted_sync(fd):
        syncs.append("frame_sync")
        return os.fsync(fd)
    short.writer._write = short_write
    short.writer._sync = counted_sync
    short.capture("one", raw, completed_call={"id": 5, "role": "storage_only_return"})
    returned = read_capture(short.root, "one")
    after(CASE_NAMES[5], {"write_calls": len(calls), "sync_calls_after_header": len(syncs),
        "manifest": returned["manifest"], "acknowledged": short.captures_retained},
        len(calls) > 1 and len(syncs) == 1 and short.writer.sync_attempts == 1
        and short.writer.sync_returned == 1 and short.captures_retained == 1
        and returned["byte_values"][content_key("bytes", raw)] == raw)
    short.close()

    before(CASE_NAMES[6])
    partial = Store(output / "partial", seconds=60., raw_cap=2 << 20)
    write_calls = []
    def break_write(fd, value):
        write_calls.append(len(value))
        if len(write_calls) == 1:
            return os.write(fd, value[:7])
        raise OSError("Fixed frame write failure")
    partial.writer._write = break_write
    pe = refusal(lambda: partial.capture("one", raw, completed_call={"id": 6, "returned": True}))
    pr = (partial.root / FILE).read_bytes()
    pa = refusal(lambda: scan_log(partial.root / FILE))
    pc = refusal(partial.close)
    sync = Store(output / "fsync", seconds=60., raw_cap=2 << 20)
    def break_sync(fd):
        raise OSError("Fixed aggregate fsync failure")
    sync.writer._sync = break_sync
    se = refusal(lambda: sync.capture("one", b"returned value", completed_call={"id": 7, "returned": True}))
    sr = (sync.root / FILE).read_bytes()
    structural = scan_log(sync.root / FILE)
    normal = refusal(lambda: read_capture(sync.root, "one"))
    sc = refusal(sync.close)
    after(CASE_NAMES[6], {"partial_error": pe, "partial_scan": pa, "partial_close": pc,
        "partial_prefix_hex": pr.hex(), "write_calls": len(write_calls),
        "fsync_error": se, "fsync_close": sc, "reader_refusal": normal,
        "fsync_file_bytes": len(sr), "fsync_file_sha256": sha(sr),
        "structural_frame_status": structural["captures"]["one"]["status"],
        "sync_attempts": sync.writer.sync_attempts, "sync_returned": sync.writer.sync_returned,
        "retained_acknowledged": sync.captures_retained},
        pe.get("type") == "OSError" and pa["rejected"] and pc["rejected"]
        and pr == MAGIC + b"N4FRAME" and len(write_calls) == 2
        and se.get("type") == "OSError" and sc["rejected"] and normal["rejected"]
        and sync.writer.sync_attempts == 1 and sync.writer.sync_returned == 0
        and sync.captures_retained == 0)

    before(CASE_NAMES[7])
    cap = Store(output / "cap", seconds=60., raw_cap=64)
    acknowledged_by_caller = 0
    ce = refusal(lambda: cap.capture("one", b"already computed", completed_call={"id": 8, "returned": True}))
    kept = read_capture(cap.root, "one")
    gate = refusal(cap.gate)
    after(CASE_NAMES[7], {"capture_error": ce, "next_gate": gate,
        "capture_attempted": cap.capture_sequence, "store_retained": cap.captures_retained,
        "caller_acknowledged": acknowledged_by_caller, "manifest": kept["manifest"],
        "events": list(read_events(cap.root))},
        ce.get("type") == "RuntimeError" and gate["rejected"] and cap.capture_sequence == 1
        and cap.captures_retained == 1 and acknowledged_by_caller == 0
        and kept["byte_values"][content_key("bytes", b"already computed")] == b"already computed")
    cap.close()

    result = {"schema": "hepta.natural400.aggregate-retention-qualification.v2",
        "passed": True, "case_groups": len(CASE_NAMES), "case_names": list(CASE_NAMES), "cases": rows,
        "model_calls": 0, "codec_calls": 0, "qp_calls": 0, "old_array_reads": 0,
        "prior_storage_groups_replayed": 0, "only_new_storage_fixture_words": True,
        "structurally_complete_frame_is_not_an_outer_success_receipt": True}
    write_complete(output / "RESULT.json", encoded(result))
    return result
