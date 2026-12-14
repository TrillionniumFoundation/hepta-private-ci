"""Native owned-buffer parity qualification; consumes frozen byte cases only."""
from __future__ import annotations

import argparse
from collections import Counter
import ctypes
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import sys
import time


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class Native:
    """Every native argument/result/frame allocation is valid and disjoint."""

    def __init__(self, path: Path, symbol: str):
        self.library = ctypes.CDLL(str(path.resolve()))
        self.function = getattr(self.library, symbol)
        self.function.argtypes = [ctypes.POINTER(ctypes.c_uint64)] * 2
        self.function.restype = None

    def call(self, frame: bytes) -> tuple[int, bytes, dict]:
        guard = bytes(range(64))
        allocation = ctypes.create_string_buffer(guard + frame + guard)
        base = ctypes.addressof(allocation)
        pointer = base + len(guard)
        slots = (ctypes.c_uint64 * 2)(pointer, len(frame))
        result = (ctypes.c_uint64 * 2)(0xA5A5A5A5A5A5A5A5, 0x5A5A5A5A5A5A5A5A)
        self.function(slots, result)
        after = ctypes.string_at(pointer, len(frame))
        evidence = {
            "frame_sha256": sha(after),
            "left_guard_ok": ctypes.string_at(base, 64) == guard,
            "right_guard_ok": ctypes.string_at(pointer + len(frame), 64) == guard,
            "argument_slots_unchanged": list(slots) == [pointer, len(frame)],
        }
        # The ABI specifies only result[0]; result[1] is deliberately ignored.
        return int(result[0]), after, evidence


def load_module(path: Path):
    spec = importlib.util.spec_from_file_location("frozen_cell_head_corpus", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def run(args):
    root = Path(__file__).resolve().parent
    pins = json.loads((root / "SOURCE_MANIFEST.json").read_text())
    for name, expected in pins["files"].items():
        assert sha((root / name).read_bytes()) == expected, ("source changed", name)
    assert sha(args.corpus_module.read_bytes()) == pins["corpus_module_sha256"]
    corpus = load_module(args.corpus_module)
    manifest_bytes = (args.corpus / "MANIFEST.json").read_bytes()
    assert sha(manifest_bytes) == pins["corpus_manifest_sha256"]
    manifest = json.loads(manifest_bytes)
    assert len(args.freeze_commit) == 40 and all(c in "0123456789abcdef" for c in args.freeze_commit)
    receipt_bytes = args.build_receipt.read_bytes()
    receipt = json.loads(receipt_bytes)
    assert receipt["hia_compiler_sha256"] == pins["hia_compiler_sha256"]
    for name in ("cell_head.hepta", "reference.rs"):
        assert receipt["inputs"][name] == pins["files"][name], ("build input changed", name)
    for name, path in (("cell_head.so", args.hia_library), ("reference.so", args.rust_library)):
        built = receipt["outputs"][name]
        data = path.read_bytes()
        assert len(data) == built["bytes"] and sha(data) == built["sha256"], ("library changed", name)
    args.output.mkdir(parents=True, exist_ok=False)
    start = time.time_ns()
    native = {
        "hia": Native(args.hia_library, "cell_head_evaluate"),
        "rust": Native(args.rust_library, "cell_head_reference"),
    }
    counts, statuses, failures = Counter(), Counter(), []
    record_path = args.output / "CASES.jsonl"
    with record_path.open("w") as stream:
        for row in corpus.load_frozen_cases(args.corpus):
            frame = row.pop("frame")
            status, expected = corpus.oracle(frame)
            assert corpus.output_summary(status, expected) == row["expected"], row["name"]
            record = {key: row[key] for key in ("name", "family", "bytes", "input_sha256", "expected")}
            case_ok = True
            for label, implementation in native.items():
                actual_status, actual, evidence = implementation.call(frame)
                ok = actual_status == status and actual == expected and all(
                    evidence[key] for key in ("left_guard_ok", "right_guard_ok", "argument_slots_unchanged")
                )
                record[label] = {"status": actual_status, **evidence, "matches_oracle": ok}
                record[label]["abstain_word_hex"] = actual[48:56].hex() if len(actual) >= 56 else None
                record[label]["actual_score_bytes_hex"] = None
                if actual_status == 0 and len(frame) >= 64:
                    width = int.from_bytes(frame[8:16], "little")
                    actions = int.from_bytes(frame[16:24], "little")
                    rows = actions + 2
                    if 1 <= width <= 4096 and 1 <= actions <= 16:
                        offset = 64 + 8 * (width + rows * width + rows)
                        if len(actual) == offset + 8 * rows:
                            record[label]["actual_score_bytes_hex"] = actual[offset:].hex()
                if actual_status in (1, 2):
                    record[label]["frame_unchanged"] = actual == frame
                case_ok &= ok
                if not ok:
                    failures.append({"case": row["name"], "implementation": label})
                    (args.output / f"failure-{len(failures):03d}-{label}.bin").write_bytes(actual)
            record["passed"] = case_ok
            stream.write(json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n")
            stream.flush()
            counts[row["family"]] += 1
            statuses[str(status)] += 1
    report = {
        "scope": "local native numeric core only; not owner, digests, generation, learning or production admission",
        "freeze_commit": args.freeze_commit,
        "case_count": sum(counts.values()),
        "corpus_case_count": manifest["case_count"],
        "family_counts": dict(counts), "status_counts": dict(statuses),
        "all_passed": not failures and sum(counts.values()) == manifest["case_count"],
        "failures": failures,
        "case_records_sha256": sha(record_path.read_bytes()),
        "source_manifest_sha256": sha((root / "SOURCE_MANIFEST.json").read_bytes()),
        "build_receipt_sha256": sha(receipt_bytes),
        "corpus_manifest_sha256": sha(manifest_bytes),
        "hia_library_sha256": sha(args.hia_library.read_bytes()),
        "rust_library_sha256": sha(args.rust_library.read_bytes()),
        "python": sys.version, "platform": platform.platform(),
        "started_unix_ns": start, "finished_unix_ns": time.time_ns(),
        "timing_scope": "qualification wall time only; not a throughput benchmark",
        "abi_result_comparison": "first result word only; complete frame plus guards; second result word unspecified",
    }
    (args.output / "RESULTS.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["all_passed"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("corpus-module", "corpus", "hia-library", "rust-library", "build-receipt", "output"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--freeze-commit", required=True)
    raise SystemExit(run(parser.parse_args()))
