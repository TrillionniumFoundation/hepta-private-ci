#!/usr/bin/env python3
"""Seal completed research evidence only. Never executes a model or compiler."""
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import stat
import sys
import time
import traceback
import zipfile

ROOT = Path("/home/qian-qi/hepta-runtime-wsp-circuit-session-actual-20261202-3fa")
SOURCE = Path("/home/qian-qi/hepta-runtime-wsp-circuit-session-20261202-3fa-source")
OUT = ROOT / "evidence_v1"
NAME = "Hepta_Original4324_Circuit_Finite_Session_20261202.zip"
SOURCE_COMMIT = "77a24fae1fadc69e605c659dd76e379f0747aac6"
SOURCE_TREE = "42b64cc1be968dbe6dfae7ee190ca2aadd5ce0ac"
START = time.monotonic()
CPU0 = resource.getrusage(resource.RUSAGE_SELF)
LIMIT = 270.0
MAX_FILE = 1024 * 1024 * 1024
MAX_TOTAL = 2 * 1024 * 1024 * 1024

def check():
    if time.monotonic() - START >= LIMIT:
        raise TimeoutError("file-only packaging 270 second budget exhausted")

def encode(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                       separators=(",", ":")) + "\n").encode()

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def write(path, raw):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())

def meta(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_nlink, st.st_size,
            st.st_mtime_ns, st.st_ctime_ns)

