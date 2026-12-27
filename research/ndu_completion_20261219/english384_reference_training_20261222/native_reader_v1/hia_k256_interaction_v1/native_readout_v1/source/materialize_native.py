"""Create-only materialization from a whole-pinned stdin payload, then one fixed run."""
import hashlib
import json
import os
import stat
import sys
import time

ROOT = "/home/qian/.cache/ndu-hia-k256-native-readout-282018-v1"
SUBJECTS = json.loads(r'''{"ORIGINAL_CORE.json":{"bytes":12706,"metadata":["2053","4120596","33152","1000","1000","1","12706","1798376524758849841","1798376524758849841"],"path":"/home/qian/.cache/ndu-hia-checked-arithmetic-282018-v4/transport_v1/ORIGINAL_CORE.json","sha256":"030bae1685ddd0bc51ae90938cea47f417d1fba797d632bf50ec90f7495dd5c3"},"ORIGINAL_FINAL.elf":{"bytes":13712,"metadata":["2053","4120597","33152","1000","1000","1","13712","1798376524758849841","1798376524758849841"],"path":"/home/qian/.cache/ndu-hia-checked-arithmetic-282018-v4/transport_v1/ORIGINAL_FINAL.elf","sha256":"907ac8c2e1d7fbd1faf169814cf6e87ffcab82344374e8b8ef14a7285727a2dc"},"ORIGINAL_OBJECT.o":{"bytes":2040,"metadata":["2053","4120598","33152","1000","1000","1","2040","1798376524759849834","1798376524759849834"],"path":"/home/qian/.cache/ndu-hia-checked-arithmetic-282018-v4/transport_v1/ORIGINAL_OBJECT.o","sha256":"051dd27c3f86ace5781fd8f27e9ef114f557ff37fea80a628cf8603fab323c13"}}''')
NAMES = ("native_support.py", "native_run.py", "materialize_native.py",
         "hepta/__init__.py", "hepta/elf_shared_abi.py", "hepta/hia_safe_core_elf.py")
FIXTURE = {"bytes": 552838, "sha256": "0a957ce9220a4b69a9a98fb6f4e37505fe4c25d1389a043753ea0d63737646ba"}


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def meta(st):
    return [str(v) for v in (st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid,
                             st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns)]


def opened(path, flags=os.O_RDONLY):
    parts = path.split("/")[1:]
    need(path.startswith("/") and all(p not in ("", ".", "..") for p in parts), "safe_absolute_path")
    fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in parts[:-1]:
            nxt = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = nxt
        out = os.open(parts[-1], flags | os.O_NOFOLLOW, 0o600, dir_fd=fd)
    finally:
        os.close(fd)
    st = os.fstat(out)
    if not (stat.S_ISREG(st.st_mode) and st.st_nlink == 1):
        os.close(out)
        raise RuntimeError("single_link_regular_file")
    return out


def read(path, expected, deadline):
    need(time.monotonic() < deadline, "materialization_deadline")
    fd = opened(path)
    try:
        first = meta(os.fstat(fd))
        need(int(first[6]) == expected["bytes"], "exact_file_size")
        chunks, remaining = [], expected["bytes"]
        while remaining:
            need(time.monotonic() < deadline, "materialization_deadline")
            chunk = os.read(fd, min(65536, remaining))
            need(bool(chunk), "early_EOF")
            chunks.append(chunk)
            remaining -= len(chunk)
        need(os.read(fd, 1) == b"", "extra_byte")
        data = b"".join(chunks)
        need(first == meta(os.fstat(fd)) == meta(os.stat(path, follow_symlinks=False)), "metadata_changed")
    finally:
        os.close(fd)
    need(pin(data) == {k: expected[k] for k in ("bytes", "sha256")}, "whole_file_pin")
    if "metadata" in expected:
        need(first == expected["metadata"], "retained_subject_metadata")
    return data, dict(path=path, metadata=first, **pin(data))


def write(path, data):
    need(path.startswith(ROOT + "/") and len(data) <= 1 << 20, "new_root_write_cap")
    fd = opened(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL)
    try:
        at = 0
        while at < len(data):
            at += os.write(fd, data[at:at + 65536])
        os.fsync(fd)
        need(stat.S_IMODE(os.fstat(fd).st_mode) == 0o600, "new_file_mode_600")
    finally:
        os.close(fd)


