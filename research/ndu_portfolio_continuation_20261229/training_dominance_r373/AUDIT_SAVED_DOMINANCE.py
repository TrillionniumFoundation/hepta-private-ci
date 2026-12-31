"""Create-only saved JSON arithmetic audit. Never imports the scientific candidate."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import traceback

from saved_dominance_math import qualify_saved

INPUT_BYTES = 391831
INPUT_SHA256 = "d0ee406e8cf6815687c17364471b66a2acc812c700e134a5f590fa4dcb9dc080"
INPUT_BLOB = "04d40769c513e279ea3b4175e9b48ccda83dedda"
COMMIT = "31c70c29434b8b7a9a356b827a359b0cbcb4e429"
FILE_CAP = 4 * 1024 * 1024
TOTAL_CAP = 12 * 1024 * 1024
RECEIPT_RESERVE = 256 * 1024


def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def reject_constant(value):
    raise ValueError("nonfinite JSON token " + value)


def unique_object(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("duplicate JSON key " + key)
        out[key] = value
    return out


def parse(data):
    return json.loads(data, object_pairs_hook=unique_object,
                      parse_constant=reject_constant)


def encode(obj):
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode()


def error_record():
    kind, error, _ = sys.exc_info()
    return {"type": kind.__name__, "message": str(error),
            "traceback": traceback.format_exc()}


class Sink:
    def __init__(self, path):
        self.path = path
        self.total = 0
        self.seals = {}
        path.mkdir(exist_ok=False)

    def write(self, name, data, final=False):
        if Path(name).name != name:
            raise ValueError("flat output names required")
        reserve = 0 if final else RECEIPT_RESERVE
        if len(data) > (RECEIPT_RESERVE if final else FILE_CAP):
            raise ValueError("per-file or final-receipt cap")
        if self.total + len(data) > TOTAL_CAP - reserve:
            raise ValueError("total output cap")
        # Charge the attempted payload even if an I/O failure leaves partial bytes.
        self.total += len(data)
        target = self.path / name
        with target.open("xb") as out:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        if target.read_bytes() != data:
            raise OSError("full readback mismatch " + name)
        self.seals[name] = pin(data)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True, type=Path)
    ap.add_argument("--output", required=True, type=Path)
    args = ap.parse_args()
    root = Path(__file__).resolve().parent
    source_names = ("AUDIT_SAVED_DOMINANCE.py", "saved_dominance_math.py",
                    "AUDIT_PROTOCOL_ZH.md")
    before, after = {}, {}
    report = {"schema": "hepta.saved-training-dominance-audit.v1",
              "source_commit": COMMIT, "input_blob": INPUT_BLOB,
              "passed": False, "primary_error": None, "integrity_errors": [],
              "final_write_error": None, "original_model_runs_replayed": False}
    sink = None
    try:
        for name in source_names + ("SOURCE_FREEZE.json",):
            before[name] = pin((root / name).read_bytes())
        source_freeze = parse((root / "SOURCE_FREEZE.json").read_bytes())
        for name in source_names:
            if source_freeze["files"][name] != before[name]:
                raise ValueError("source freeze mismatch " + name)
        raw = args.input.read_bytes()
        before["RESULT.original.json"] = pin(raw)
        if before["RESULT.original.json"] != {"bytes": INPUT_BYTES, "sha256": INPUT_SHA256}:
            raise ValueError("pinned original RESULT mismatch")
        sink = Sink(args.output)
        evidence, rows = qualify_saved(parse(raw))
        report["evidence"] = evidence
        sink.write("ATOM_MAPPING.jsonl", b"".join(encode(row) for row in rows))
    except BaseException:
        report["primary_error"] = error_record()
    finally:
        for name, expected in before.items():
            target = args.input if name == "RESULT.original.json" else root / name
            try:
                actual = pin(target.read_bytes())
                after[name] = actual
                if actual != expected:
                    raise ValueError("before/after content changed " + name)
            except BaseException:
                report["integrity_errors"].append({"name": name, **error_record()})
        report["before"] = before
        report["after"] = after
        report["output_seals_before_receipt"] = {} if sink is None else sink.seals
        report["passed"] = (report["primary_error"] is None
                            and not report["integrity_errors"])
    try:
        if sink is None:
            raise OSError("output directory not successfully created")
        sink.write("RESULT.json", encode(report), final=True)
    except BaseException:
        report["final_write_error"] = error_record()
        report["passed"] = False
    status = {"passed": report["passed"], "primary_error": report["primary_error"],
              "integrity_errors": report["integrity_errors"],
              "final_write_error": report["final_write_error"],
              "checks": report.get("evidence", {}).get("checks"),
              "files": {} if sink is None else sink.seals}
    message = encode(status)
    if len(message) > RECEIPT_RESERVE:
        status = {"passed": False, "reason": "structured diagnostic size cap",
                  "primary_error_type": (report["primary_error"] or {}).get("type"),
                  "primary_error_message": str((report["primary_error"] or {}).get("message", ""))[:8192],
                  "integrity_error_count": len(report["integrity_errors"]),
                  "final_error_type": (report["final_write_error"] or {}).get("type"),
                  "final_error_message": str((report["final_write_error"] or {}).get("message", ""))[:8192]}
        message = encode(status)
    sys.stdout.buffer.write(message)
    sys.stdout.buffer.flush()
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
