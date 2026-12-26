"""Fixed stdlib-only return-retention fault qualification; no model or Torch."""
import argparse
import ast
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import struct
import sys
import traceback

sys.dont_write_bytecode = True
CASES = ("normal", "nonfinite", "shape", "dtype", "hook", "semantic", "v2",
         "head", "capture", "storage", "aggregate", "admission")
GOOD = struct.pack("<II", 0x3FA00000, 0x80000000)
EXPECTED = {
    "normal": (3, 3, 3, None), "nonfinite": (2, 2, 2, "ValueError"),
    "shape": (2, 2, 2, "ValueError"), "dtype": (2, 2, 2, "ValueError"),
    "hook": (2, 2, 2, "ValueError"), "semantic": (2, 2, 2, "ValueError"),
    "v2": (2, 2, 2, "RuntimeError"), "head": (2, 1, 1, "RuntimeError"),
    "capture": (2, 2, 1, "RuntimeError"), "storage": (2, 2, 1, "OSError"),
    "aggregate": (3, 3, 3, "RuntimeError"), "admission": (1, 1, 1, None)}


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def write(path, value):
    raw = value if type(value) is bytes else (
        json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as out:
        out.write(raw)
        out.flush()
        os.fsync(out.fileno())
    return pin(raw)


def files(root):
    out = {}
    for path in sorted(root.iterdir()):
        if path.is_file():
            raw = path.read_bytes()
            row = pin(raw)
            if path.suffix == ".raw":
                row["hex"] = raw.hex()
            elif path.suffix == ".json":
                try:
                    row["json"] = json.loads(raw)
                except ValueError as error:
                    row["parse_error"] = type(error).__name__
            out[path.name] = row
    return out


def value_for(name, index):
    raw, shape, dtype, hooks = GOOD, [1, 2], "torch.float32", 1
    if index == 1:
        if name == "nonfinite":
            raw = struct.pack("<II", 0x7FC12345, 0x80000000)
        elif name == "shape":
            shape, raw = [1, 3], GOOD + struct.pack("<f", 1.0)
        elif name == "dtype":
            dtype, raw = "torch.float64", struct.pack("<dd", 1.25, -0.0)
        elif name == "hook":
            hooks = 2
        elif name == "semantic":
            raw = struct.pack("<ff", 2.5, -0.0)
    return {"raw": raw, "metadata": {"shape": shape, "dtype": dtype,
            "device": "cpu", "layout": "torch.strided", "byteorder": "little",
            "base_hook_count": hooks}}


def run_case(module, output, name):
    case = output / name
    case.mkdir()
    write(case / "BEFORE_CASE.json", {"case": name, "expected": EXPECTED[name]})
    prefix = module.ReturnPrefix(case / "prefix", {"fixture": name}, max_calls=3)
    invoked = returned = captured = 0
    barriers = []
    raw_returns = {}
    error = None
    admission = []
    before_guard = after_guard = None
    original_put = prefix._put
    if name == "storage":
        def fail_metadata(filename, raw):
            if filename == "HEAD_0001.metadata.json":
                raise OSError("fixed metadata write injection")
            return original_put(filename, raw)
        prefix._put = fail_metadata
    try:
        for index in range(1 if name == "admission" else 3):
            def operation():
                nonlocal invoked, returned
                invoked += 1
                if name == "head" and index == 1:
                    raise RuntimeError("fixed head did not return")
                value = value_for(name, index)
                returned += 1
                raw_returns[index] = value["raw"].hex()
                return value
            def capture(value):
                nonlocal captured
                captured += 1
                if name == "capture" and index == 1:
                    raise RuntimeError("fixed capture failure after return")
                return value
            identity = {"fixture": name, "index": index,
                        "feature_slice": pin(struct.pack("<I", index))}
            value = prefix.call(index, identity, operation, capture)
            stem = "HEAD_" + format(index, "04d")
            saved = files(prefix.root)
            barriers.append({"index": index, "complete_before_validation":
                             stem + ".complete.json" in saved,
                             "raw_before_validation": saved.get(stem + ".raw"),
                             "metadata_before_validation": saved.get(stem + ".metadata.json")})
            metadata = value["metadata"]
            if metadata["shape"] != [1, 2]:
                raise ValueError("fixed shape validation")
            if metadata["dtype"] != "torch.float32":
                raise ValueError("fixed dtype validation")
            if not all(math.isfinite(x) for x in struct.unpack("<ff", value["raw"])):
                raise ValueError("fixed finite validation")
            if metadata["base_hook_count"] != 1:
                raise ValueError("fixed hook validation")
            if value["raw"] != GOOD:
                raise ValueError("fixed semantic validation")
            if name == "v2" and index == 1:
                raise RuntimeError("fixed post-head v2 failure")
        if name == "aggregate":
            raise RuntimeError("fixed final aggregation failure")
        if name == "admission":
            before_guard = files(prefix.root)
            for kind in ("duplicate_index", "existing_directory"):
                try:
                    if kind == "duplicate_index":
                        prefix.call(0, {}, operation, capture)
                    else:
                        module.ReturnPrefix(prefix.root, {"fixture": name}, max_calls=3)
                    admission.append({"kind": kind, "error": None})
                except BaseException as failure:
                    admission.append({"kind": kind, "error": type(failure).__name__})
            after_guard = files(prefix.root)
    except BaseException as failure:
        error = {"type": type(failure).__name__, "message": str(failure)}
    observation = {"case": name, "operator_calls": invoked, "operator_returns": returned,
                   "capture_calls": captured, "summary": prefix.summary(),
                   "exception": error, "raw_returns": raw_returns, "barriers": barriers,
                   "files": files(prefix.root), "admission": admission,
                   "before_guard": before_guard, "after_guard": after_guard}
    write(case / "AFTER_CASE_BEFORE_ASSERT.json", observation)
    calls, returns, complete, expected_error = EXPECTED[name]
    assert (invoked, returned, len(prefix.completed)) == (calls, returns, complete)
    assert (None if error is None else error["type"]) == expected_error
    assert prefix.summary()["operator_started"] == calls
    assert prefix.summary()["operator_returned"] == returns
    assert [b["index"] for b in barriers] == list(range(complete))
    saved = observation["files"]
    for index, barrier in enumerate(barriers):
        stem = "HEAD_" + format(index, "04d")
        assert barrier["complete_before_validation"]
        assert barrier["raw_before_validation"]["hex"] == raw_returns[index]
        metadata = barrier["metadata_before_validation"]["json"]
        assert metadata["tensor"] == value_for(name, index)["metadata"]
        intent = saved[stem + ".intent.json"]["json"]
        assert intent["input"] == {"fixture": name, "index": index,
                                  "feature_slice": pin(struct.pack("<I", index))}
        record = saved[stem + ".complete.json"]["json"]
        assert record["semantic_validation"] == "not_yet_performed"
        for key in ("run", "intent", "returned", "raw", "metadata"):
            ref = record[key]
            assert {k: saved[ref["name"]][k] for k in ("bytes", "sha256")} == {
                k: ref[k] for k in ("bytes", "sha256")}
    if name in ("head", "capture", "storage"):
        assert "HEAD_0001.complete.json" not in saved
        assert prefix.summary()["last_failure"]["error_recorded"]
    if name == "head":
        assert "HEAD_0001.returned.json" not in saved
    if name == "capture":
        assert saved["HEAD_0001.returned.json"]["json"]["operator_returned"]
        assert "HEAD_0001.raw" not in saved
    if name == "storage":
        assert saved["HEAD_0001.raw"]["hex"] == raw_returns[1]
        assert "HEAD_0001.metadata.json" not in saved
    if name == "admission":
        assert admission == [{"kind": "duplicate_index", "error": "ValueError"},
                             {"kind": "existing_directory", "error": "FileExistsError"}]
        assert before_guard == after_guard
    return {"case": name, "passed": True, "calls": calls, "returns": returns,
            "complete": complete, "observation": pin(
                (case / "AFTER_CASE_BEFORE_ASSERT.json").read_bytes())}


def source_checks(here, expected):
    raw = (here / "SOURCE_MANIFEST.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == expected
    manifest = json.loads(raw)
    for item in manifest["files"]:
        rel = Path(item["path"])
        assert not rel.is_absolute() and ".." not in rel.parts
        assert pin((here / rel).read_bytes()) == {k: item[k] for k in ("bytes", "sha256")}
    old = ast.parse((here / "original/SEMANTIC_HEAD.py").read_text())
    new = ast.parse((here / "SEMANTIC_HEAD.py").read_text())
    functions = lambda tree: {n.name: ast.dump(n, include_attributes=False)
                              for n in tree.body if isinstance(n, ast.FunctionDef)}
    a, b = functions(old), functions(new)
    assert set(a) == set(b) and a["evaluate"] != b["evaluate"]
    assert all(a[k] == b[k] for k in a if k != "evaluate")
    text = (here / "SEMANTIC_HEAD.py").read_text()
    assert text.count("prefix.call(index, input_identity, call_head, capture_return)") == 1
    assert text.index("prefix.call(index, input_identity, call_head, capture_return)") < text.index(
        'need(len(base_captures) == 1 and list(logits.shape) == [1, 2]')
    assert text.count("value = head(x)") == 1 and "logits = head(x)" not in text
    return {"manifest": pin(raw), "all_members_verified": len(manifest["files"]),
            "unchanged_original_top_level_functions": sorted(k for k in a if k != "evaluate"),
            "one_retained_call_before_original_validation": True,
            "Torch_capture_not_executed": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    assert sys.flags.isolated and sys.flags.no_site
    assert sys.implementation.name == "cpython" and sys.version.split()[0] == "3.14.4"
    assert not any(k in sys.modules for k in ("torch", "numpy"))
    os.umask(0o077)
    args.output.mkdir(mode=0o700, exist_ok=False)
    here = Path(__file__).resolve().parent
    records = []
    try:
        identity = source_checks(here, args.manifest)
        write(args.output / "ADMISSION.json", identity)
        spec = importlib.util.spec_from_file_location("frozen_return_retention", here / "RETURN_RETENTION.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for case in CASES:
            records.append(run_case(module, args.output, case))
        totals = {k: sum(r[k] for r in records) for k in ("calls", "returns", "complete")}
        observed = {"cases": records, "totals": totals,
                    "model_Torch_HIA_calls": 0, "legacy_replays": 0}
        write(args.output / "TOTALS_BEFORE_ASSERT.json", observed)
        assert totals == {"calls": 25, "returns": 24, "complete": 22}
        assert not any(k in sys.modules for k in ("torch", "numpy"))
        write(args.output / "RESULT.json", {"passed": True, "source": identity, **observed})
        return 0
    except BaseException as error:
        write(args.output / "FAILURE.json", {"type": type(error).__name__, "error": str(error),
              "traceback": traceback.format_exc(), "completed_cases": records,
              "model_Torch_HIA_calls": 0, "retry": False})
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
