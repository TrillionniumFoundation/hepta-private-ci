"""Create-only source materialization and AST/compile checks; execute no module."""
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import zipfile
sys.dont_write_bytecode = True
EXPECTED_PACKET_SHA256 = "8c93fdc28213daf729c4f9ce71801a52d03912f615f19ab4ef4100347144094a"
EXPECTED_SOURCE = "8d7a8caadecf1516c4ef4f95eaabbb484515f7c238061355d7625d832b28a498"
EXPECTED_EXECUTOR = "ecce2b67d78f508ad96395eaac3963dabbea2c8d4a33c7ace85788dc5c6f14ef"
EXPECTED_ROOT = "/home/qian-qi/work/ndu-natural400-image-coordinate-pilot-29c21622-20261226-v1"

def record(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def write(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    if path.read_bytes() != raw:
        raise OSError("Static source write/readback differs")

def main():
    if len(sys.argv) != 3:
        raise ValueError("Expected immutable packet path and exact owned root")
    packet_path = Path(sys.argv[1]); root = Path(sys.argv[2])
    if str(root) != EXPECTED_ROOT or not root.is_absolute() or any(p.is_symlink() for p in root.parents):
        raise ValueError("Exact create-only owned source root required")
    raw = packet_path.read_bytes()
    if record(raw)["sha256"] != EXPECTED_PACKET_SHA256:
        raise ValueError("Complete immutable source packet differs")
    packet = json.loads(raw)
    if packet.get("source_only") is not True or packet.get("execution_authorized") is not False:
        raise ValueError("Source-only packet")
    source = packet["science_files"]; executor = packet["executor_files"]
    for files, mf, expected, n in (
            (source, "SOURCE_MANIFEST.json", EXPECTED_SOURCE, 64),
            (executor, "EXECUTOR_MANIFEST.json", EXPECTED_EXECUTOR, 9)):
        if type(files) is not dict or record(files[mf].encode())["sha256"] != expected:
            raise ValueError("Exact manifest bytes required")
        declared = json.loads(files[mf])["files"]
        if len(declared) != n or set(files) != set(declared) | {mf}:
            raise ValueError("Complete bounded member map required")
        for name, text in files.items():
            if (type(name) is not str or re.fullmatch(r"[A-Za-z0-9_]+[.][A-Za-z0-9_]+", name) is None
                    or type(text) is not str):
                raise ValueError("Actual flat single-dot source grammar required")
            if name != mf and record(text.encode()) != declared[name]:
                raise ValueError("Original source member mismatch: " + name)
    root.mkdir(parents=True, exist_ok=False)
    os.umask(0o077)
    write(root / "PACKET.original.json", raw)
    output = root / "frozen_source"; checks = []; written = {}
    for part, files in (("science", source), ("executor", executor)):
        directory = output if part == "science" else output / "execution"
        for name, text in sorted(files.items()):
            encoded = text.encode(); path = directory / name
            write(path, encoded); written[str(path.relative_to(root))] = record(encoded)
            if name.endswith(".py"):
                parsed = ast.parse(text, filename=str(path))
                compile(parsed, str(path), "exec", dont_inherit=True, optimize=0)
                checks.append({"path": str(path.relative_to(root)), "ast_parsed": True,
                    "compiled_without_execution": True, **record(encoded)})
    report = {"schema": "natural400.image-coordinate.source-static.v1",
        "passed": True, "packet": record(raw), "source_manifest": EXPECTED_SOURCE,
        "executor_manifest": EXPECTED_EXECUTOR, "files": written, "python_checks": checks,
        "python_executable": sys.executable, "python_version": sys.version,
        "runtime_job_id": os.environ.get("HEPTA_RUNTIME_JOB_ID"),
        "numerical_imports": 0, "qualifications": 0, "bank_reads": 0, "models": 0,
        "refs": 0, "module_execution": False}
    write(root / "STATIC_PREPARATION.json", (json.dumps(report, sort_keys=True, indent=2)+"\n").encode())
    originals = {}
    for path in sorted(root.rglob("*")):
        if path.is_file(): originals[str(path.relative_to(root))] = record(path.read_bytes())
    mf_raw = (json.dumps({"schema": "hepta-source-static-archive.v1", "files": originals},
                        sort_keys=True, indent=2)+"\n").encode()
    write(root / "FILE_MANIFEST.json", mf_raw)
    archive = root.parent / (root.name + ".source-only.original.zip")
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_STORED) as target:
        for name in [*sorted(originals), "FILE_MANIFEST.json"]: target.write(root / name, name)
    with zipfile.ZipFile(archive) as target:
        names = target.namelist()
        if len(names) != len(set(names)) or set(names) != set(originals) | {"FILE_MANIFEST.json"}:
            raise ValueError("Complete static archive membership")
        for name in names:
            value = target.read(name)
            expected = record(mf_raw) if name == "FILE_MANIFEST.json" else originals[name]
            if record(value) != expected: raise ValueError("Static archive SHA or CRC differs")
    archive_info = {"path": str(archive), **record(archive.read_bytes()),
                    "all_members_sha_and_CRC_checked": True, "members": len(originals)+1}
    write(root / "STATIC_ARCHIVE_RECEIPT.json",
          (json.dumps(archive_info, sort_keys=True, indent=2)+"\n").encode())
    print(json.dumps({"passed": True, "source": EXPECTED_SOURCE,
                      "executor": EXPECTED_EXECUTOR, "python_files": len(checks),
                      "archive": archive_info, "scientific_execution": False}, sort_keys=True))

if __name__ == "__main__":
    main()