def read_stream(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    stream = os.fdopen(fd, "rb")
    before = os.fstat(stream.fileno())
    assert stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= MAX_FILE
    assert meta(before) == meta(os.stat(path, follow_symlinks=False))
    return stream, before

def finish(path, stream, before):
    after = os.fstat(stream.fileno())
    stream.close()
    assert meta(before) == meta(after) == meta(os.stat(path, follow_symlinks=False)), str(path)

def digest_file(path):
    stream, before = read_stream(path)
    h = hashlib.sha256()
    size = 0
    try:
        while True:
            check()
            block = stream.read(1024 * 1024)
            if not block:
                break
            h.update(block)
            size += len(block)
    finally:
        finish(path, stream, before)
    assert size == before.st_size
    return {"bytes": size, "sha256": h.hexdigest(), "metadata": list(meta(before))}

def small(path, cap=4*1024*1024):
    stream, before = read_stream(path)
    try:
        assert before.st_size <= cap
        raw = stream.read(cap+1)
        assert len(raw) == before.st_size
    finally:
        finish(path, stream, before)
    return raw

def source_blob(path, expected):
    stream, before = read_stream(path)
    h = hashlib.sha1(b"blob "+str(before.st_size).encode()+b"\0")
    keep = before.st_size <= 4*1024*1024
    blocks = []
    size = 0
    try:
        while True:
            check()
            block = stream.read(1024*1024)
            if not block:
                break
            h.update(block)
            size += len(block)
            if keep:
                blocks.append(block)
    finally:
        finish(path, stream, before)
    assert size == before.st_size and h.hexdigest() == expected, str(path)
    return b"".join(blocks) if keep else None

def walk_root():
    found = {}
    for current, directories, files in os.walk(ROOT, followlinks=False):
        current = Path(current)
        directories[:] = sorted(d for d in directories if current/d != OUT)
        for name in directories:
            st = (current/name).lstat()
            assert stat.S_ISDIR(st.st_mode) and not stat.S_ISLNK(st.st_mode)
        for name in sorted(files):
            path = current/name
            assert stat.S_ISREG(path.lstat().st_mode)
            found["research/" + str(path.relative_to(ROOT))] = path
    return found

def source_members(expected):
    names = set()
    for name in expected:
        if (name.startswith("src/mcp/weight") and name.endswith(".rs")) or name in (
                "src/mcp/rea_model.rs", "src/mcp/rea_evidence.rs",
                "src/mcp/runtime/effect_owner_fence_tests.rs",
                "src/mcp/mod.rs", "src/lib.rs", "src/config.rs",
                "Cargo.toml", "Cargo.lock", "build.rs",
                "rust-toolchain.toml", "examples/weight-session-research.rs",
                "scripts/package_weight_research.py",
                "docs/rea-native/compatibility/REA_6_8_0_LEDGER.json"):
            names.add(name)
    policy = source_blob(SOURCE/"src/mcp/weight_policy.rs",
                         expected["src/mcp/weight_policy.rs"]).decode()
    block = policy.split("const SOURCES:",1)[1].split("];",1)[0]
    pairs = re.findall(r'\(\s*"([^"]+)",\s*include_bytes!\("([^"]+)"\)',block)
    assert len(pairs) == 16
    names.update(name for name, _ in pairs)
    circuit = source_blob(SOURCE/"src/mcp/weight_circuit.rs",
                          expected["src/mcp/weight_circuit.rs"]).decode()
    block = circuit.split("pub fn implementation_sha256()",1)[1].split("hash.finalize()",1)[0]
    pairs = re.findall(r'\(\s*"([^"]+)",\s*include_bytes!\("([^"]+)"\)',block)
    assert len(pairs) == 11
    for _, relative in pairs:
        path = (SOURCE/"src/mcp"/relative).resolve()
        assert path.is_relative_to(SOURCE)
        names.add(str(path.relative_to(SOURCE)))
    for name in sorted(names):
        assert name in expected
        source_blob(SOURCE/name, expected[name])
    return {"source_closure/"+name: SOURCE/name for name in sorted(names)}

def pack_member(archive, name, path):
    stream, before = read_stream(path)
    h = hashlib.sha256()
    size = 0
    zi = zipfile.ZipInfo(name, (2026,12,2,0,0,0))
    zi.compress_type = zipfile.ZIP_DEFLATED
    zi.external_attr = (stat.S_IFREG | 0o600) << 16
    try:
        with archive.open(zi, "w", force_zip64=True) as target:
            while True:
                check()
                block = stream.read(1024*1024)
                if not block:
                    break
                target.write(block)
                h.update(block)
                size += len(block)
    finally:
        finish(path, stream, before)
    assert size == before.st_size
    return {"source_path":str(path), "bytes":size, "sha256":h.hexdigest(),
            "metadata":list(meta(before))}

def main():
    os.umask(0o077)
    payload = json.loads(sys.stdin.buffer.read(1024*1024))
    OUT.mkdir(mode=0o700, exist_ok=False)
    status = {"schema":"hepta.circuit-session.completed-evidence-packet.v1",
              "source_commit":SOURCE_COMMIT, "source_tree":SOURCE_TREE,
              "new_model_forwards":0, "new_dp_evaluations":0,
              "new_optimizer_or_compiler_invocations":0,
              "full_git_repository_included":False,
              "timing_scope":"after Python stdlib imports; packaging only"}
    try:
        authority = OUT/"authority"
        authority.mkdir(mode=0o700)
        for name, value in sorted(payload["authority"].items()):
            assert re.fullmatch(r"[A-Za-z0-9_.-]+", name)
            write(authority/name, encode(value))
        write(authority/"PACK_INPUT.json", encode({k:v for k,v in payload.items() if k!="authority"}))
        raw = small(ROOT/"execution_v1/RESULT.json")
        assert sha(raw) == "408d8e591f89afc783f3eeaf538c8cb83503b1f1358f48fdaa0118af3dfc722a"
        result = json.loads(raw)
        assert result["status"] == "ACTUAL4324_CIRCUIT_AND_FINITE_SESSION_PASS"
        assert result["native_guard_calls"] == 1 and result["same_key_replay_new_native_guard_calls"] == 0
        binding_raw = small(ROOT/"build_example_continuation_v2/BINARY_RUNTIME_RECEIPT.json")
        assert sha(binding_raw) == "7beeb9bb1734983b643f328caded39303d13f0d021c2dbb9026ad10290d5468f"
        binding = json.loads(binding_raw)
        seal_raw = small(ROOT/"build_example_continuation_v2/SOURCE_SEAL.json")
        assert sha(seal_raw) == binding["source_seal_sha256"]
        seal = json.loads(seal_raw)
        expected = seal["expected_git_blobs"]
        assert len(expected)==5599 and seal["source_commit"]==SOURCE_COMMIT and seal["source_tree"]==SOURCE_TREE
        # The entire original source inventory is authenticated without duplicating
        # unrelated repository artifacts into this private result packet.
        for name, wanted in sorted(expected.items()):
            check()
            source_blob(SOURCE/name, wanted)
        members = walk_root()
        original_root_names = set(members)
        members.update(source_members(expected))
        for item in binding["libraries"]:
            path = Path(item["path"])
            observed = digest_file(path)
            assert observed["bytes"] == item["bytes"] and observed["sha256"] == item["sha256"]
            members["runtime_libraries/"+str(path).lstrip("/")] = path
        for path in sorted(authority.iterdir()):
            members["authority/"+path.name] = path
        assert len(members) == len(set(members))
        archive_path = OUT/NAME
        fd = os.open(archive_path, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        os.close(fd)
        manifest = {}
        total = 0
        with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED,
                             compresslevel=1, allowZip64=True) as archive:
            for name,path in sorted(members.items()):
                record = pack_member(archive,name,path)
                manifest[name] = record
                total += record["bytes"]
                assert total <= MAX_TOTAL
            manifest_raw = encode({"schema":"hepta.complete-private-evidence-manifest.v1",
                                   "source_commit":SOURCE_COMMIT,"source_tree":SOURCE_TREE,
                                   "members":manifest, "member_count":len(manifest),
                                   "uncompressed_bytes":total,
                                   "scientific_result_sha256":sha(raw),
                                   "source_snapshot_authenticated_files":len(expected),
                                   "scope":"existing evidence, exact debug ELF and dynamic libraries; no new scientific execution"})
            archive.writestr("MANIFEST.json",manifest_raw)
        with archive_path.open("rb") as stream:
            os.fsync(stream.fileno())
        assert set(walk_root()) == original_root_names
        for name,path in sorted(members.items()):
            check()
            again = digest_file(path)
            assert again == {k:manifest[name][k] for k in ("bytes","sha256","metadata")}, name
        for name,wanted in sorted(expected.items()):
            source_blob(SOURCE/name,wanted)
        checked = 0
        with zipfile.ZipFile(archive_path,"r") as archive:
            assert set(archive.namelist()) == set(manifest)|{"MANIFEST.json"}
            assert len(archive.namelist()) == len(manifest)+1
            assert archive.read("MANIFEST.json")==manifest_raw
            for name, record in sorted(manifest.items()):
                check()
                h = hashlib.sha256()
                size = 0
                with archive.open(name) as stream:
                    while True:
                        check()
                        block=stream.read(1024*1024)
                        if not block:
                            break
                        h.update(block); size+=len(block)
                assert size==record["bytes"] and h.hexdigest()==record["sha256"],name
                checked+=1
        archive_info = digest_file(archive_path)
        assert archive_info["bytes"] <= 1024*1024*1024
        write(OUT/"MANIFEST.json",manifest_raw)
        cpu=resource.getrusage(resource.RUSAGE_SELF)
        status.update({"status":"COMPLETE_PRIVATE_PACKET_VERIFIED",
                       "archive":str(archive_path),
                       "archive_bytes":archive_info["bytes"],
                       "archive_sha256":archive_info["sha256"],
                       "manifest_sha256":sha(manifest_raw),
                       "manifest_bytes":len(manifest_raw),
                       "members_verified_sha256_and_crc":checked+1,
                       "uncompressed_member_bytes":total+len(manifest_raw),
                       "source_inventory_files_verified_before_and_after":len(expected),
                       "source_and_evidence_stability":"PASS",
                       "wall_seconds_before_result_serialization":time.monotonic()-START,
                       "self_cpu_seconds":(cpu.ru_utime+cpu.ru_stime)-(CPU0.ru_utime+CPU0.ru_stime)})
        write(OUT/"RESULT.json",encode(status))
        dfd=os.open(OUT,os.O_RDONLY|os.O_DIRECTORY)
        try: os.fsync(dfd)
        finally: os.close(dfd)
        print(json.dumps(status),flush=True)
        return 0
    except BaseException as error:
        status.update({"status":"PACK_FAILED_PREFIX_RETAINED","error_type":type(error).__name__,
                       "error":str(error),"traceback":traceback.format_exc(),
                       "wall_seconds":time.monotonic()-START})
        write(OUT/"FAILURE.json",encode(status))
        print(json.dumps(status),flush=True)
        return 2

if __name__=="__main__":
    sys.exit(main())
