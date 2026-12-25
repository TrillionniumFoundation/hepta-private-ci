"""Ten fixed synthetic byte-return cases; no Torch, encoder or model imports."""
import json
from pathlib import Path
import struct
from head_return_retention import ReturnRetentionError, retain_then_validate
from wsp_retention_io import MAX_FILE_BYTES, new_directory, pin, write_json


def value(raw=None, **changes):
    result = {"raw": struct.pack("<2f", 1.0, -2.0) if raw is None else raw,
              "shape": [1, 2], "dtype": "fixture.float32", "device": "cpu"}
    result.update(changes)
    return result


def run(output, journal):
    rows = []
    names = ("valid", "nonfinite", "wrong_shape", "missing_capture", "duplicate_capture",
             "late_parameter_refusal", "serialization_failure", "oversized_return",
             "create_only_collision", "invalid_index")
    for name in names:
        journal("before_head_case", name=name)
        root = new_directory(Path(output) / name)
        actual, captured = value(), [value()]
        if name == "nonfinite":
            actual = value(struct.pack("<II", 0x7FC12345, 0xC0000000))
        if name == "wrong_shape":
            actual = value(struct.pack("<3f", 1., 2., 3.), shape=[1, 3])
        if name == "missing_capture":
            captured = []
        if name == "duplicate_capture":
            captured.append(value(struct.pack("<2f", 3., 4.)))
        if name == "serialization_failure":
            captured[0]["encode_error"] = True
        if name == "oversized_return":
            actual["declared_extent"] = MAX_FILE_BYTES + 1
        calls = {"describe": 0, "encode": 0, "validate": 0, "helper": 0}

        def describe(item):
            calls["describe"] += 1
            return {"shape": item["shape"], "dtype": item["dtype"], "device": item["device"],
                    "byte_length": item.get("declared_extent", len(item["raw"]))}

        def encode(item):
            calls["encode"] += 1
            if item.get("encode_error"):
                raise RuntimeError("fixed synthetic serialization failure")
            return item["raw"]

        def invoke(index):
            calls["helper"] += 1
            directory = root / "head_return_prefixes" / f"row_{index:03d}"

            def validate():
                calls["validate"] += 1
                retained = json.loads((directory / "RETAINED.json").read_bytes())
                if not retained["all_returned_bytes_retained"]:
                    raise AssertionError("Semantic validation ran before complete bounded retention")
                if (directory / "actual.words.bin").read_bytes() != actual["raw"]:
                    raise AssertionError("Returned words changed before validation")
                for i, item in enumerate(captured):
                    if (directory / f"captured_{i:02d}.words.bin").read_bytes() != item["raw"]:
                        raise AssertionError("Captured words were not retained before validation")
                if len(captured) != 1 or actual["shape"] != [1, 2] or name == "nonfinite":
                    raise ValueError("fixed synthetic semantic refusal")

            return retain_then_validate(root, index, actual, captured,
                {"fixture": name, "counts_at_return": {"head_returned": 1}},
                describe=describe, encode=encode, validate=validate)

        error = None
        try:
            invoke(72 if name == "invalid_index" else 0)
            if name == "late_parameter_refusal":
                invoke(1)
                write_json(root / "POST_HEAD_PARAMETER_REFUSAL.json", {
                    "fixture_only": True, "before": pin(b"old parameters"),
                    "after": pin(b"changed parameters"), "reason": "simulated late invariance failure"})
                raise ValueError("fixed synthetic late parameter refusal")
            if name == "create_only_collision":
                before = (root / "head_return_prefixes/row_000/actual.words.bin").read_bytes()
                invoke(0)
        except (ValueError, RuntimeError, FileExistsError) as caught:
            error = {"type": type(caught).__name__, "message": str(caught)}
        row = {"name": name, "calls": calls, "error": error,
               "files": sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file())}
        write_json(root / "OBSERVED.json", row)
        journal("head_case_returned_before_assertion", **row)
        if name == "valid":
            assert error is None and calls["validate"] == 1
        else:
            assert error is not None
        if name in ("nonfinite", "wrong_shape", "missing_capture", "duplicate_capture"):
            assert (root / "head_return_prefixes/row_000/VALIDATION_FAILED.json").is_file()
        if name == "nonfinite":
            assert (root / "head_return_prefixes/row_000/actual.words.bin").read_bytes() == struct.pack("<II", 0x7FC12345, 0xC0000000)
        if name == "late_parameter_refusal":
            assert all((root / f"head_return_prefixes/row_{i:03d}/VALIDATED.json").is_file() for i in (0, 1))
        if name in ("serialization_failure", "oversized_return"):
            assert error["type"] == ReturnRetentionError.__name__ and calls["validate"] == 0
            record = json.loads((root / "head_return_prefixes/row_000/RETAINED.json").read_bytes())
            assert not record["all_returned_bytes_retained"] and record["errors"]
        if name == "serialization_failure":
            assert (root / "head_return_prefixes/row_000/actual.words.bin").read_bytes() == actual["raw"]
        if name == "create_only_collision":
            assert error["type"] == "FileExistsError"
            assert (root / "head_return_prefixes/row_000/actual.words.bin").read_bytes() == before
        if name == "invalid_index":
            assert calls["describe"] == calls["encode"] == calls["validate"] == 0
            assert not (root / "head_return_prefixes").exists()
        rows.append(row)
    return {"cases": rows, "model_calls": 0, "torch_imports": 0,
            "scope": "Synthetic byte callbacks and failure order only; no real tensor adapter execution"}
