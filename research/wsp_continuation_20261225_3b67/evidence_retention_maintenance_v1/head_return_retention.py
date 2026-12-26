"""Persist each returned head value before invoking semantic validation."""
from pathlib import Path
from wsp_retention_io import MAX_FILE_BYTES, error_record, new_directory, write_bytes, write_json

PROFILE = "hepta.act-head-return-retention.v1"
MAX_CAPTURED_RETURNS = 8


class ReturnRetentionError(RuntimeError):
    pass


def retain_then_validate(output, index, actual, captured, context, *, describe, encode, validate):
    if type(index) is not int or not 0 <= index < 72 or type(captured) is not list:
        raise ValueError("A fixed row index and captured-return list are required")
    parent = Path(output) / "head_return_prefixes"
    if not parent.exists():
        new_directory(parent)
    directory = new_directory(parent / f"row_{index:03d}")
    write_json(directory / "RETURNED.json", {
        "schema": PROFILE, "index": index, "status": "returned_before_validation",
        "captured_count": len(captured), "context": context,
        "file_limit_bytes": MAX_FILE_BYTES,
    })
    records, errors = [], []
    values = [("actual", actual)] + [
        (f"captured_{i:02d}", value) for i, value in enumerate(captured[:MAX_CAPTURED_RETURNS])]
    if len(captured) > MAX_CAPTURED_RETURNS:
        errors.append({"name": "captured", "reason": "capture_count_exceeds_declared_bound",
                       "total": len(captured), "retained_prefix": MAX_CAPTURED_RETURNS})
    for name, value in values:
        row = {"name": name, "serialized": False}
        try:
            metadata = describe(value)
            row["metadata"] = write_json(directory / (name + ".metadata.json"), metadata)
            extent = metadata.get("byte_length")
            if type(extent) is not int or not 0 <= extent <= MAX_FILE_BYTES:
                raise ValueError("Returned extent is unsupported or exceeds the evidence bound")
            raw = encode(value)
            if type(raw) is not bytes or len(raw) != extent:
                raise ValueError("Returned serialization differs from its declared extent")
            row["words"] = write_bytes(directory / (name + ".words.bin"), raw)
            row["serialized"] = True
        except Exception as error:
            row["error"] = error_record(error)
            errors.append({"name": name, **row["error"]})
            write_json(directory / (name + ".serialization_error.json"), row["error"])
        records.append(row)
    receipt = {"schema": PROFILE, "index": index, "records": records,
               "all_returned_bytes_retained": not errors, "errors": errors,
               "semantic_validation_started": False}
    write_json(directory / "RETAINED.json", receipt)
    if errors:
        raise ReturnRetentionError("Returned metadata/prefix retained; complete serialization failed")
    try:
        validate()
    except BaseException as error:
        write_json(directory / "VALIDATION_FAILED.json", error_record(error))
        raise
    write_json(directory / "VALIDATED.json", {"status": "passed"})
    return receipt
