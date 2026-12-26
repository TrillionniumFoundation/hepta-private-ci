"""Ten fixed storage-only groups; no graph, target, optimizer, or model import."""
import hashlib
import io
import json
import os
from pathlib import Path
import numpy as np
from fg_retention import Store, encoded, write_complete
from fg_return_pack import MAGIC, PackWriter, compact, content_key, read_record, scan_pack
from fg_return_reader import read_capture, check_npy

def npy(value):
    stream = io.BytesIO()
    np.save(stream, value, allow_pickle=False)
    return stream.getvalue()

def qualify(output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    store = Store(output / "typed", seconds=20.0, raw_cap=4 << 20)
    rows = []
    def before(name):
        write_complete(output / (name + ".before.json"), encoded({"case": name}))
    def after(name, detail, passed):
        row = {"case": name, "detail": detail, "passed": bool(passed)}
        write_complete(output / (name + ".returned.json"), encoded(row))
        rows.append(row)
        if not passed:
            raise AssertionError("Storage qualification failed: " + name)
    def expect_reject(function):
        try:
            function()
        except (ValueError, OSError, FileNotFoundError) as error:
            return {"rejected": True, "type": type(error).__name__, "error": str(error)}
        return {"rejected": False}

    before("01_exact_words")
    words = np.array([0.0, -0.0, float("inf"), -float("inf"), float("nan")], dtype="<f8")
    store.capture("words", {"array": words, "scalar": np.float64(-0.0), "python": -0.0})
    result = read_capture(store.root, "words")
    expected = npy(words)
    after("01_exact_words", {"value": result["value"], "expected_sha": hashlib.sha256(expected).hexdigest()},
          list(result["array_bytes"].values()) == [expected])

    before("02_alias_cycle")
    shared = np.array([1, 2, 3], dtype="<i8")
    cycle = [shared, shared, shared.copy()]
    cycle.append(cycle)
    store.capture("cycle", cycle)
    result = read_capture(store.root, "cycle")
    items = result["value"]["list"]
    after("02_alias_cycle", {"value": result["value"], "manifest": result["manifest"]},
          items[0]["object_id"] == 1 and items[1] == {"object_ref": 1}
          and items[2]["object_id"] == 2 and items[3] == {"object_ref": 0}
          and result["manifest"]["array_objects"] == 2
          and result["manifest"]["unique_array_contents"] == 1)

    before("03_mutation")
    mutable = np.array([11.0, 12.0], dtype="<f8")
    first = npy(mutable)
    store.capture("before_mutation", mutable)
    mutable[0] = 99.0
    second = npy(mutable)
    store.capture("after_mutation", mutable)
    old, new = read_capture(store.root, "before_mutation"), read_capture(store.root, "after_mutation")
    after("03_mutation", {"before_sha": hashlib.sha256(first).hexdigest(), "after_sha": hashlib.sha256(second).hexdigest()},
          first != second and list(old["array_bytes"].values()) == [first]
          and list(new["array_bytes"].values()) == [second])

    before("04_content_reuse")
    store.capture("equal_again", mutable.copy())
    result = read_capture(store.root, "equal_again")
    after("04_content_reuse", result["manifest"], result["manifest"]["new_content_records"] == 0
          and result["manifest"]["pack"]["bytes"] == len(MAGIC)
          and list(result["array_bytes"].values()) == [second])

    before("05_noncontiguous")
    view = np.arange(24, dtype="<f8").reshape(4, 6)[:, ::2]
    store.capture("noncontiguous", view)
    result = read_capture(store.root, "noncontiguous")
    after("05_noncontiguous", {"shape": list(view.shape), "c_contiguous": bool(view.flags.c_contiguous)},
          not view.flags.c_contiguous and list(result["array_bytes"].values()) == [npy(view)])

    before("06_short_writes")
    writer = PackWriter(output / "short.pack")
    calls = []
    def short(fd, value):
        calls.append(len(value))
        return os.write(fd, value[:3])
    writer._write = short
    raw = compact({"example": [1, 2, 3]})
    key = writer.append("node", raw)
    receipt = writer.finish()
    locators = scan_pack(writer.path, receipt)
    after("06_short_writes", {"write_calls": len(calls), "receipt": receipt},
          len(calls) > 1 and read_record(locators[key], key) == raw)

    before("07_zero_write")
    writer = PackWriter(output / "zero.pack")
    writer._write = lambda fd, value: 0
    writer.append("node", raw)
    refusal = expect_reject(writer.finish)
    after("07_zero_write", {**refusal, "prefix_bytes": writer.path.stat().st_size},
          refusal["rejected"] and writer.path.exists() and writer.path.stat().st_size == 0)

    before("08_partial_error")
    writer = PackWriter(output / "partial.pack")
    calls = []
    def partial(fd, value):
        calls.append(len(value))
        if len(calls) == 1:
            return os.write(fd, value[:7])
        raise OSError("Fixed pure injected write error")
    writer._write = partial
    writer.append("node", raw)
    refusal = expect_reject(writer.finish)
    prefix = writer.path.read_bytes()
    after("08_partial_error", {**refusal, "prefix_hex": prefix.hex(), "write_calls": len(calls)},
          refusal["rejected"] and prefix == MAGIC[:7] and len(calls) == 2)

    before("09_corruption_bounds")
    original = (output / "short.pack").read_bytes()
    truncated = original[:-1]
    write_complete(output / "truncated.pack", truncated)
    truncation = expect_reject(lambda: scan_pack(output / "truncated.pack",
        {"bytes": len(truncated), "sha256": hashlib.sha256(truncated).hexdigest(), "records": 1}))
    changed = original[:-1] + bytes([original[-1] ^ 1])
    write_complete(output / "changed.pack", changed)
    corruption = expect_reject(lambda: scan_pack(output / "changed.pack", receipt))
    after("09_corruption_bounds", {"truncation": truncation, "corruption": corruption},
          truncation["rejected"] and corruption["rejected"])

    before("10_reference_header_bounds")
    directory = output / "bad_graph" / "dangling"
    directory.mkdir(parents=True)
    intent = compact({"capture_sequence": 1, "name": "dangling", "computation_returned": None})
    write_complete(directory / "RETURNED.json", intent)
    writer = PackWriter(directory / "PAYLOAD.pack")
    graph_key = writer.append("graph", compact({"root": {"object_ref": 1}, "nodes": []}))
    pack = writer.finish()
    record = {"schema": "hepta.full-graph.return.v3", "name": "dangling", "capture_sequence": 1,
              "graph": graph_key, "pack": {"path": "PAYLOAD.pack", **pack}, "new_content_records": 1,
              "previous_return_sha256": None, "returned_intent_sha256": hashlib.sha256(intent).hexdigest()}
    write_complete(directory / "RETURN.json", compact(record))
    dangling = expect_reject(lambda: read_capture(output / "bad_graph", "dangling"))
    header = b"\x93NUMPY\x02\x00\xff\xff\xff\x7f"
    header_refusal = expect_reject(lambda: check_npy(header, {"shape": [], "dtype": "<f8", "bytes": len(header)}))
    after("10_reference_header_bounds", {"dangling": dangling, "header": header_refusal},
          dangling["rejected"] and header_refusal["rejected"])

    result = {"schema": "hepta.full885.retention-qualification.v3", "passed": True,
              "case_groups": len(rows), "cases": rows, "model_calls": 0, "physics_calls": 0,
              "optimizer_calls": 0, "old_array_reads": 0, "storage_format": 3}
    write_complete(output / "RESULT.json", encoded(result))
    return result
