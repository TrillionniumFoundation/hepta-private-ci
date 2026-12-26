"""Validate the complete original source-bound first-upload failure path.

This module is pure metadata validation. It has no provider or dispatch API.
An absent science event alone never establishes that science was not dispatched.
"""
import hashlib
import json
from pathlib import Path
import stage_phase_receipts as phases

PINS = {
    "hepta_colab.py": "0f6cd786bbe622fd3f45a9088cb5817cbaf098a6c19e296ebeebf31f65fb1417",
    "remote_runner.py": "33fbb94bd16a5c652ccae44cc5494966f8fa5744efa5c1e8702de7ad77e89778",
    "colab_private_protocol.py": "c0b0e80b5441697b507425872ba8c7ca3fc1e0751b1f682f13ffc44458a38aae",
    "stage_phase_receipts.py": "0d7a935f3ff89a6fdf796e14d2b2225ccca4a421115f283daf455528ed9504c4",
}

SOURCE_ABIS = {'private-inputs-phase-chunks-v1': {'hepta_colab.py': '0f6cd786bbe622fd3f45a9088cb5817cbaf098a6c19e296ebeebf31f65fb1417', 'remote_runner.py': '33fbb94bd16a5c652ccae44cc5494966f8fa5744efa5c1e8702de7ad77e89778', 'colab_private_protocol.py': 'c0b0e80b5441697b507425872ba8c7ca3fc1e0751b1f682f13ffc44458a38aae', 'stage_phase_receipts.py': '0d7a935f3ff89a6fdf796e14d2b2225ccca4a421115f283daf455528ed9504c4'}, 'public-ml-workfiles-v1': {'hepta_colab.py': '6bad4f2ecaaa054f663d412d3416d1da38ea00e47650a93f67bd2afe509b5dcb', 'remote_runner.py': '4a235a8f934b5d99792675aa5fa349372e33606aded45b1f21120e4856ec4015', 'colab_private_protocol.py': 'c0b0e80b5441697b507425872ba8c7ca3fc1e0751b1f682f13ffc44458a38aae', 'stage_phase_receipts.py': '0d7a935f3ff89a6fdf796e14d2b2225ccca4a421115f283daf455528ed9504c4'}, 'private-upload-diagnostics-v1': {'hepta_colab.py': 'ec12ada34cd268bc501ff94ebe28d8f49cc50bd624cdb7c723b14ce77447507d', 'remote_runner.py': 'e4d0b7b95735c95ee621e5ff6f69918199dd24bb688cc7f939734fe5efb1d34f', 'colab_private_protocol.py': 'c0b0e80b5441697b507425872ba8c7ca3fc1e0751b1f682f13ffc44458a38aae', 'stage_phase_receipts.py': '0d7a935f3ff89a6fdf796e14d2b2225ccca4a421115f283daf455528ed9504c4', 'stage_upload_diagnostics.py': '16a44081f282c8ce38eb0a68d7c1c86cc850fea8aab1a668954b4eab5ac4edb5'}}


# New exact source family; original families and failure rules retained.
SOURCE_ABIS['private-upload-chunk256-a467-v1'] = {'hepta_colab.py': 'e96e43c69eb6c0f414a02f5e331b3d1699a1fa5f38cf7fda69c4ded377640dd2', 'remote_runner.py': '0c29e8e34bcbb3d89f7f8b3d0f6705e1cdf734abaa054e04130ab20df1348d45', 'colab_private_protocol.py': 'c0b0e80b5441697b507425872ba8c7ca3fc1e0751b1f682f13ffc44458a38aae', 'stage_phase_receipts.py': '0d7a935f3ff89a6fdf796e14d2b2225ccca4a421115f283daf455528ed9504c4', 'stage_upload_diagnostics.py': '16a44081f282c8ce38eb0a68d7c1c86cc850fea8aab1a668954b4eab5ac4edb5'}


def pins_for(job):
    private = job.get("private_input")
    need(isinstance(private, dict), "STAGE_CONTINUATION_PRIVATE_JOB_REQUIRED")
    capture = private.get("phase_capture")
    contract = private.get("contract", {})
    for pins in SOURCE_ABIS.values():
        if (capture == {"schema": phases.SCHEMA,
                        "adapter_source_sha256": pins["hepta_colab.py"],
                        "sink_source_sha256": pins["stage_phase_receipts.py"]}
                and job.get("runner_sha256") == pins["remote_runner.py"]
                and isinstance(contract, dict)
                and contract.get("protocol_sha256") == pins["colab_private_protocol.py"]):
            return dict(pins)
    raise ContinuationError("STAGE_CONTINUATION_ORIGINAL_ABI_UNSUPPORTED")

PREFIX = (
    ("provider_open", "ENTER"), ("provider_open", "RETURN"),
    ("local_dispatch_claimed", "OBSERVED"),
    ("claim_absence_check", "ENTER"), ("claim_absence_check", "RETURN"),
    ("prepare_execute", "ENTER"), ("prepare_execute", "RETURN"),
    ("prepare_disconnect", "ENTER"), ("prepare_disconnect", "RETURN"),
    ("claim_verify", "ENTER"), ("claim_verify", "RETURN"),
    ("local_archive_verify", "ENTER"), ("local_archive_verify", "RETURN"),
    ("archive_upload", "ENTER"),
    ("upload_claim_verify", "ENTER"), ("upload_claim_verify", "RETURN"),
    ("archive_absence_check", "ENTER"), ("archive_absence_check", "RETURN"),
    ("archive_put", "ENTER"), ("archive_put", "RAISE"),
    ("archive_upload", "RAISE"),
    ("refresh_error_observed", "OBSERVED"),
    ("provider_disconnect", "ENTER"), ("provider_disconnect", "RETURN"),
)
SUFFIX = (("provider_open", "ENTER"), ("provider_open", "RETURN"),
          ("provider_disconnect", "ENTER"), ("provider_disconnect", "RETURN"))

