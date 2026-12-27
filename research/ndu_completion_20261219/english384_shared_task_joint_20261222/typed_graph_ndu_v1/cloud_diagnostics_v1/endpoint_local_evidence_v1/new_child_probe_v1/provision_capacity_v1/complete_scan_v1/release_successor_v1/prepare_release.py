#!/usr/bin/env python3
"""Materialize one new control release; never changes active routing or account state."""
import copy
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time
import types

EXPECTED_INPUT_SHA = "b8951a95efeb9844f6432ebae9e7642b9a4cf913c0b7fa52570d1e0ba241ca5b"
REGISTRY = Path("/home/qian-qi/.config/hepta-colab/release-map.json")
NEW_DIRECTORY = Path("/home/qian-qi/.hepta-colab-releases/history-capacity-control-282018-v1")
OLD_DIRECTORY = Path("/home/qian-qi/.hepta-colab-releases/readiness-diagnostics-control-29c21622-v2")
MAX_INPUT = 262144
MAX_SOURCE_TOTAL = 2097152
started = time.monotonic()
resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
resource.setrlimit(resource.RLIMIT_FSIZE, (2097152, 2097152))
resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
resource.setrlimit(resource.RLIMIT_CPU, (12, 12))
os.umask(0o077)
receipt = {"schema": "hepta.colab.history-capacity.release-prepare.v1",
           "status": "started", "active_registry_changed": False,
           "account_records_read": 0, "account_records_written": 0,
           "provider_calls": 0, "created_files": []}

def require(ok, code):
    if not ok:
        raise RuntimeError(code)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()

def put_new(parent, name, data):
    require("/" not in name and name not in ("", ".", ".."), "OUTPUT_NAME_INVALID")
    fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                 os.O_NOFOLLOW | os.O_CLOEXEC, 0o600, dir_fd=parent)
    try:
        at = 0
        while at < len(data):
            count = os.write(fd, data[at:])
            require(count > 0, "OUTPUT_WRITE_INCOMPLETE")
            at += count
        os.fsync(fd)
    finally:
        os.close(fd)
    receipt["created_files"].append({"name": name, "bytes": len(data), "sha256": digest(data)})

