"""Read-only runtime correlation; never an authorization or live-owner override."""
from collections.abc import Mapping

KEY = "HEPTA_RUNTIME_JOB_ID"
SCHEMA = "hia.isolated-shr.runtime-job.v1"

def _record(job_id):
    if type(job_id) is not str:
        raise TypeError("runtime job identity must be a string")
    parts = job_id.split("-")
    limits = (32, 8, 16)
    if (len(parts) != 3
            or any(not 1 <= len(part) <= bound
                   for part, bound in zip(parts, limits))
            or any(c not in "0123456789abcdef" for part in parts for c in part)):
        raise ValueError("runtime job identity does not match the pinned native ID format")
    return {"schema": SCHEMA, "environment_key": KEY, "job_id": job_id,
            "admitted_hepta_names": [KEY]}

def observe_job(environment):
    """Inspect names first; only the approved job ID value may be read."""
    if not isinstance(environment, Mapping):
        raise TypeError("an environment mapping is required")
    names = tuple(environment)
    if any(type(name) is not str for name in names):
        raise TypeError("environment names must be strings")
    forbidden = sorted(name for name in names
                       if name.startswith("HEPTA_") and name != KEY)
    if forbidden:
        raise ValueError("unapproved HEPTA environment names: " + repr(forbidden))
    if KEY not in names:
        raise ValueError("the original runtime job identity is required")
    return _record(environment[KEY])

def validate_record(record):
    if type(record) is not dict:
        raise TypeError("a retained runtime identity record is required")
    canonical = _record(record.get("job_id"))
    if record != canonical:
        raise ValueError("retained runtime identity fields differ")
    return canonical

def require_same_job(before, after):
    before = validate_record(before)
    after = validate_record(after)
    if before != after:
        raise ValueError("the original runtime job identity changed")
    return after
