#!/usr/bin/env python3
"""Package already verified files; no scientific computation or archived code execution."""
from pathlib import Path
import hashlib
import io
import json
import tarfile
import time

ROOT = Path(__file__).resolve().parent
ARCHIVE = ROOT.parent/"P15_RECOVERY_REPRODUCTION_20261221_V2.tar.xz"
PREFIX = "p15-recovery-reproduction-v2"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    wall, cpu = time.perf_counter(), time.process_time()
    assert not ARCHIVE.exists()
    assert json.loads((ROOT/"READBACK_RUN2_RESULT.json").read_text())["arrays"] == 344
    entries = []
    for path in sorted(ROOT.rglob("*")):
        rel = path.relative_to(ROOT)
        if rel.parts[0] == "input-transport" or rel.name in {"PACKAGE_MANIFEST.json", "PACKAGE_RECEIPT.json"}:
            # Inner original manifests are needed; only omit a future root manifest.
            if rel.parts[0] == "input-transport" or len(rel.parts) == 1:
                continue
        if path.is_file():
            assert not path.is_symlink()
            data = path.read_bytes()
            entries.append({"path": rel.as_posix(), "bytes": len(data), "sha256": sha(data)})
    manifest = {
        "schema": "hepta.p15.complete-recovery-reproduction-package.v2",
        "prefix": PREFIX, "content_file_count": len(entries), "files": entries,
        "scope": "Full original inputs/source, run1 retained observations, minimally adapted source, complete run2 outputs and independent readback.",
        "omitted_transport_bodies": "Duplicate native-read chunk bodies and two already-mirrored source archives; every original source/data member is included separately.",
        "scientific_executions": 2, "run1_original_arrays_retained": False,
        "run2_independent_new_dataset": False,
    }
    mb = (json.dumps(manifest, indent=2)+"\n").encode()
    with (ROOT/"PACKAGE_MANIFEST.json").open("xb") as handle:
        handle.write(mb)
    with ARCHIVE.open("xb") as raw, tarfile.open(fileobj=raw, mode="w:xz", preset=1) as tf:
        for entry in entries+[{"path": "PACKAGE_MANIFEST.json"}]:
            data = mb if entry["path"] == "PACKAGE_MANIFEST.json" else (ROOT/entry["path"]).read_bytes()
            ti = tarfile.TarInfo(PREFIX+"/"+entry["path"])
            ti.size, ti.mode, ti.mtime = len(data), 0o644, 0
            tf.addfile(ti, io.BytesIO(data))
    with tarfile.open(ARCHIVE, "r:xz") as tf:
        assert len(tf.getmembers()) == len(entries)+1
        assert all(x.isfile() for x in tf.getmembers())
        for entry in entries:
            data = tf.extractfile(PREFIX+"/"+entry["path"]).read()
            assert len(data) == entry["bytes"] and sha(data) == entry["sha256"]
    data = ARCHIVE.read_bytes()
    result = {
        "archive": str(ARCHIVE), "bytes": len(data), "sha256": sha(data),
        "prefix": PREFIX, "content_files": len(entries), "regular_files_with_manifest": len(entries)+1,
        "manifest_sha256": sha(mb), "all_archive_members_verified": True,
        "packing_wall_seconds": time.perf_counter()-wall,
        "packing_cpu_seconds": time.process_time()-cpu,
        "new_scientific_computation": False,
    }
    with (ROOT/"PACKAGE_RECEIPT.json").open("x") as handle:
        json.dump(result, handle, indent=2); handle.write("\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
