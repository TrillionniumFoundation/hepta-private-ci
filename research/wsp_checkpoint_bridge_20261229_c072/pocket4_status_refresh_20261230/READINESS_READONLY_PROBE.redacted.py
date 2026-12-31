# Review-only path-redacted copy; not the bytes executed by the recorded job.
"""Read exactly one existing readiness status; no broker/service/model calls."""
import hashlib
import json
import os
from pathlib import Path
import stat
import time
from datetime import datetime, timezone

PATH = Path("<PRIVATE_PINNED_READINESS_STATUS_PATH>")
CAP = 131072
PERIOD = "61995fcedc2993d7ac33d2ed86c9613068c5a3ecd0d1c377e612639cd5a0958f"

def signature(s):
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns]

start = datetime.now(timezone.utc).isoformat()
fd = os.open(PATH, os.O_RDONLY | os.O_NOFOLLOW)
with os.fdopen(fd, "rb") as stream:
    before = os.fstat(stream.fileno())
    if not stat.S_ISREG(before.st_mode) or not 0 <= before.st_size <= CAP:
        raise ValueError("READINESS_FILE_BOUND")
    raw = stream.read(CAP + 1)
    after = os.fstat(stream.fileno())
if signature(before) != signature(after) or len(raw) != before.st_size:
    raise ValueError("READINESS_CHANGED_DURING_READ")
value = json.loads(raw)
if value.get("schema") != "heptatrader.quote-readiness-status.v1" or value.get("period_sha256") != PERIOD:
    raise ValueError("READINESS_IDENTITY")
names = ("schema", "period_sha256", "assessment_kind", "at_ms", "counts",
         "latest_quote_age_at_publish_ms", "latest_quote_age_ms", "latest_source_quote_ms",
         "published_at_ms", "source_asof_ms", "source_assessed_at_ms", "source_verified_at_ms",
         "source_revalidation_pending", "state", "usable", "unusable", "reasons",
         "cached_result_may_grant_ready", "trading_authority", "orders_sent",
         "automatic_trial_registration", "past_probe_labels_are_not_independent_efficacy_samples")
group = next(x.split(":", 2)[2] for x in Path("/proc/self/cgroup").read_text().splitlines() if x.startswith("0::"))
cgroup = Path("/sys/fs/cgroup") / group.lstrip("/")
resources = {n: (cgroup/n).read_text().strip() for n in ("memory.max", "memory.peak", "memory.events", "cpu.max")}
resources["nice"] = os.getpriority(os.PRIO_PROCESS, 0)
result = {
    "schema": "hepta.pocket4.single-readiness-file-readonly-snapshot.v1",
    "observed_begin_utc": start,
    "observed_end_utc": datetime.now(timezone.utc).isoformat(),
    "source": {n: value.get(n) for n in names},
    "file_identity": {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                      "version_fields": signature(before), "mode": stat.S_IMODE(before.st_mode),
                      "path_sha256": hashlib.sha256(os.fsencode(PATH)).hexdigest()},
    "same_open_descriptor_stable": True,
    "path_still_same_inode_at_postcheck": signature(PATH.stat()) == signature(before),
    "read_scope": {"existing_readiness_files": 1, "read_cap_bytes": CAP,
                   "ledger_scans": 0, "broker_calls": 0, "service_writes": 0,
                   "model_calls": 0, "training_steps": 0},
    "process_cgroup_observation": resources,
}
print(json.dumps(result, sort_keys=True, allow_nan=False))
