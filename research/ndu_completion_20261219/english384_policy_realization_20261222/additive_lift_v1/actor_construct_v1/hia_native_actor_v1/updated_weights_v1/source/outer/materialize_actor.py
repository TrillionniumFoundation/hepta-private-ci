"""One bounded create-only copy of the frozen actor sources and original inputs."""
from __future__ import annotations
import base64
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time
import zlib

ROOT = Path("/home/qian-qi/.cache/ndu-hia-additive-actor-update-282018-v1")
MAX_STDIN = 1048576
MAX_EXPANDED = 4 * 1024 * 1024
MAX_READ = 128 * 1024 * 1024
MAX_WRITE = 8 * 1024 * 1024
MAX_FILE = 64 * 1024 * 1024
STARTED = time.monotonic()
DEADLINE = STARTED + 50.0
IO = {"read_bytes": 0, "write_bytes": 0, "opens": 0, "closes": 0}
RESULT = {"schema": "hepta.hia.actor-materialization.v1", "complete": False,
          "root": str(ROOT), "phase": "payload", "first_error": None,
          "sources_imported": 0, "HIA_calls": 0, "target_calls": 0,
          "files_created": [], "compile_returns": 0, "io": IO}
CREATED_ROOT = False


def need(ok, why):
    if not ok:
        raise ValueError(why)


def tick():
    need(time.monotonic() < DEADLINE, "shared materialization work deadline")


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def encoded(value):
    return (json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode("ascii")


def meta(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid, s.st_nlink,
            s.st_size, str(s.st_mtime_ns), str(s.st_ctime_ns)]


def whole(path, expected=None):
    tick()
    path = Path(path)
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= MAX_FILE,
         "bounded whole regular file")
    need(IO["read_bytes"] + before.st_size <= MAX_READ, "whole-read cap")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK)
    IO["opens"] += 1
    try:
        need(meta(os.fstat(fd)) == meta(before), "input descriptor identity")
        parts, left = [], before.st_size
        while left:
            tick()
            block = os.read(fd, min(left, 65536))
            need(block, "whole file bytes")
            parts.append(block)
            left -= len(block)
            IO["read_bytes"] += len(block)
        need(os.read(fd, 1) == b"", "whole file EOF")
        need(meta(os.fstat(fd)) == meta(before) == meta(path.lstat()),
             "whole file identity unchanged")
        raw = b"".join(parts)
        if expected is not None:
            need(pin(raw) == {k: expected[k] for k in ("bytes", "sha256")},
                 "whole file pin")
        return raw, {"path": str(path), **pin(raw), "metadata": meta(before)}
    finally:
        os.close(fd)
        IO["closes"] += 1


def create_file(relative, raw):
    tick()
    path = ROOT / relative
    need(not Path(relative).is_absolute() and all(
        x not in ("", ".", "..") for x in Path(relative).parts),
        "safe new relative file")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    need(path.parent.resolve(strict=True) == path.parent, "new parent has no symlink")
    need(IO["write_bytes"] + len(raw) <= MAX_WRITE, "whole-write cap")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC
                 | os.O_NOFOLLOW, 0o600)
    IO["opens"] += 1
    record = {"path": relative, **pin(raw), "complete": False}
    RESULT["files_created"].append(record)
    try:
        offset = 0
        while offset < len(raw):
            tick()
            count = os.write(fd, raw[offset:offset + 65536])
            need(count > 0, "whole new file write")
            offset += count
            IO["write_bytes"] += count
        os.fsync(fd)
    finally:
        os.close(fd)
        IO["closes"] += 1
    _, observed = whole(path, pin(raw))
    record.update(complete=True, metadata=observed["metadata"])
    return observed


def runtime_check(binding):
    out = []
    for expected in binding["files"]:
        given = Path(expected["path"])
        before = meta(given.lstat())
        resolved = given.resolve(strict=True)
        need(str(resolved) == expected["resolved"] and before == expected["path_metadata"],
             "actual observed runtime path and resolution")
        _, found = whole(resolved, expected)
        need(found["metadata"] == expected["metadata"], "observed runtime metadata")
        out.append(found)
    return out


