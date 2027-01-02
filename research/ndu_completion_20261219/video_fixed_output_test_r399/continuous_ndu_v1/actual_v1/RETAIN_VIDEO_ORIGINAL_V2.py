"""Preserve the first original exit and every available file without replay."""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import zipfile

base = Path("/home/agent/ndu-r399-root-v13")
execution = Path("/home/agent/ndu-video-continuous-282018-r399-v1")
outer = Path("/home/agent/ndu-r399-video-continuous-outer-v1")
sources = Path("/home/agent/ndu-r399-video-continuous-source-v1")
archive = base / "Video_Continuous_NDU_Original_v1_retained.zip"
status = {"schema": "hepta.original-process-exit.v1", "exit_code": int(sys.argv[1]),
          "execution_key": execution.name, "retry": False}
status_raw = (json.dumps(status, sort_keys=True) + "\n").encode()
assert (outer / "ORIGINAL_EXIT.json").read_bytes() == status_raw
paths = [(outer / name, "outer/" + name) for name in
         ("stdout.original.log", "stderr.original.log", "ORIGINAL_EXIT.json")]
for name in ("START.json", "RESULT.json", "FINISH.json", "FAILURE.json", "EXIT_FAILURE.json"):
    path = execution / name
    if path.exists():
        paths.append((path, "actual/" + name))
for name in ("RUN_OWNER.py", "video_quadratic_io.py", "video_quadratic_coefficients.py",
             "video_continuous_ndu_v2.py", "qualify_saved_video.py", "VIDEO_INPUTS.json",
             "RUN_FREEZE.json", "PREPARE_RESULT.json"):
    paths.append((sources / name, "frozen_source/" + name))
paths.extend([(base / "VIDEO_CONTINUOUS_ORIGINAL_EXECUTOR.json", "receipts/ORIGINAL_EXECUTOR.json"),
              (base / "RETAIN_VIDEO_ORIGINAL.py", "retention/RETAIN_VIDEO_ORIGINAL_v1.py"),
              (base / "Video_Continuous_NDU_Original_v1.zip", "retention/FIRST_FAILED_PARTIAL.zip"),
              (base / "RETAIN_VIDEO_ORIGINAL_V2.py", "retention/RETAIN_VIDEO_ORIGINAL_v2.py")])
rows, total = [], 0
with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as output:
    for path, name in paths:
        before = os.lstat(path)
        assert stat.S_ISREG(before.st_mode)
        raw = path.read_bytes()
        after = os.lstat(path)
        identity = ("st_dev", "st_ino", "st_mode", "st_uid", "st_gid", "st_nlink",
                    "st_size", "st_mtime_ns", "st_ctime_ns")
        assert all(getattr(before, key) == getattr(after, key) for key in identity)
        assert len(raw) == before.st_size
        total += len(raw)
        assert total <= 82 * (1 << 20)
        output.writestr(name, raw)
        rows.append({"name": name, "bytes": len(raw),
                     "sha256": hashlib.sha256(raw).hexdigest()})
    output.writestr("MANIFEST.json", (json.dumps(rows, sort_keys=True) + "\n").encode())
with archive.open("rb") as handle:
    os.fsync(handle.fileno())
parent_fd = os.open(base, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
try:
    os.fsync(parent_fd)
finally:
    os.close(parent_fd)
raw = archive.read_bytes()
summary = {"original_status": status, "archive": str(archive), "bytes": len(raw),
           "sha256": hashlib.sha256(raw).hexdigest(), "members": rows}
with (base / "VIDEO_CONTINUOUS_ORIGINAL_ARCHIVE.json").open("x") as handle:
    json.dump(summary, handle, indent=2, sort_keys=True)
    handle.write("\n"); handle.flush(); os.fsync(handle.fileno())
print(json.dumps({"original_exit": status["exit_code"], "archive": str(archive),
                  "bytes": len(raw), "sha256": summary["sha256"],
                  "members": len(rows) + 1}, sort_keys=True))
