"""One original qiqian task key, local read-only preflight; no provider calls."""
import contextlib
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import sys
import time

HOME_PATH = Path("/home/qian-qi")
RELEASE = HOME_PATH / ".hepta-colab-releases/readiness-diagnostics-control-29c21622-v2"
PYTHON = str(HOME_PATH / ".hepta-colab-releases/sdk-20261107-d2d977949417/venv/bin/python")
DISPATCH_SHA = "17b14ce00e6ce19f11580467662c0ab884849273377e3c9ed84a94cd8e66b264"
MAP_SHA = "6993bbe1787e429c6c19584ac75a164e67f7b9c06969cb3dcee614eee995ccd2"
CONTROL_SHA = "86bcd7c1e4c8c3bbc9589c3b64f3dad397919053d6e06365ed7e0d7f72a2794d"
SCHEMA = "hepta.qiqian.colab-task-preflight.v1"
BEGAN = time.monotonic()
DISPATCH = None


class CheckError(Exception):
    pass


def need(value, code):
    if not value:
        raise CheckError(code)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def unique(pairs):
    out = {}
    for key, value in pairs:
        need(key not in out, "DUPLICATE_JSON_KEY")
        out[key] = value
    return out


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique)


def clock():
    need(time.monotonic() - BEGAN <= 45, "PREFLIGHT_WORK_DEADLINE")


def bootstrap():
    path = RELEASE / "release_dispatcher.py"
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
    parent = os.open("/", flags)
    fd = None
    try:
        for part in path.parts[1:-1]:
            nxt = os.open(part, flags, dir_fd=parent)
            os.close(parent)
            parent = nxt
            info = os.fstat(parent)
            need(info.st_uid in (0, os.geteuid()) and not info.st_mode & 0o022,
                 "DISPATCH_SOURCE_PARENT")
        fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=parent)
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and before.st_uid in (0, os.geteuid()) and not before.st_mode & 0o022
             and before.st_size <= 65536, "DISPATCH_SOURCE_TYPE")
        parts, size = [], 0
        while True:
            chunk = os.read(fd, min(65536, 65537 - size))
            if not chunk:
                break
            parts.append(chunk)
            size += len(chunk)
            need(size <= 65536, "DISPATCH_SOURCE_CAP")
        raw = b"".join(parts)
        identity = lambda v: (v.st_dev, v.st_ino, v.st_size, v.st_mtime_ns, v.st_ctime_ns)
        need(identity(before) == identity(os.fstat(fd))
             == identity(os.stat(path.name, dir_fd=parent, follow_symlinks=False))
             and len(raw) == before.st_size and sha(raw) == DISPATCH_SHA, "DISPATCH_SOURCE_PIN")
    finally:
        if fd is not None:
            os.close(fd)
        os.close(parent)
    spec = importlib.util.spec_from_file_location("observed_colab_dispatch", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module

@contextlib.contextmanager
def router_readonly():
    path = HOME_PATH / ".local/state/hepta-compute/router.sqlite3"
    source = db = None
    with contextlib.ExitStack() as stack:
        try:
            try:
                parent, name = stack.enter_context(DISPATCH._parent(path, private=True))
                source = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=parent)
            except FileNotFoundError:
                yield None
                return
            info = os.fstat(source)
            DISPATCH._regular(info, private=True)
            for suffix in ("-wal", "-shm", "-journal"):
                try:
                    aux = os.stat(name + suffix, dir_fd=parent, follow_symlinks=False)
                except FileNotFoundError:
                    continue
                DISPATCH._regular(aux, private=True)
            db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True,
                                 timeout=5, isolation_level=None)
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA query_only=ON")
            db.execute("BEGIN")
            current = os.stat(name, dir_fd=parent, follow_symlinks=False)
            need((info.st_dev, info.st_ino) == (current.st_dev, current.st_ino),
                 "ROUTER_LEDGER_IDENTITY")
            yield db
        finally:
            if db is not None:
                db.close()
            if source is not None:
                os.close(source)


def file_state(path, limit):
    clock()
    try:
        raw = DISPATCH._read_file(path, private=True, limit=limit)
    except FileNotFoundError:
        return {"present": False, "path": str(path)}, None
    return {"present": True, "path": str(path), "bytes": len(raw), "sha256": sha(raw)}, parse(raw)