try:
    raw = sys.stdin.buffer.read(MAX_INPUT + 1)
    require(len(raw) <= MAX_INPUT and digest(raw) == EXPECTED_INPUT_SHA, "PREPARE_INPUT_MISMATCH")
    pack = json.loads(raw)
    require(pack["schema"] == "hepta.colab.history-capacity.prepare-input.v1", "INPUT_SCHEMA")
    dispatcher_source = pack["dispatcher"]["content"].encode()
    require(digest(dispatcher_source) == pack["dispatcher"]["sha256"], "DISPATCHER_PIN_MISMATCH")
    module_name = "ndu_frozen_release_dispatcher"
    dispatch = types.ModuleType(module_name)
    dispatch.__file__ = str(OLD_DIRECTORY / "release_dispatcher.py")
    sys.modules[module_name] = dispatch
    exec(compile(dispatcher_source, dispatch.__file__, "exec"), dispatch.__dict__)
    installed_dispatcher = dispatch._read_file(OLD_DIRECTORY / "release_dispatcher.py")
    require(installed_dispatcher == dispatcher_source, "INSTALLED_DISPATCHER_CHANGED")
    registry_before = dispatch._read_file(REGISTRY, private=True, limit=262144)
    require(digest(registry_before) == pack["old_registry_sha256"], "ACTIVE_ROUTING_CHANGED")
    original = json.loads(registry_before, object_pairs_hook=dispatch._unique_object)
    releases, current, runners, old_control, observation = dispatch._routing_envelope(original)
    require(Path(old_control["directory"]) == OLD_DIRECTORY, "PARENT_RELEASE_CHANGED")
    dispatch._verify_release(old_control)
    dispatch._verify_release(releases[current])
    dispatch._verify_release(observation)
    candidate = pack["candidate_registry"]
    new_releases, new_current, new_runners, new_control, new_observation = dispatch._routing_envelope(candidate)
    require(new_releases == releases and new_current == current and new_runners == runners,
            "SCIENTIFIC_REGISTRY_CHANGED")
    require(Path(new_control["directory"]) == NEW_DIRECTORY, "SUCCESSOR_DIRECTORY_CHANGED")
    require(new_control["files"].keys() == old_control["files"].keys() | {"provision_history_scan.py"},
            "SUCCESSOR_INVENTORY_INVALID")
    expected = copy.deepcopy(original)
    expected["original_routing"]["control"] = copy.deepcopy(old_control)
    target = expected["original_routing"]["control"]
    target["directory"], target["label"] = str(NEW_DIRECTORY), NEW_DIRECTORY.name
    replacements = pack["replacements"]
    require(set(replacements) == {"manage_colab.py", "provision_history_scan.py"}, "REPLACEMENT_SCOPE")
    for name, item in replacements.items():
        require(digest(item["content"].encode()) == item["sha256"], "REPLACEMENT_PIN_MISMATCH")
        target["files"][name] = item["sha256"]
    target["sha256"] = dispatch._identity_digest("hepta.colab.control-closure.v1",
        {k: v for k, v in target.items() if k != "sha256"})
    expected["observation"]["base_routing_sha256"] = dispatch._identity_digest(
        "hepta.colab.original-routing.v1", expected["original_routing"])
    expected["observation"]["sha256"] = dispatch._identity_digest("hepta.colab.observation-closure.v1",
        {k: v for k, v in expected["observation"].items() if k != "sha256"})
    require(candidate == expected, "CANDIDATE_SCOPE_MISMATCH")
    candidate_raw = encode(candidate)
    require(digest(candidate_raw) == pack["candidate_registry_sha256"], "CANDIDATE_BYTES_MISMATCH")
    sources, total = {}, 0
    for name in sorted(old_control["files"]):
        require("/" not in name, "UNEXPECTED_NESTED_SOURCE")
        body = dispatch._read_file(OLD_DIRECTORY / name)
        require(digest(body) == old_control["files"][name], "PARENT_SOURCE_CHANGED")
        sources[name] = body
        total += len(body)
        require(total <= MAX_SOURCE_TOTAL, "SOURCE_BYTE_BUDGET")
    for name, item in replacements.items():
        sources[name] = item["content"].encode()
    require(sum(map(len, sources.values())) <= MAX_SOURCE_TOTAL, "SUCCESSOR_BYTE_BUDGET")
    for name, body in sources.items():
        require(digest(body) == new_control["files"][name], "SUCCESSOR_SOURCE_PIN_MISMATCH")
        compile(body, str(NEW_DIRECTORY / name), "exec")
    with dispatch._parent(NEW_DIRECTORY, private=True) as (parent, name):
        os.mkdir(name, 0o700, dir_fd=parent)
        root = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=parent)
        try:
            for name in sorted(sources):
                put_new(root, name, sources[name])
            put_new(root, "RELEASE_MAP_CANDIDATE.json", candidate_raw)
            os.fsync(root)
        finally:
            os.close(root)
        os.fsync(parent)
    dispatch._verify_release(new_control)
    dispatch._routing_envelope(candidate)
    require(dispatch._read_file(REGISTRY, private=True, limit=262144) == registry_before,
            "ACTIVE_ROUTING_CHANGED_DURING_PREPARE")
    dispatch._verify_release(old_control)
    receipt.update(status="prepared", new_directory=str(NEW_DIRECTORY),
        old_control_sha256=old_control["sha256"], new_control_sha256=new_control["sha256"],
        old_registry_sha256=digest(registry_before), candidate_registry_sha256=digest(candidate_raw),
        source_count=len(sources), source_total_bytes=sum(map(len, sources.values())),
        unchanged_source_count=len(sources)-2, syntax_compilation_count=len(sources),
        parent_and_successor_normal_verify_release_passed=True,
        scientific_registry_unchanged=True, historical_observation_scope_unchanged=True,
        interpreter_sha256=new_control["python_sha256"], manager_sha256=new_control["files"]["manage_colab.py"],
        scan_sha256=new_control["files"]["provision_history_scan.py"],
        sdk_import_not_yet_evaluated=True, elapsed_seconds=time.monotonic()-started)
    print(json.dumps(receipt, sort_keys=True, separators=(",", ":"), allow_nan=False), flush=True)
except Exception as exc:
    receipt.update(status="blocked", error_type=type(exc).__name__,
                   error_code=str(exc) if type(exc) is RuntimeError else "PREPARE_LOCAL_FAILURE",
                   elapsed_seconds=time.monotonic()-started)
    print(json.dumps(receipt, sort_keys=True, separators=(",", ":"), allow_nan=False), flush=True)
    raise SystemExit(1)
