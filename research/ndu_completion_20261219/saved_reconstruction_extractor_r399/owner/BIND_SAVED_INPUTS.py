"""Copy only the twenty explicitly supplied saved inputs into a fresh private root.

No Tensor package, optimizer, model, original owner, or provider is imported. The
caller freezes this request only after accepting the original training receipts.
"""
from pathlib import Path
import hashlib
import json
import os
import stat
import sys

MIB = 1024 * 1024
KINDS, SPLITS, PHASES = ("image", "speech"), ("validation", "test"), ("initial", "final")
PRIVATE = tuple(f"{phase}.context_ndu.{kind}.{split}.pt" for split in SPLITS
                for kind in KINDS for phase in ("HELDOUT_INPUT", "INITIAL", "FINAL"))
PUBLIC = ("RESULT.json", "SOURCE_BEFORE.json", "SOURCE_AFTER.json", "SOURCE_FREEZE.json") + tuple(
    f"EVALUATION.context_ndu.{phase}.{split}.json" for phase in PHASES for split in SPLITS)
MODULES = ("saved_tensor_io", "saved_reconstruction_words", "saved_tensor_codec", "saved_reconstruction_binding",
           "output_mixture_optimizer", "saved_output_point", "saved_reconstruction_pipeline")


def error_record(error):
    return dict(type=type(error).__name__, message=str(error)[:2048])


def snap(value):
    return {key: getattr(value, "st_" + key) for key in
            ("dev", "ino", "mode", "uid", "gid", "nlink", "size", "mtime_ns", "ctime_ns")}


def read(path, expected, row, keep=True):
    row.update(path=str(path), status="STARTED", bytes_read=0)
    pieces, descriptor, primary, digest = [], None, None, hashlib.sha256()
    try:
        if (type(expected) is not dict or set(expected) != {"bytes", "sha256"}
                or type(expected["bytes"]) is not int or not 0 <= expected["bytes"] <= 4 * MIB
                or type(expected["sha256"]) is not str or len(expected["sha256"]) != 64
                or any(c not in "0123456789abcdef" for c in expected["sha256"])):
            raise ValueError("exact bounded original pin")
        path = Path(path)
        if not path.is_absolute():
            raise ValueError("absolute original path")
        first = path.lstat()
        row["before"] = snap(first)
        if (not stat.S_ISREG(first.st_mode) or first.st_uid != os.getuid()
                or first.st_nlink != 1 or first.st_size > 4 * MIB):
            raise ValueError("owned single-link bounded regular original")
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        if snap(os.fstat(descriptor)) != row["before"]:
            raise ValueError("original changed before open")
        while True:
            part = os.read(descriptor, min(65536, 4 * MIB + 1 - row["bytes_read"]))
            if not part:
                break
            row["bytes_read"] += len(part)
            digest.update(part)
            if keep:
                pieces.append(part)
            if row["bytes_read"] > 4 * MIB:
                raise ValueError("original byte cap")
        row.update(observed=dict(bytes=row["bytes_read"], sha256=digest.hexdigest()),
                   after=snap(os.fstat(descriptor)), path_after=snap(path.lstat()))
        if (row["observed"] != expected or row["bytes_read"] != first.st_size
                or row["before"] != row["after"] or row["before"] != row["path_after"]):
            raise ValueError("complete original identity")
        row["status"] = "COMPLETE"
        return b"".join(pieces) if keep else None
    except BaseException as error:
        primary = error
        row.update(status="FAILED", first_error=error_record(error), prefix_sha256=digest.hexdigest())
        if keep:
            row["retained_prefix_hex"] = b"".join(pieces).hex()
        raise
    finally:
        if descriptor is not None:
            try:
                os.close(descriptor)
            except BaseException as error:
                row["close_error"] = error_record(error)
                if primary is None:
                    row.update(status="FAILED", first_error=error_record(error))
                    raise
                primary.add_note("original close: " + str(error)[:512])