def source_gate(key, profile):
    clock()
    raw = DISPATCH._read_file(HOME_PATH / ".config/hepta-colab/release-map.json",
                              private=True, limit=65536)
    need(sha(raw) == MAP_SHA, "RELEASE_MAP_PIN")
    releases, selected, runners, control, observation = DISPATCH._routing_envelope(parse(raw))
    need(control["directory"] == str(RELEASE) and control["python"] == PYTHON
         and control["sha256"] == CONTROL_SHA and len(control["files"]) == 25,
         "ORDINARY_CONTROL_IDENTITY")
    argv = ("qiqian", "manage", "create", "--key", key, "--kind", "cpu",
            "--accelerator", "NONE", "--shape", "standard", "--resource-profile", profile)
    plan = DISPATCH.make_plan(argv)
    need(plan.reason == "current_manage_control" and plan.home == str(HOME_PATH)
         and plan.command == (PYTHON, "-I", "-B", "-X", "pycache_prefix=/dev/null",
                              str(RELEASE / "account_launcher.py"), *argv),
         "ORDINARY_DISPATCH_PLAN")
    need(Path.home() == HOME_PATH and sys.executable == PYTHON and sys.flags.isolated == 1
         and sys.dont_write_bytecode and sys.pycache_prefix == "/dev/null",
         "INTERPRETER_FLAGS")
    return {"map_sha256": MAP_SHA, "control_sha256": CONTROL_SHA,
            "source_sha256": control["files"], "python_sha256": control["python_sha256"]}


def router_task(task_id, key):
    with router_readonly() as db:
        if db is None:
            return {"ledger_present": False, "record_present": False,
                    "absence_scope": "original local path only; no historical or cloud absence inference"}
        row = db.execute("""SELECT request_id,digest,provider,account,state,lease_until,
            length(data) AS data_bytes FROM jobs WHERE request_id=?""", (task_id,)).fetchone()
        if row is None:
            return {"ledger_present": True, "record_present": False,
                    "absence_scope": "one original request_id in one read transaction"}
        need(row["provider"] == "colab" and row["account"] == "qiqian", "ROUTER_TASK_ACCOUNT_CONFLICT")
        need(type(row["data_bytes"]) is int and 0 <= row["data_bytes"] <= 1048576, "ROUTER_RECORD_CAP")
        raw = db.execute("SELECT data FROM jobs WHERE request_id=?", (task_id,)).fetchone()[0].encode()
        need(len(raw) <= 1048576, "ROUTER_UTF8_CAP")
        data = parse(raw)
        need(data.get("request_id") == task_id and data.get("provision_key") == key
             and data.get("provider") == "colab" and data.get("account") == "qiqian",
             "ROUTER_TASK_IDENTITY")
        fields = {name: data.get(name) for name in (
            "request_id", "digest", "state", "provision_key", "provider_request_id",
            "adapter_job_id", "lease_until", "created_at", "updated_at")}
        fields["effect_stages"] = sorted(data.get("effects", {}))
        fields["record_sha256"] = sha(raw)
        return {"ledger_present": True, "record_present": True, "original": fields,
                "fresh_allocation_permitted_by_this_observer": False}


