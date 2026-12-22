#!/usr/bin/env python3
"""Restore and verify existing main archives only; never execute archived code."""
from pathlib import Path, PurePosixPath
import hashlib
import json
import shutil
import tarfile
import time

ROOT = Path(__file__).resolve().parent


def sha(data):
    return hashlib.sha256(data).hexdigest()


def unpack(archive, destination, prefix, count, manifest_sha):
    assert not destination.exists()
    with tarfile.open(archive, "r:gz") as tf:
        members = tf.getmembers()
        assert len(members) == count+1
        names = []
        for member in members:
            p = PurePosixPath(member.name)
            assert member.isfile() and not p.is_absolute() and ".." not in p.parts
            assert p.parts[0] == prefix
            names.append(member.name)
        assert len(names) == len(set(names))
        mb = tf.extractfile(prefix+"/PACKAGE_MANIFEST.json").read()
        assert sha(mb) == manifest_sha
        manifest = json.loads(mb)
        assert len(manifest["files"]) == count
        assert set(names) == {prefix+"/"+e["path"] for e in manifest["files"]} | \
            {prefix+"/PACKAGE_MANIFEST.json"}
        pending = {}
        for e in manifest["files"]:
            data = tf.extractfile(prefix+"/"+e["path"]).read()
            assert len(data) == e["bytes"] and sha(data) == e["sha256"]
            pending[e["path"]] = data
        pending["PACKAGE_MANIFEST.json"] = mb
    destination.mkdir()
    for rel, data in pending.items():
        path = destination/rel
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as handle:
            handle.write(data)
    return {"root": str(destination), "regular_files": len(pending),
            "manifest_sha256": manifest_sha}


def main():
    wall = time.perf_counter()
    cpu = time.process_time()
    transport = ROOT/"input-transport"
    theory = b"".join((transport/f"theory_{offset:09d}.bin").read_bytes()
                     for offset in range(0, 476830, 65536))
    assert len(theory) == 476830 and sha(theory) == \
        "1879c3597ae879b90011a9027af7719196eaf5badd4de508915498b4bed5f418"
    theory_archive = transport/"HEPTA_FEATURE_AUGMENTATION_THEORY_20261221_V1.tar.gz"
    with theory_archive.open("xb") as handle:
        handle.write(theory)
    impl_archive = transport/"implementation.bin"
    data = impl_archive.read_bytes()
    assert len(data) == 30285 and sha(data) == \
        "1b1d9bef9e6dae58aa43ddf2ee2cf895f6ca7ab592bfbb15a654cc2f5acfb058"
    restored = [
        unpack(theory_archive, ROOT/"original-theory-v1", "hepta-feature-augmentation-theory-v1",
               27, "47f3cfcd8b2753f834c08f36db86624f283af4c26e898817e977ce7528706903"),
        unpack(impl_archive, ROOT/"original-implementation-v1",
               "hepta-p15-saved-collocation-implementation-v1",
               11, "c3f3f9e521d4f65548d952a92f23b906050a27f8ba99cab693a4a2f19f71e2c3"),
    ]
    original = ROOT/"original-implementation-v1"
    f = (original/"FREEZE.json").read_bytes()
    assert sha(f) == "b6ef66ea4d4080635a7d1c0bfe45cf6307f2806f338b7906bd8c311de33cc5ee"
    for entry in json.loads(f)["files"]:
        data = (original/entry["path"]).read_bytes()
        assert len(data) == entry["bytes"] and sha(data) == entry["sha256"]
    runtime = json.loads((original/"ENVIRONMENT_SNAPSHOT.json").read_text())["runtime_files"]
    runtime_checks = []
    for entry in runtime:
        path = Path(entry["path"])
        data = path.read_bytes() if path.is_file() else None
        observed = sha(data) if data is not None else None
        runtime_checks.append({"path": str(path), "expected_bytes": entry["bytes"],
                               "expected_sha256": entry["sha256"],
                               "actual_bytes": len(data) if data is not None else None,
                               "actual_sha256": observed,
                               "match": data is not None and len(data) == entry["bytes"]
                                        and observed == entry["sha256"]})
    incident = (transport/"incident_run1.json").read_bytes()
    assert sha(incident) == "50fccc8934747c480fcf38c61736b4e757ee0c17c03dabe6c96ee19ef5a61b9a"
    with (ROOT/"incident-run1"/"ORIGINAL_EXECUTION_AND_RETENTION_INCIDENT_V1.json").open("xb") as handle:
        handle.write(incident)
    result = {
        "schema": "hepta.p15.restore-originals-and-runtime-pins.v2",
        "restored": restored, "runtime_checks": runtime_checks,
        "all_runtime_pins_match": all(x["match"] for x in runtime_checks),
        "workspace_free_bytes": shutil.disk_usage(ROOT).free,
        "archive_code_executed": False, "scientific_runs": 0,
        "wall_seconds": time.perf_counter()-wall, "cpu_seconds": time.process_time()-cpu,
    }
    with (ROOT/"RESTORE_ORIGINALS_RESULT.json").open("x") as handle:
        json.dump(result, handle, indent=2); handle.write("\n")
    print(json.dumps(result))
    raise SystemExit(0 if result["all_runtime_pins_match"] else 2)


if __name__ == "__main__":
    main()