def materialize(payload, started, payload_sha):
    deadline = started + 60.0
    need(set(payload) == {"schema", "sources", "source_freeze_utf8", "fixture_utf8"}, "stdin_shape")
    need(payload["schema"] == "hepta.hia.k256-native-execution-payload.v1", "stdin_schema")
    sources = payload["sources"]
    need(len(sources) == 6 and {x["path"] for x in sources} == set(NAMES), "six_exact_sources")
    planned = {}
    for item in sources:
        need(set(item) == {"path", "bytes", "sha256", "content"}, "source_row_shape")
        data = item["content"].encode("utf-8")
        need(pin(data) == {k: item[k] for k in ("bytes", "sha256")}, "source_text_pin")
        compile(item["content"], "<pinned-source:" + item["path"] + ">", "exec", dont_inherit=True)
        planned["source_v1/" + item["path"]] = data
    freeze_data = payload["source_freeze_utf8"].encode("utf-8")
    frozen = json.loads(freeze_data)
    need(frozen == {"schema": "hepta.hia.k256-native-source-freeze.v1",
                    "files": [{k: x[k] for k in ("path", "bytes", "sha256")} for x in sources]},
         "exact_source_freeze")
    planned["source_v1/SOURCE_FREEZE.json"] = freeze_data
    fixture = payload["fixture_utf8"].encode("utf-8")
    need(pin(fixture) == FIXTURE, "full_original_fixture_pin")
    planned["inputs_v1/FIXED88_K256.json"] = fixture
    retained_before = {}
    for name, expected in SUBJECTS.items():
        data, retained_before[name] = read(expected["path"], expected, deadline)
        planned["inputs_v1/" + name] = data
    need(len(planned) == 11 and sum(map(len, planned.values())) < 1 << 20, "eleven_files_materialization_cap")
    os.umask(0o077)
    parent = os.path.dirname(ROOT)
    parent_fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in parent.split("/")[1:]:
            next_fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent_fd)
            os.close(parent_fd)
            parent_fd = next_fd
        os.mkdir(os.path.basename(ROOT), 0o700, dir_fd=parent_fd)
    finally:
        os.close(parent_fd)
    directories = ("source_v1", "source_v1/hepta", "inputs_v1", "transport_v1", "run_v1", "run_v1/commands")
    for name in directories:
        os.mkdir(ROOT + "/" + name, 0o700)
    for path, data in planned.items():
        write(ROOT + "/" + path, data)
    passes = []
    for unused in range(2):
        observed = {}
        for name, data in planned.items():
            _, observed[name] = read(ROOT + "/" + name, pin(data), deadline)
            need(int(observed[name]["metadata"][2]) & 0o7777 == 0o600, "materialized_mode")
        passes.append(observed)
    need(passes[0] == passes[1], "two_complete_readbacks_equal")
    retained_after = {}
    for name, expected in SUBJECTS.items():
        _, retained_after[name] = read(expected["path"], expected, deadline)
    need(retained_before == retained_after, "retained_subjects_unchanged")
    actual_paths = set()
    for directory in ("source_v1", "inputs_v1"):
        for base, dirs, names in os.walk(ROOT + "/" + directory, followlinks=False):
            need(all(not os.path.islink(base + "/" + d) for d in dirs), "no_materialized_symlink")
            for name in names:
                actual_paths.add(os.path.relpath(base + "/" + name, ROOT))
    need(actual_paths == set(planned), "exact_materialized_file_set")
    need(os.listdir(ROOT + "/run_v1") == ["commands"] and not os.listdir(ROOT + "/run_v1/commands"),
         "native_run_not_started")
    receipt = {"schema": "hepta.hia.k256-native-materialization.v1", "passed": True,
               "source_compile_only": 6, "launcher_materializer_compile_calls": 1,
               "source_imports_during_materialization": 0,
               "target_loads_during_materialization": 0, "payload_sha256": payload_sha,
               "source_freeze": pin(freeze_data), "files": passes[1],
               "retained_before": retained_before, "retained_after": retained_after,
               "execution_origin": "whole-pinned stdin source; no synthetic __file__",
               "new_root": ROOT, "actual_native_result": None}
    data = (json.dumps(receipt, sort_keys=True, separators=(",", ":")) + "\n").encode()
    write(ROOT + "/transport_v1/MATERIALIZATION.json", data)
    sys.path.insert(0, ROOT + "/source_v1")
    import native_run
    return native_run.main(pin(freeze_data)["sha256"], started)
