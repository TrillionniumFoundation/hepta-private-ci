# Frozen dependencies used by r19

This directory restores the four exact historical Python blobs imported by
`experiments/hcsn_unknown_generator_r19_20261101`. Their identities come from
that component's `DEPENDENCY_IDENTITIES.json` and `SOURCE_FREEZE.json`, as
recorded on main commit `1c9bba2f4add855f5f47bde99d340bad3b7ab731`.
`R19_DEPENDENCY_RECOVERY.json` lists each original Git blob and SHA256.

The three-part r19 evidence transport independently preserves historical copies
under `ENGINEERING_PREPARE_V1/imported_dependencies/`. Each copy has exactly one
extra trailing LF; removing that byte reproduces its original blob and frozen
SHA256. The restored files retain the original bytes, including their original
end-of-file layout. Formatting them would change the frozen identities.

From the repository root, in a Python environment with NumPy and SciPy, run:

```sh
python -B - <<'PY'
import hashlib
import json
from pathlib import Path

folder = Path("experiments/hcsn_unknown_generator_r18_20261101")
manifest = json.loads((folder / "R19_DEPENDENCY_RECOVERY.json").read_text())
for item in manifest["files"]:
    data = Path(item["target_path"]).read_bytes()
    assert len(data) == item["bytes"]
    assert hashlib.sha256(data).hexdigest() == item["sha256"]
    header = b"blob " + str(len(data)).encode() + b"\0"
    assert hashlib.sha1(header + data).hexdigest() == item["source_git_blob_sha"]
from experiments.hcsn_unknown_generator_r19_20261101.campaign import frozen
freeze = frozen("SOURCE_FREEZE.json", "SOURCE_PUBLICATION.json")
print(json.dumps({"original_blobs_verified": len(manifest["files"]),
                  "r19_frozen_entries_verified": len(freeze["files"]),
                  "r19_import_passed": True, "scientific_execution": False}))
PY
```

This checks the existing r19 import path and its eight frozen source/protocol
entries. It does not run `fit`, `infer`, `prepare`, or `confirm`, reproduce a
scientific result, or restore the entire original r18 campaign. Original r18
`confirm()` additionally needs its lazily imported `statistics.py` and its own
protocol/freeze/publication files; r19 does not invoke that path. The existing
r19 `restore_evidence.py` restores evidence trees, not this sibling import path.