# Retirement-only compatibility with the actually observed, fully closed
# failed provider construction. This does not grant continuation eligibility.
FAILED_OPEN_SUFFIX = (("provider_open", "ENTER"), ("provider_open", "RAISE"))


def _retirement_observation_tail(rows):
    position = 0
    while position < len(rows):
        normal = rows[position:position + len(SUFFIX)]
        if tuple((r["phase"], r["transition"]) for r in normal) == SUFFIX:
            position += len(SUFFIX)
            continue
        failed = rows[position:position + len(FAILED_OPEN_SUFFIX)]
        if (tuple((r["phase"], r["transition"]) for r in failed) == FAILED_OPEN_SUFFIX
                and failed[1]["details"] == {
                    "error": {"module": "__main__", "class": "IntegrityError"}}):
            position += len(FAILED_OPEN_SUFFIX)
            continue
        return False
    return True


class ContinuationError(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def need(ok, code):
    if not ok:
        raise ContinuationError(code)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def validate_failure(job, raw):
    """Original continuation predicate; its tail language is unchanged."""
    return _validate_failure(job, raw, retirement_only=False)


def validate_absence_failure(job, raw):
    """Retirement metadata only; never a continuation or execution gate."""
    from stage_cpu600_failure_v2 import is_selected, validate_failure as validate600
    private = job.get("private_input")
    if type(private) is dict and is_selected(private.get("contract")):
        return validate600(job, raw)
    return _validate_failure(job, raw, retirement_only=True)


def _validate_failure(job, raw, *, retirement_only):
    need(job.get("state") == "unknown" and type(job.get("submit_attempts")) is int
         and job["submit_attempts"] == 1 and not job.get("cancel_requested_at")
         and job.get("receipt") is None and job.get("manifest") is None,
         "STAGE_CONTINUATION_ORIGINAL_STATE")
    private = job.get("private_input")
    need(isinstance(private, dict), "STAGE_CONTINUATION_PRIVATE_JOB_REQUIRED")
    capture = private.get("phase_capture")
    pins_for(job)  # exact whole-family match; no mixed pins
    try:
        binding = phases._binding(job, capture)
        rows = phases.decode_prefix(raw, binding)
    except (ValueError, KeyError, TypeError):
        raise ContinuationError("STAGE_CONTINUATION_PHASE_CHAIN_INVALID") from None
    steps = tuple((row["phase"], row["transition"]) for row in rows)
    need(steps[:len(PREFIX)] == PREFIX, "STAGE_CONTINUATION_FAILURE_PATH_NOT_PROVEN")
    tail = steps[len(PREFIX):]
    ordinary_tail = len(tail) % len(SUFFIX) == 0 and all(
        tail[i:i+len(SUFFIX)] == SUFFIX for i in range(0, len(tail), len(SUFFIX)))
    tail_admitted = (_retirement_observation_tail(rows[len(PREFIX):])
                     if retirement_only else ordinary_tail)
    need(tail_admitted, "STAGE_CONTINUATION_POST_FAILURE_EFFECT_UNKNOWN")
    need(rows[19]["details"] == rows[20]["details"], "STAGE_CONTINUATION_NESTED_EXCEPTION_MISMATCH")
    entered = {r["record_sha256"] for r in rows if r["transition"] == "ENTER"}
    finished = {r["enter_sha256"] for r in rows if r["transition"] in ("RETURN", "RAISE")}
    need(entered == finished, "STAGE_CONTINUATION_PHASE_CALL_UNCLOSED")
    return {"schema": "hepta-colab-source-bound-pre-science-failure-v1", "binding": binding,
            "phase_bytes": len(raw), "phase_sha256": digest(raw), "phase_records": len(rows),
            "last_record_sha256": rows[-1]["record_sha256"], "failure_phase": "first_archive_put",
            "failure": rows[19]["details"],
            "scientific_wrapper_not_reached_by_original_invocation": True,
            "partial_upload_absence_inferred": False}


def original_worker_ended(job, proc_root=Path("/proc")):
    pid, ticks = job.get("worker_pid"), job.get("worker_start_ticks")
    need(type(pid) is int and pid > 0 and isinstance(ticks, str) and ticks.isdigit(),
         "STAGE_CONTINUATION_ORIGINAL_WORKER_IDENTITY_MISSING")
    try:
        raw = (Path(proc_root) / str(pid) / "stat").read_bytes()
    except FileNotFoundError:
        return {"original_pid": pid, "original_start_ticks": ticks, "observation": "PID_ABSENT_THIS_READ"}
    need(len(raw) < 8192 and b")" in raw, "STAGE_CONTINUATION_WORKER_OBSERVATION_INVALID")
    fields = raw.rsplit(b")", 1)[1].split()
    need(len(fields) > 19 and fields[19].isdigit(), "STAGE_CONTINUATION_WORKER_OBSERVATION_INVALID")
    need(fields[19].decode() != ticks, "STAGE_CONTINUATION_ORIGINAL_WORKER_STILL_PRESENT")
    return {"original_pid": pid, "original_start_ticks": ticks,
            "observation": "PID_REUSED_DIFFERENT_START_TICKS"}


def absence_pins_for(job):
    """Retirement-only selection; continuation pins_for remains unchanged."""
    from stage_cpu600_failure_v2 import is_selected, pins_for_job
    private = job.get("private_input")
    if type(private) is dict and is_selected(private.get("contract")):
        return pins_for_job(job)
    return pins_for(job)
