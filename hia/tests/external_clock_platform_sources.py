"""Exact platform, fork-test and mailbox source projection for the historical external-clock oracle."""
import hashlib
import json
from pathlib import Path
import stat
from datetime_calendar_oracle.custody import require

HISTORY = Path(__file__).with_name("external_clock_platform_source_history_20261129.json")
HISTORY_SHA256 = "f6d3ab281e9d59cb5837e9011444a891171bc87b17b1ce006757615d26ece7de"
PLATFORM_PATHS = frozenset(('codex-rs/app-server/tests/suite/v2/thread_resume_permission_environment_tests.rs', 'codex-rs/app-server/tests/suite/v2/turn_start.rs'))

FORK_HISTORY = Path(__file__).with_name("external_clock_fork_source_history_20261202.json")
FORK_HISTORY_SHA256 = "0dfcea7ff5d11f6dee0db1433758140b59031ea821a0c0f66e04b48e9907d815"
FORK_PATHS = frozenset(('codex-rs/app-server/tests/common/test_app_server.rs', 'codex-rs/app-server/tests/suite/v2/projects.rs'))
MAILBOX_HISTORY = Path(__file__).with_name("external_clock_mailbox_source_history_20261202.json")
MAILBOX_HISTORY_SHA256 = "336f02a03db24f80d4abf6a495633119509a3ce9a4b666044db21ae46ea24e97"
MAILBOX_PATHS = frozenset(('codex-rs/app-server/tests/suite/v2/multi_agent_v2_developer_instructions.rs',))
ATTESTATION_HISTORY = Path(__file__).with_name("external_clock_attestation_source_history_20261202.json")
ATTESTATION_HISTORY_SHA256 = "b940bce6aef74f4d5d9e6103c6950880124add9b3bf63d12fca8c4caaa14cb24"
ATTESTATION_PATHS = frozenset(('codex-rs/app-server/tests/common/test_app_server.rs', 'codex-rs/app-server/tests/suite/v2/attestation.rs'))
ATTESTATION_TYPE_HISTORY = Path(__file__).with_name("external_clock_attestation_type_history_20261202.json")
ATTESTATION_TYPE_HISTORY_SHA256 = "5b64491814c6dcc2f3922545e2e5f0ba8880552a6e59dd776a3064e06b8138b8"
ATTESTATION_TYPE_PATHS = frozenset(('codex-rs/app-server/tests/suite/v2/attestation.rs',))
CATALOG_HISTORY = Path(__file__).with_name("external_clock_catalog_fixture_history_20261202.json")
CATALOG_HISTORY_SHA256 = "b63367aee433b00a3744ec43493743afe4e89a40754f627ce9a7290056c1a179"
CATALOG_PATHS = frozenset(('codex-rs/app-server/tests/suite/v2/plugin_list.rs',))
BASE_PATHS = PLATFORM_PATHS | FORK_PATHS | MAILBOX_PATHS
PATHS = BASE_PATHS | ATTESTATION_PATHS | CATALOG_PATHS

def identity(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()}

def _read_history(source, expected, schema, paths):
    path = source.absolute()
    a = path.lstat()
    require(stat.S_ISREG(a.st_mode) and path.resolve(strict=True) == path,
            "clock platform history must be a physical regular file")
    data = path.read_bytes()
    b = path.lstat()
    fields = ("st_dev", "st_ino", "st_mode", "st_size", "st_mtime_ns", "st_ctime_ns", "st_nlink")
    require(tuple(getattr(a, k) for k in fields) == tuple(getattr(b, k) for k in fields),
            "clock platform history changed during capture")
    require(hashlib.sha256(data).hexdigest() == expected, "clock platform history changed")
    value = json.loads(data)
    require(value["schema"] == schema
            and set(value["files"]) == paths, "clock platform history inventory changed")
    return value

def history():
    platform = _read_history(HISTORY, HISTORY_SHA256,
                             "codex.hia.external-clock-platform-source-history.v1", PLATFORM_PATHS)
    fork = _read_history(FORK_HISTORY, FORK_HISTORY_SHA256,
                         "codex.hia.external-clock-fork-source-history.v1", FORK_PATHS)
    mailbox = _read_history(MAILBOX_HISTORY, MAILBOX_HISTORY_SHA256,
                            "codex.hia.external-clock-mailbox-source-history.v1", MAILBOX_PATHS)
    require(len(BASE_PATHS) == len(PLATFORM_PATHS) + len(FORK_PATHS) + len(MAILBOX_PATHS),
            "clock history paths overlap")
    attestation = _read_history(ATTESTATION_HISTORY, ATTESTATION_HISTORY_SHA256,
                                "codex.hia.external-clock-attestation-source-history.v1", ATTESTATION_PATHS)
    files = {**platform["files"], **fork["files"], **mailbox["files"]}
    require(BASE_PATHS & ATTESTATION_PATHS == frozenset(('codex-rs/app-server/tests/common/test_app_server.rs',)),
            "clock attestation history overlap changed")
    for path, row in attestation["files"].items():
        intermediate = row["before_text"].encode()
        require(identity(intermediate) == row["before"],
                "clock attestation inverse identity changed: " + path)
        if path in files:
            previous = files[path]
            require(row["before"] == previous["after"],
                    "clock attestation history does not join previous history: " + path)
            require(identity(previous["before_text"].encode()) == previous["before"],
                    "clock previous inverse identity changed: " + path)
            row = {**row, "before": previous["before"], "before_text": previous["before_text"]}
        files[path] = row
    correction = _read_history(ATTESTATION_TYPE_HISTORY, ATTESTATION_TYPE_HISTORY_SHA256,
                               "codex.hia.external-clock-attestation-type-source-history.v1", ATTESTATION_TYPE_PATHS)
    for path, row in correction["files"].items():
        previous = files[path]
        require(identity(row["before_text"].encode()) == row["before"],
                "clock attestation type inverse identity changed: " + path)
        require(row["before"] == previous["after"],
                "clock attestation type history does not join previous history: " + path)
        files[path] = {**row, "before": previous["before"], "before_text": previous["before_text"]}
    catalog = _read_history(CATALOG_HISTORY, CATALOG_HISTORY_SHA256,
                            "codex.hia.external-clock-catalog-fixture-source-history.v1", CATALOG_PATHS)
    require(not (set(files) & CATALOG_PATHS), "clock catalog history overlap changed")
    for path, row in catalog["files"].items():
        require(identity(row["before_text"].encode()) == row["before"],
                "clock catalog inverse identity changed: " + path)
        files[path] = row
    require(set(files) == PATHS, "clock composed history inventory changed")
    return {**platform, "files": files}

def project(path, data):
    if path not in PATHS:
        return data, None
    row = history()["files"][path]
    require(identity(data) == row["after"], "unreviewed physical clock platform source: " + path)
    restored = row["before_text"].encode()
    require(identity(restored) == row["before"], "clock platform inverse identity changed: " + path)
    return restored, {"path": path, "physical": identity(data), "historical_projection": identity(restored),
                      "history_sha256": (CATALOG_HISTORY_SHA256 if path in CATALOG_PATHS else
                                         ATTESTATION_TYPE_HISTORY_SHA256 if path in ATTESTATION_TYPE_PATHS else
                                         ATTESTATION_HISTORY_SHA256 if path in ATTESTATION_PATHS else
                                         MAILBOX_HISTORY_SHA256 if path in MAILBOX_PATHS else
                                         FORK_HISTORY_SHA256 if path in FORK_PATHS else HISTORY_SHA256)}