try:
    need(len(sys.argv) == 3, "fixed payload whole byte count and SHA")
    expected_payload = {"bytes": int(sys.argv[1]), "sha256": sys.argv[2]}
    envelope_raw = sys.stdin.buffer.read(MAX_STDIN + 1)
    need(len(envelope_raw) <= MAX_STDIN, "H stdin bound")
    envelope = json.loads(envelope_raw)
    need(set(envelope) == {"schema", "encoding", "compressed", "content_b64"}
         and envelope["schema"] == "hepta.hia.actor-materialization-envelope.v1"
         and envelope["encoding"] == "zlib", "fixed transport envelope")
    compressed = base64.b64decode(envelope["content_b64"], validate=True)
    need(pin(compressed) == envelope["compressed"], "whole compressed transport")
    decoder = zlib.decompressobj()
    expanded = decoder.decompress(compressed, MAX_EXPANDED + 1)
    need(len(expanded) <= MAX_EXPANDED and decoder.eof
         and not decoder.unused_data and not decoder.unconsumed_tail,
         "bounded one complete compressed stream")
    need(pin(expanded) == expected_payload, "whole original expanded payload")
    payload = json.loads(expanded)
    need(payload["schema"] == "hepta.hia.actor-materialization-payload.v1"
         and payload["root"] == str(ROOT) and len(payload["files"]) == 111,
         "fixed payload root and file count")
    originals, seen = {}, set()
    for item in payload["files"]:
        name = item["path"]
        need(name not in seen and type(item["content"]) is str,
             "unique complete text payload")
        seen.add(name)
        raw = item["content"].encode("utf-8")
        need(pin(raw) == {k: item[k] for k in ("bytes", "sha256")},
             "every complete payload pin")
        originals[name] = raw
    freeze = json.loads(originals["transport_v1/EXECUTION_FREEZE.json"])
    policy = json.loads(originals["transport_v1/POLICY.json"])
    runtime = json.loads(originals["transport_v1/RUNTIME_OBSERVED.json"])
    need(freeze["schema"] == "hepta.hia.actor-execution-freeze.v1"
         and len(freeze["files"]) == policy["source_count"] == 96,
         "96 fixed source members with explicit data successor binding")
    source_names = {"source_v1/" + item["path"] for item in freeze["files"]}
    need(source_names == {name for name in originals if name.startswith("source_v1/")},
         "exact source membership")
    for item in freeze["files"]:
        need(pin(originals["source_v1/" + item["path"]]) ==
             {k: item[k] for k in ("bytes", "sha256")}, "source freeze pin")
    input_names = {"inputs_v1/" + name for name in policy["original_inputs"]}
    need(len(input_names) == 11
         and input_names == {name for name in originals if name.startswith("inputs_v1/")},
         "exact eleven successor input names")
    for name, expected in policy["original_inputs"].items():
        need(pin(originals["inputs_v1/" + name]) == expected, "original input whole pin")
    need(set(originals) == source_names | input_names | {
        "transport_v1/EXECUTION_FREEZE.json", "transport_v1/POLICY.json",
        "transport_v1/RUNTIME_OBSERVED.json",
        "transport_v1/PARENT_EMIT_ACCEPTANCE.json"}, "no extra payload files")
    need(pin(originals["transport_v1/PARENT_EMIT_ACCEPTANCE.json"])
         == policy["parent"]["acceptance"], "original parent emission acceptance pin")
    need(sys.executable == "/usr/bin/python3.14" and sys.version_info[:2] == (3, 14)
         and sys.flags.isolated == sys.flags.no_site == 1
         and sys.flags.dont_write_bytecode == 1, "observed isolated Python")
    RESULT["selectors"] = {name: os.environ.get(name) for name in policy["selectors"]}
    need(RESULT["selectors"] == policy["selectors"], "unchanged original selector environment")
    RESULT["payload"] = expected_payload
    RESULT["phase"] = "runtime_before"
    RESULT["runtime_before"] = runtime_check(runtime)
    RESULT["phase"] = "create_only_root"
    need(ROOT.parent.resolve(strict=True) == ROOT.parent, "actual named cache parent")
    ROOT.mkdir(mode=0o700)
    CREATED_ROOT = True
    RESULT["phase"] = "create_all_members"
    first_read = []
    for name, raw in originals.items():
        first_read.append(create_file(name, raw))
    RESULT["source_count"], RESULT["input_count"] = 96, 11
    RESULT["first_read"] = first_read
    RESULT["phase"] = "compile_without_import"
    for name in sorted(source_names):
        if name.endswith(".py"):
            tick()
            compile(originals[name], str(ROOT / name), "exec", dont_inherit=True)
            RESULT["compile_returns"] += 1
    need(RESULT["compile_returns"] == 89, "all 89 frozen Python files compile without import")
    RESULT["phase"] = "complete_second_read"
    second_read = [whole(ROOT / name, pin(raw))[1] for name, raw in originals.items()]
    need(first_read == second_read, "all 111 files full two-read identity")
    RESULT["second_read"] = second_read
    RESULT["phase"] = "runtime_after"
    RESULT["runtime_after"] = runtime_check(runtime)
    need(RESULT["runtime_before"] == RESULT["runtime_after"], "runtime full before-after")
    need(all(not (ROOT / name).exists() for name in ("prepare_v1", "native_v1", "reference_v1")),
         "all scientific stage directories absent")
    need(IO["opens"] == IO["closes"], "all materialization descriptors closed")
    for directory in sorted({(ROOT / name).parent for name in originals},
                            key=lambda p: len(p.parts), reverse=True):
        fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    RESULT["complete"] = True
    RESULT["phase"] = "complete"
except BaseException as error:
    RESULT["first_error"] = {"type": type(error).__name__, "message": str(error)}
finally:
    RESULT["elapsed_before_receipt"] = time.monotonic() - STARTED
    RESULT["io_before_receipt"] = dict(IO)
    raw = encoded(RESULT)
    need(len(raw) <= 262144, "bounded full materialization receipt")
    if CREATED_ROOT:
        DEADLINE = time.monotonic() + 5.0
        create_file("transport_v1/MATERIALIZATION_RECEIPT.json", raw)
    sys.stdout.buffer.write(raw)
    sys.stdout.buffer.flush()
raise SystemExit(0 if RESULT["complete"] else 1)
