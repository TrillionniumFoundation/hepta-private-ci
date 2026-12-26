"""One original Owner build and eight actual Agentd lib cases in a private full workspace."""
from pathlib import Path
from hashlib import sha256
import importlib
import json
import os
import stat
import sys
import time

ROOT = Path("/home/qian-qi/.cache/ndu-agentd-neuron-install-qualification-282018167c22-v1")
SOURCE = ROOT / "source_v1"
OUTPUT = ROOT / "run_v1"
AUTH_PATH = ROOT / "transport_v1/AUTH.json"
OLD_SOURCE = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1")
PROFILE = Path("/home/qian-qi/.cache/ndu-worker-compiler-profile-diagnostic-282018167c22-v1/diagnostic_run_v1/CURRENT_PROFILE_1.json")
TREE_MANIFEST = Path("/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/unit29_v5/SOURCE_TREE.json")
CACHE_MANIFEST = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v1/dependency_run_v1/CACHE_MANIFEST.json")
SOURCE_COMMIT = "eed3f9e1e63c775135294da4c539c4361befa3c0"
LIMITS = {
    "H_seconds": 1800,
    "work_seconds": 1680,
    "final_seconds": 1760,
    "memory_bytes": 8589934592,
    "cpu_percent": 200,
    "compile_seconds": 1500,
    "list_seconds": 10,
    "test_seconds_each": 30,
    "compile_stream_bytes_each": 16777216,
    "test_stream_bytes_each": 1048576,
    "owner_commands": 10,
    "read_bytes": 8589934592,
    "read_calls": 200000,
    "python_write_bytes": 1073741824,
    "controlled_metadata_bytes": 33554432,
    "new_owned_disk_bytes": 12884901888,
    "free_reserve_bytes": 2147483648,
    "artifact_bytes": 536870912,
    "evidence_files": 64,
    "evidence_bytes": 100663296,
    "source_copy_files": 10492,
    "source_copy_bytes": 110705193,
    "cache_copy_files": 2268,
    "cache_copy_bytes": 343508292
}
EXTERNAL = {
    "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1/byte_inputs.py": {
        "bytes": 9535,
        "sha256": "f7ff52c473a76eec30cf4257b710239d45bb812e130544c3ecc0606e4583e757"
    },
    "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1/build_profile.py": {
        "bytes": 1778,
        "sha256": "a07a42939ba5567781128bdc78e203e4fb4a9544d0966b24521e2f2b2b38515e"
    },
    "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1/worker_checks.py": {
        "bytes": 15909,
        "sha256": "0cebf7d0c59fdc612c4f9961044eeb140657eb3ba4f1832f64427535589534d1"
    },
    "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1/owned_command.py": {
        "bytes": 10535,
        "sha256": "3c367989a3344b7870ff00065ca9ae222977f16e5e3ffac1fce3787bf2302c1e"
    },
    "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1/TOOL_PLAN.json": {
        "bytes": 13780,
        "sha256": "208aaae1a26fe569cfcc4760d8608958a13c2c426e58e59d22ada812c2cc6473"
    },
    "/home/qian-qi/.cache/ndu-worker-compiler-profile-diagnostic-282018167c22-v1/diagnostic_run_v1/CURRENT_PROFILE_1.json": {
        "bytes": 64682,
        "sha256": "76838ac4a887583ed26d785d22e16ccd753a23a59ba40fd8c6b860de63116ee4"
    },
    "/home/qian-qi/.cache/ndu-generation-owner-rust-build-282018167c22-v2/empty_git_config": {
        "bytes": 0,
        "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1/worker_inputs.py": {
        "bytes": 74347,
        "sha256": "f09b86c5bb9860e64a0da44023495d819b3b772957c2d1dedaefd8d5e9e62b61"
    },
    "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1/CACHE_LINK_PAIRS.json": {
        "bytes": 6302,
        "sha256": "d0286372e5ae848d68ae12ee8c8604b171b2f6beeea8fd0aff70ec6294f8af1a"
    },
    "/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/unit29_v5/SOURCE_TREE.json": {
        "bytes": 1788354,
        "sha256": "733e7c83579c490bc589dd2b8a2f1024b59db03d7da0559bf89d7bcbaafa0a60"
    },
    "/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v1/dependency_run_v1/CACHE_MANIFEST.json": {
        "bytes": 378211,
        "sha256": "d762324f374a96e8388cac45540c7e2ce79ec11e7de7a0d16f657a33139c50c1"
    }
}
SOURCE_NAMES = {"run_agentd_neuron.py", "agentd_prepare.py", "agentd_checks.py",
    "AGENTD_PLAN.json", "SOURCE_BUNDLE.json", "SOURCE_MAP_01.json", "SOURCE_MAP_02.json",
    "SOURCE_MAP_03.json", "SOURCE_MAP_04.json"}
OLD_PY = ("byte_inputs.py", "build_profile.py", "worker_checks.py", "owned_command.py", "worker_inputs.py")
BOOT = {"read_bytes": 0, "read_calls": 0, "write_bytes": 0}
OWNER_METADATA_RESERVED = 10 * (1024 ** 2 + 65536)
OWNER_STREAM_WRITE_RESERVED = 2 * (16 + 9) * 1024 ** 2
META_RESERVED = OWNER_METADATA_RESERVED
START = time.monotonic()
WORK, FINAL = START + 1680, START + 1760
bio = checks = profile_module = inputs_module = prep_module = test_module = None
LAST_RESULT = None
OUTPUT_CREATED = False


def need(ok, rule):
    if not ok:
        raise RuntimeError(rule)


def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def stamp(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid,
            st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def boot(path, expected=None):
    need(time.monotonic() < WORK, "bootstrap_deadline")
    st = path.lstat()
    need(path.resolve(strict=True) == path and stat.S_ISREG(st.st_mode) and
        st.st_nlink == 1 and 0 <= st.st_size <= 1024 ** 2, "bounded_bootstrap_regular")
    need(BOOT["read_calls"] < 32 and BOOT["read_bytes"] + st.st_size + 1 <= 4 * 1024 ** 2,
         "bootstrap_total_reservation")
    BOOT["read_calls"] += 1
    with path.open("rb") as stream:
        need(stamp(os.fstat(stream.fileno())) == stamp(st), "bootstrap_open_identity")
        raw = stream.read(st.st_size + 1)
        BOOT["read_bytes"] += len(raw)
        need(stamp(os.fstat(stream.fileno())) == stamp(st), "bootstrap_open_after")
    need(len(raw) == st.st_size and stamp(path.lstat()) == stamp(st), "bootstrap_complete")
    if expected is not None:
        need(pin(raw) == expected, "bootstrap_fixed_source:" + path.name)
    return raw


def put(name, value):
    global META_RESERVED
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    need(len(raw) <= 12 * 1024 ** 2 and
        len(raw) <= LIMITS["controlled_metadata_bytes"] - META_RESERVED, "evidence_metadata_cap")
    META_RESERVED += len(raw)
    if bio is not None:
        bio.write_new(OUTPUT / name, raw)
    else:
        with (OUTPUT / name).open("xb") as stream:
            count = stream.write(raw)
            BOOT["write_bytes"] += count
            need(count == len(raw), "bootstrap_complete_metadata_write")
            stream.flush()
            os.fsync(stream.fileno())
    return pin(raw)


def read(path, expected, deadline):
    actual, raw, metadata = bio.read_file(path, deadline, expected["bytes"], keep=True)
    need(actual == expected, "fixed_full_input:" + str(path))
    return raw, {"pin": actual, "metadata": metadata}


def ancestor_configs(workspace, files, deadline):
    cwd = workspace / "codex-rs"
    allowed = {workspace / ".cargo/config.toml": ".cargo/config.toml",
               cwd / ".cargo/config.toml": "codex-rs/.cargo/config.toml"}
    rows = []
    for base in (cwd, *cwd.parents):
        for suffix in (".cargo/config", ".cargo/config.toml"):
            bio.check_time(deadline)
            path = base / suffix
            if path in allowed:
                expected = {k: files[allowed[path]][k] for k in ("bytes", "sha256")}
                _, observed = read(path, expected, deadline)
                rows.append({"path": str(path), "fixed": observed})
            else:
                absent = not os.path.lexists(path)
                rows.append({"path": str(path), "absent": absent})
                need(absent, "no_undeclared_ancestor_cargo_config:" + str(path))
    return rows


