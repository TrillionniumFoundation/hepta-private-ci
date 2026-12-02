"""Create one complete private terminal-permutation evidence capsule, no model calls."""
from pathlib import Path
import hashlib
import json
import os
import stat
import sys
import time
import zipfile

def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()

def write(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())

def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()

def main():
    root = Path(sys.argv[1]).resolve()
    out = root / "evidence_v1"
    out.mkdir(mode=0o700, exist_ok=False)
    cpu, wall = time.process_time(), time.monotonic()
    def budget():
        if time.monotonic() - wall > 480 or time.process_time() - cpu > 240:
            raise TimeoutError("private packaging budget")
    assert digest(root / "execution_v1/RESULT.json") == "c21ab95b73bf096faf04162014795e7b1a84bdea8285db4dcf44a66900208368"
    assert digest(root / "runtime_independent_review_v1/REVIEW.json") == "b8821019c48f2fade4ce3dff23575e274c0fbc55a2ca792181cb4728735d02bd"
    protocol = json.loads((root / "PROTOCOL.json").read_bytes())
    result = json.loads((root / "execution_v1/RESULT.json").read_bytes())
    assert result["actual_requests"] == 131 and result["strict_native08_word_parity"]
    assert not result["source_changes"] and not result["runtime_changes"] and not result["input_changes"]
    execution_manifest = json.loads((root / "execution_v1/MANIFEST.json").read_bytes())
    for relative, pin in execution_manifest.items():
        path = root / "execution_v1" / relative
        assert path.stat().st_size == pin["bytes"] and digest(path) == pin["sha256"], relative
    old = Path(protocol["old_native_root"])
    old_manifest_raw = (old / "execution_v1/MANIFEST.json").read_bytes()
    assert hashlib.sha256(old_manifest_raw).hexdigest() == protocol["inputs"]["old_native_manifest_sha256"]
    old_manifest = json.loads(old_manifest_raw)
    files = []
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        if relative.parts[0] == "evidence_v1":
            continue
        assert not path.is_symlink(), str(path)
        if path.is_file():
            files.append(("current/" + relative.as_posix(), path, None))
    historical = ["execution_v1/MANIFEST.json", "execution_v1/RESULT.json",
                  "execution_v1/INPUT_MANIFEST.private.json", "execution_v1/INPUT_LINEAGE.private.json",
                  "SOURCE_SEAL.json"]
    historical += ["execution_v1/native/world_%03d.json" % i for i in range(128)]
    for relative in historical:
        pin = None
        if relative.startswith("execution_v1/") and relative != "execution_v1/MANIFEST.json":
            pin = old_manifest[relative.removeprefix("execution_v1/")]
        files.append(("historical_native08/" + relative, old / relative, pin))
    assert len({name for name, _, _ in files}) == len(files)
    manifest = []
    total = 0
    for name, path, pin in files:
        budget()
        info = path.lstat()
        assert stat.S_ISREG(info.st_mode) and info.st_nlink == 1
        assert info.st_size <= 512 * 1024**2
        total += info.st_size
        assert total <= 1536 * 1024**2
        value = {"member": name, "source_path": str(path), "bytes": info.st_size, "sha256": digest(path)}
        if pin is not None:
            assert value["bytes"] == pin["bytes"] and value["sha256"] == pin["sha256"]
        manifest.append(value)
    header = {
        "schema": "hepta.wsp.terminal-permutation.private-evidence.v1",
        "scientific_source_commit": "cab74fe874b886cb78e4655671e98d7980ddb59b",
        "runtime_source_commit": "1eaaf500e4cbe026ad17dbe411c2ae59ba6ed414",
        "native_result_sha256": "c21ab95b73bf096faf04162014795e7b1a84bdea8285db4dcf44a66900208368",
        "independent_review_sha256": "b8821019c48f2fade4ce3dff23575e274c0fbc55a2ca792181cb4728735d02bd",
        "members": manifest, "source_bytes": total,
        "new_neural_forwards": 0, "new_native_handler_requests": 0,
        "contains_private_checkpoints_states_and_scores": True,
        "public_delivery_allowed": False,
        "historical_binary_not_duplicated": "Original08 debug ELF is referenced by the archived source/runtime identities; all128 actual historical word traces are included.",
        "scientific_scope": "Only fixed disclosed128. Structural terminal permutation, unchanged4324 weights. Gross values and conditional unpriced NDU frontier.",
    }
    manifest_raw = encoded(header)
    write(out / "PACKAGE_MANIFEST.private.json", manifest_raw)
    temporary = out / ".Hepta_Terminal_Permutation_Native_128_20261202.partial.zip"
    target = out / "Hepta_Terminal_Permutation_Native_128_20261202.zip"
    with zipfile.ZipFile(temporary, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True) as archive:
        archive.writestr("PACKAGE_MANIFEST.private.json", manifest_raw)
        for item, (_, path, _) in zip(manifest, files):
            budget()
            archive.write(path, item["member"])
            budget()
    with zipfile.ZipFile(temporary) as archive:
        assert len(archive.infolist()) == len(manifest) + 1
        budget()
        assert archive.testzip() is None
        budget()
        assert archive.read("PACKAGE_MANIFEST.private.json") == manifest_raw
        for item in manifest:
            budget()
            with archive.open(item["member"]) as member:
                assert hashlib.file_digest(member, "sha256").hexdigest() == item["sha256"]
    for item in manifest:
        budget()
        path = Path(item["source_path"])
        assert path.stat().st_size == item["bytes"] and digest(path) == item["sha256"], str(path)
    with temporary.open("rb") as stream:
        os.fsync(stream.fileno())
    budget()
    assert not target.exists()
    os.link(temporary, target)
    temporary.unlink()
    os.chmod(target, 0o600)
    receipt = {
        "status": "COMPLETE_PRIVATE_PACKET_VERIFIED", "path": str(target),
        "bytes": target.stat().st_size, "sha256": digest(target),
        "members": len(manifest) + 1, "source_bytes": total,
        "manifest_sha256": hashlib.sha256(manifest_raw).hexdigest(),
        "all_member_crc_and_sha256_verified": True, "all_source_bytes_stable": True,
        "cpu_seconds": time.process_time() - cpu, "wall_seconds": time.monotonic() - wall,
        "new_neural_forwards": 0, "new_native_handler_requests": 0, "public_delivery_allowed": False,
    }
    write(out / "COMPLETE.json", encoded(receipt))
    print(json.dumps(receipt), flush=True)

if __name__ == "__main__":
    main()