def put(path, raw, row):
    row.update(path=str(path), status="STARTED", bytes_written=0)
    descriptor, parent, primary = None, None, None
    try:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        while row["bytes_written"] < len(raw):
            count = os.write(descriptor, raw[row["bytes_written"]:])
            if count <= 0:
                raise OSError("copy nonprogressing write")
            row["bytes_written"] += count
        os.fsync(descriptor)
        row["file_fsync_completed"] = True
        parent = os.open(Path(path).parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        os.fsync(parent)
        row["directory_fsync_completed"] = True
    except BaseException as error:
        primary = error
        row.update(status="FAILED", first_error=error_record(error))
    finally:
        for descriptor in (parent, descriptor):
            if descriptor is not None:
                try:
                    os.close(descriptor)
                except BaseException as error:
                    row.setdefault("secondary_errors", []).append(error_record(error))
                    if primary is None:
                        primary = error
                        row["first_error"] = error_record(error)
        if primary is not None:
            row["status"] = "FAILED"
            raise primary
    row.update(status="COMPLETE", sha256=hashlib.sha256(raw).hexdigest())
    return dict(bytes=len(raw), sha256=row["sha256"])


def encode(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode() + b"\n"
    if len(raw) > 16 * MIB:
        raise ValueError("binder report cap")
    return raw


def bind(request_path, request_pin, report):
    if type(report) is not dict or report:
        raise ValueError("fresh binder report")
    report.update(schema="hepta.saved-output.bind.v1", status="STARTED", request={}, before={}, after={},
                  copied={}, source_before={}, source_after={}, current=None, first_error=None,
                  secondary_errors=[], completed_inputs=0, private_tensor_decodes=0, model_calls=0,
                  provider_calls=0, original_training_receipt_semantics_revalidated=False)
    root, source, primary, request, plan = None, None, None, None, []
    try:
        raw = read(request_path, request_pin, report["request"])
        request = json.loads(raw)
        if type(request) is not dict or set(request) != {"schema", "run_identity", "producer_identity", "originals",
                "source_root", "source_pins", "destination_root", "accepted_training_receipt"}:
            raise ValueError("exact saved-input binding request")
        if request["schema"] != "hepta.saved-output.bind-request.v1":
            raise ValueError("binding request schema")
        if type(request["originals"]) is not dict or set(request["originals"]) != set(PRIVATE + PUBLIC):
            raise ValueError("twelve saved Tensor and eight public originals")
        if type(request["source_pins"]) is not dict or set(request["source_pins"]) != {x + ".py" for x in MODULES}:
            raise ValueError("seven fixed extraction modules")
        for key in ("run_identity", "producer_identity"):
            if type(request[key]) is not str or not 1 <= len(request[key]) <= 128 or not request[key].isascii():
                raise ValueError("declared bounded binding identity")
        intended, source = Path(request["destination_root"]), Path(request["source_root"])
        if not intended.is_absolute() or not source.is_absolute():
            raise ValueError("absolute independent binding and source roots")
        free = os.statvfs(intended.parent)
        report["available_bytes"] = free.f_bavail * free.f_frsize
        if report["available_bytes"] < 128 * MIB:
            raise OSError("128 MiB copy and failure-evidence free floor")
        intended.mkdir(mode=0o700, exist_ok=False)
        root = intended
        for name, expected in request["source_pins"].items():
            row = {}
            report["source_before"][name] = row
            plan.append(("source_after", name, source / name, expected))
            read(source / name, expected, row, False)
        receipt = request["accepted_training_receipt"]
        report["accepted_training_receipt"] = {}
        plan.append(("after", "accepted_training_receipt", receipt["path"], receipt["pin"]))
        read(receipt["path"], receipt["pin"], report["accepted_training_receipt"], False)
        bound = {}
        for name in PRIVATE + PUBLIC:
            report["current"] = name
            original = request["originals"][name]
            if type(original) is not dict or set(original) != {"path", "pin"}:
                raise ValueError("one explicit original path and pin")
            before, copy_row, reread = {}, {}, {}
            report["before"][name] = before
            report["copied"][name] = dict(write=copy_row, readback=reread)
            plan.append(("after", name, original["path"], original["pin"]))
            raw = read(original["path"], original["pin"], before)
            actual = put(root / name, raw, copy_row)
            if actual != original["pin"]:
                raise ValueError("copied bytes equal original pin")
            read(root / name, actual, reread, False)
            bound[name] = dict(path=str(root / name), pin=actual)
            report["completed_inputs"] += 1
        manifest = dict(schema="hepta.saved-reconstruction.execution-input.v1", run_identity=request["run_identity"],
                        producer_identity=request["producer_identity"], files=bound, sources=request["source_pins"])
        report["manifest_write"] = {}
        report["manifest_pin"] = put(root / "SAVED_OUTPUT_INPUT.json", encode(manifest), report["manifest_write"])
        report["manifest_path"] = str(root / "SAVED_OUTPUT_INPUT.json")
        report["current"] = None
    except BaseException as error:
        primary = error
        report["first_error"] = error_record(error)
    finally:
        for bucket, name, path, expected in plan:
            row = {}
            report[bucket][name] = row
            try:
                read(path, expected, row, False)
            except BaseException as error:
                report["secondary_errors"].append(dict(scope=name, **error_record(error)))
                if primary is None:
                    primary = error
                    report["first_error"] = error_record(error)
        report["request_after"] = {}
        try:
            read(request_path, request_pin, report["request_after"], False)
        except BaseException as error:
            report["secondary_errors"].append(dict(scope="request_after", **error_record(error)))
            if primary is None:
                primary = error
                report["first_error"] = error_record(error)
        report["status"] = "PASS" if primary is None and report["completed_inputs"] == 20 else "FAILED"
        if root is not None:
            retention = {}
            try:
                report_pin = put(root / "BIND_RESULT.json", encode(report), retention)
                report["retained_report_pin"] = report_pin
            except BaseException as error:
                report["status"] = "FAILED"
                report["secondary_errors"].append(dict(scope="BIND_RESULT_retention", **error_record(error)))
                report["retention_failure"] = retention
    if primary is not None:
        raise primary
    return report


if __name__ == "__main__":
    report = {}
    try:
        if len(sys.argv) != 4:
            raise ValueError("binder requires request path, bytes, SHA256")
        bind(sys.argv[1], dict(bytes=int(sys.argv[2]), sha256=sys.argv[3]), report)
    except BaseException as error:
        if not report.get("first_error"):
            report["first_error"] = error_record(error)
    print(json.dumps({key: report.get(key) for key in ("status", "first_error", "secondary_errors", "completed_inputs",
        "manifest_path", "manifest_pin", "retained_report_pin", "retention_failure")}, sort_keys=True, separators=(",", ":")))
    raise SystemExit(0 if report.get("status") == "PASS" and report.get("retained_report_pin") else 1)
