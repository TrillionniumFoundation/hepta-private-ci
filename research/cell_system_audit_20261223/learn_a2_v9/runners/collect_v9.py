#!/usr/bin/env python3
"""Archive retained originals only. No build, inference, native call or retry."""
from pathlib import Path
import runpy
import tarfile
C = runpy.run_path(str(Path(__file__).with_name("common_v9.py")))
globals().update({key: value for key, value in C.items() if not key.startswith("__")})

def file_identity(path):
    size = path.stat().st_size
    digest = hashlib.sha256()
    git_hash = hashlib.sha1(b"blob " + str(size).encode() + b"\0")
    with path.open("rb") as stream:
        while True:
            block = stream.read(1024 * 1024)
            if not block:
                break
            digest.update(block)
            git_hash.update(block)
    return {"bytes": size, "sha256": digest.hexdigest(), "git_blob": git_hash.hexdigest()}

def main():
    runner_guard()
    frozen()
    before = {}
    sources = {}
    for prefix, directory in [("evidence", EVIDENCE), ("frozen-source", SOURCE), ("runners", RUNNERS)]:
        for path in sorted(directory.rglob("*")):
            require(not path.is_symlink(), "no archive symlink")
            if path.is_file():
                name = prefix + "/" + str(path.relative_to(directory))
                before[name] = file_identity(path)
                sources[name] = path
    require(before, "original evidence exists")
    archive = EVIDENCE.parent / "cell-fcf2-learn-a2-retained-v9-20261223.tar.gz"
    member_manifest = EVIDENCE.parent / "cell-fcf2-learn-a2-retained-members-v9-20261223.json"
    save(member_manifest, {"schema": "hepta.research.har.a2-retained-members.v9",
                          "source_manifest_sha256": SOURCE_SHA, "files": before,
                          "state": "original files; successes/failures unchanged",
                          "binary_included_if_build_created_it": True,
                          "collector_model_or_native_calls": 0})
    with archive.open("xb") as output:
        with tarfile.open(fileobj=output, mode="w:gz") as tar:
            for name, path in sources.items():
                tar.add(path, arcname=name, recursive=False)
            tar.add(member_manifest, arcname="RETAINED_MEMBER_MANIFEST_V9.json", recursive=False)
    for name, path in sources.items():
        require(file_identity(path) == before[name], "original changed during archive: " + name)
    result = {"schema": "hepta.research.har.a2-retained-delivery.v9", "status": "ARCHIVED_UNMODIFIED_ORIGINALS",
              "archive": {"path": str(archive), **file_identity(archive)},
              "members": len(before) + 1, "member_manifest": {"path": str(member_manifest), **file_identity(member_manifest)},
              "source_manifest_sha256": SOURCE_SHA, "runner_manifest_sha256": runner_guard(),
              "no_claim_of_all_gates_pass": True, "reader_or_native_reexecution": 0}
    receipt = EVIDENCE.parent / "cell-fcf2-learn-a2-retained-delivery-v9-20261223.json"
    save(receipt, result)
    print(json.dumps(result), flush=True)

if __name__ == "__main__":
    main()