def main():
    global DISPATCH
    result = {"schema": SCHEMA, "complete": False, "first_error": None,
              "provider_calls": 0, "auth_calls": 0, "allocation_calls": 0,
              "bind_calls": 0, "ledger_writes_requested": 0,
              "dispatch_authorized": False, "repeat_old_request_authorized": False}
    code = 1
    try:
        raw = sys.stdin.buffer.read(8193)
        need(len(raw) <= 8192, "REQUEST_CAP")
        request = parse(raw)
        need(type(request) is dict and set(request) == {"schema", "task_id", "resource_profile"}
             and request["schema"] == "hepta.qiqian.colab-task-preflight-request.v1", "REQUEST_SCHEMA")
        task = request["task_id"]
        need(type(task) is str and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", task), "TASK_ID")
        profile = request["resource_profile"]
        need(profile in ("legacy-600s-32m-v1", "research-3600s-128m-v1",
             "public-ml-600s-work1g-art32m-v1", "private-ml-cpu600-as16g-art96m-v1",
             "private-owned-encoder-cpu1560-as16g-art96m-v1"), "RESOURCE_PROFILE")
        key = "hc-" + sha(task.encode())[:40]
        result["task_id"], result["provision_key"] = task, key
        result["resource_profile"] = profile
        DISPATCH = bootstrap()
        result["source_before"] = source_gate(key, profile)
        cfg_raw = DISPATCH._read_file(HOME_PATH / ".config/hepta-colab/accounts.json",
                                      private=True, limit=262144)
        cfg = parse(cfg_raw)
        DISPATCH._account(cfg, "qiqian")
        entry = cfg["accounts"]["qiqian"]
        root = DISPATCH._absolute(entry["state_dir"])
        name = sha(key.encode()) + ".json"
        journal_path = root / "bootstrap/provisioning" / name
        profile_path = root / "profiles" / name
        journal, record = file_state(journal_path, 65536)
        result["journal"] = journal
        result["profile"], profile_record = file_state(profile_path, 65536)
        if record is not None:
            need(type(record) is dict and record.get("schema") == 1 and record.get("key") == key
                 and type(record.get("account_email")) is str
                 and record["account_email"].casefold() == entry["email"].casefold(), "PROVISION_IDENTITY")
            intent = record.get("intent")
            need(type(intent) is dict and intent.get("kind") == "cpu"
                 and intent.get("accelerator") == "NONE" and intent.get("shape") == "standard",
                 "ORIGINAL_CPU_INTENT_CONFLICT")
            stored_profile = intent.get("resource_profile", "legacy-600s-32m-v1")
            need(stored_profile == profile, "ORIGINAL_RESOURCE_PROFILE_CONFLICT")
            result["journal"]["original"] = {n: record.get(n) for n in (
                "key", "phase", "endpoint", "owned_runtime", "owned_kernel",
                "runtime_submit_attempts", "kernel_submit_attempts", "kernel_id",
                "client_session_id", "server_session_id", "profile_path", "profile_hash",
                "resource_contract", "bound_resource_contract_sha256", "jobs_state_dir")}
            result["journal"]["same_task_allocation_evidence"] = (
                record.get("phase") in ("runtime_ready", "kernel_ready", "bound")
                and record.get("owned_runtime") is True
                and type(record.get("runtime_submit_attempts")) is int
                and record["runtime_submit_attempts"] == 1)
        if profile_record is not None:
            need(type(profile_record) is dict and record is not None, "ORPHAN_TASK_PROFILE")
            need(record.get("profile_path") == str(profile_path), "PROFILE_PATH")
            result["profile"]["scope"] = "metadata existence only; original binder must validate Profile and resources"
            result["profile"]["endpoint"] = profile_record.get("endpoint")
            result["profile"]["kernel_id"] = profile_record.get("kernel_id")
            result["profile"]["session_id"] = profile_record.get("session_id")
        result["router"] = router_task(task, key)
        result["source_after"] = source_gate(key, profile)
        result["journal_after"], unused = file_state(journal_path, 65536)
        result["profile_after"], unused = file_state(profile_path, 65536)
        need(result["source_before"] == result["source_after"]
             and sha(DISPATCH._read_file(HOME_PATH / ".config/hepta-colab/accounts.json",
                                        private=True, limit=262144)) == sha(cfg_raw),
             "SOURCE_OR_ACCOUNT_CONFIGURATION_CHANGED")
        result["journal_changed"] = {k: v for k, v in journal.items() if k != "original" and k != "same_task_allocation_evidence"} != result["journal_after"]
        result["profile_changed"] = {k: v for k, v in result["profile"].items() if k not in ("endpoint", "kernel_id", "session_id")} != result["profile_after"]
        result["new_local_key_observed"] = (
            record is None and profile_record is None and not result["router"]["record_present"]
            and not result["journal_changed"] and not result["profile_changed"])
        result["requires_original_identity_observation"] = not result["new_local_key_observed"]
        result["account_identity_sha256"] = sha(entry["email"].casefold().encode())
        result["complete"] = True
        code = 0
    except BaseException as exc:
        value = str(exc) if isinstance(exc, CheckError) else getattr(exc, "code", None)
        result["first_error"] = {"type": type(exc).__name__,
            "code": value if type(value) is str and re.fullmatch(r"[A-Z0-9_]{1,96}", value)
                    else "LOCAL_PREFLIGHT_FAILED"}
    result["elapsed_seconds"] = time.monotonic() - BEGAN
    raw = canonical(result)
    if len(raw) > 65536:
        raw = canonical({"schema": SCHEMA, "complete": False, "first_error": {"code": "OUTPUT_CAP"},
                         "allocation_calls": 0, "bind_calls": 0, "dispatch_authorized": False})
        code = 1
    sys.stdout.write(raw.decode() + "\n")
    sys.stdout.flush()
    return code


if __name__ == "__main__":
    raise SystemExit(main())
