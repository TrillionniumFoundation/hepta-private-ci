# Restore the frozen replay inputs

The archive contains 18 exact files from the original research snapshot, including
the optical guard's large `CPU.json`. The 983-entry [source manifest](SOURCE_MANIFEST.json)
describes the restored files, not their compressed representation. No numerical
data or hash-bound source content changed.

Copy this research directory to a writable scratch directory, as described in
[REPRODUCE.md](REPRODUCE.md). From the root of the copy, run:

~~~sh
tar --keep-old-files -xzf FROZEN_REPLAY_INPUTS.tar.gz
python - <<'PY'
import hashlib
import json
from pathlib import Path

manifest = json.loads(Path("SOURCE_MANIFEST.json").read_text())
for row in manifest["files"]:
    payload = Path(row["path"]).read_bytes()
    if len(payload) != row["bytes"] or hashlib.sha256(payload).hexdigest() != row["sha256"]:
        raise SystemExit(f"Source manifest mismatch: {row['path']}")
print(f"Verified {len(manifest['files'])} frozen files")
PY
~~~

Then follow the original replay instructions, including any required numerical
supplements. Keep the restored files in the scratch directory.
