"""Bounded local evidence and first-error-preserving IO for CPU600 closure.

No scientific ledger write, provider execution, implicit retry or deletion.
The original manager lock and SQLite writer reservation remain held across any
authorized resource mutation. SQLite content is never modified by this module.
"""
from contextlib import contextmanager
from contextvars import ContextVar
import fcntl
import os
from pathlib import Path
import pwd
import re
import sqlite3
import stat
import time
import uuid
import cpu600_stage_current_contract_v2 as c

_FAILURES = ContextVar("cpu600_maintenance_failures", default=None)


@contextmanager
def capture_failures():
    rows = []
    token = _FAILURES.set(rows)
    try:
        yield rows
    finally:
        _FAILURES.reset(token)


class Errors:
    def __init__(self):
        self.primary = None
        self.traceback = None
        self.failures = []

    def add(self, stage, exc, cleanup=False):
        if self.primary is None:
            self.primary, self.traceback = exc, exc.__traceback__
        row = {"stage": stage, "cleanup": cleanup, "error": c.error_type(exc)}
        self.failures.append(row)
        shared = _FAILURES.get()
        if shared is not None:
            shared.append(row)

    def clean(self, stage, call):
        try:
            return call()
        except BaseException as exc:
            self.add(stage, exc, True)
            return None

    def raise_first(self):
        if self.primary is not None:
            raise self.primary.with_traceback(self.traceback)


class Budget:
    def __init__(self):
        self.start = time.monotonic()
        self.read_bytes = self.write_bytes = self.provider_calls = 0
        self.reads, self.writes, self.write_attempts = [], [], []
        self.provider_steps, self.endpoint_observations, self.present_checks = [], [], []
        self.failure_events = _FAILURES.get()

    def charge(self, name, amount):
        c.need(type(amount) is int and amount >= 0, "BUDGET_AMOUNT")
        c.need(time.monotonic() - self.start <= c.LIMITS["seconds"], "DEADLINE")
        c.need(name in ("read_bytes", "write_bytes", "provider_calls"), "BUDGET_KIND")
        used = getattr(self, name)
        c.need(used + amount <= c.LIMITS[name], "BUDGET_" + name.upper())
        setattr(self, name, used + amount)

    def public(self):
        return {"elapsed_seconds": time.monotonic() - self.start,
                "read_bytes": self.read_bytes, "write_bytes": self.write_bytes,
                "provider_calls": self.provider_calls, "reads": self.reads,
                "writes": self.writes, "write_attempts": self.write_attempts,
                "provider_steps": self.provider_steps,
                "endpoint_observations": self.endpoint_observations,
                "present_checks": self.present_checks,
                "failure_events": self.failure_events,
                "count_scope": "precharged read/write allowances and high-level provider calls; completed read rows carry actual bytes",
                "excluded_internal_work": ["SDK auth and HTTP internals",
                    "dispatcher closure/interpreter reads", "SQLite page IO"],
                "deadline_kind": "cooperative; outer process timeout remains necessary"}


def metadata(info):
    return [info.st_dev, info.st_ino, info.st_mode, info.st_uid, info.st_gid,
            info.st_nlink, info.st_size, info.st_mtime_ns, info.st_ctime_ns]


def private_regular(info, cap):
    c.need(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()
           and info.st_nlink == 1 and not info.st_mode & 0o077
           and 0 <= info.st_size <= cap, "PRIVATE_REGULAR_FILE_REQUIRED")


def read_file(api, path, cap, budget, *, allow_absent=False, private=True):
    path = Path(path)
    errors = Errors()
    parent = source = None
    raw = result = None
    absent = False
    try:
        parent, name = api._open_status_parent(str(path))
        try:
            source = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC,
                             dir_fd=parent)
        except FileNotFoundError:
            if not allow_absent:
                raise
            absent = True
        if not absent:
            before = os.fstat(source)
            if private:
                private_regular(before, cap)
            else:
                c.need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                       and not before.st_mode & 0o022 and 0 <= before.st_size <= cap,
                       "SOURCE_REGULAR_FILE_REQUIRED")
            chunks, remaining = [], before.st_size
            while remaining:
                size = min(65536, remaining)
                budget.charge("read_bytes", size)
                chunk = os.read(source, size)
                c.need(0 < len(chunk) <= size, "FILE_READ_SHORT_OR_INVALID")
                chunks.append(chunk)
                remaining -= len(chunk)
            budget.charge("read_bytes", 1)
            c.need(os.read(source, 1) == b"", "FILE_GREW")
            after = os.fstat(source)
            named = os.stat(name, dir_fd=parent, follow_symlinks=False)
            c.need(metadata(before) == metadata(after) == metadata(named), "FILE_IDENTITY_CHANGED")
            raw = b"".join(chunks)
            result = {"path": str(path), "bytes": len(raw), "sha256": c.digest(raw),
                      "metadata": metadata(before)}
    except BaseException as exc:
        errors.add("read_file", exc)
    finally:
        if source is not None:
            errors.clean("read_file.source.close", lambda: os.close(source))
        if parent is not None:
            errors.clean("read_file.parent.close", lambda: os.close(parent))
    errors.raise_first()
    if absent:
        return None, None
    budget.reads.append(result)
    return raw, result


def private_directory(api, path):
    path = Path(path)
    errors, parent, directory = Errors(), None, None
    try:
        c.need(path.is_absolute() and len(str(path)) <= 4096
               and path.name not in ("", ".", "..") and "\x00" not in str(path),
               "PRIVATE_DIRECTORY_PATH")
        # The status guard admits file leaves, not existing directories. Use
        # its unchanged ancestor checks with a probe that is never created.
        parent, _ = api._open_status_parent(str(path.parent / ".cpu600-validation"))
        name = path.name
        try:
            os.mkdir(name, 0o700, dir_fd=parent)
        except FileExistsError:
            pass
        directory = os.open(name, os.O_RDONLY | os.O_DIRECTORY |
                            os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=parent)
        info = os.fstat(directory)
        c.need(stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid()
               and not info.st_mode & 0o077, "PRIVATE_DIRECTORY_REQUIRED")
        named = os.stat(name, dir_fd=parent, follow_symlinks=False)
        c.need(metadata(info)[:5] == metadata(named)[:5], "PRIVATE_DIRECTORY_CHANGED")
    except BaseException as exc:
        errors.add("private_directory", exc)
    finally:
        if directory is not None:
            errors.clean("private_directory.directory.close", lambda: os.close(directory))
        if parent is not None:
            errors.clean("private_directory.parent.close", lambda: os.close(parent))
    errors.raise_first()
    return path


def write_json(api, path, value, budget, *, expected=None):
    data = c.canonical(value) + b"\n"
    c.need(len(data) <= c.LIMITS["json_bytes"], "JSON_WRITE_CAP")
    budget.charge("write_bytes", len(data))
    errors, parent, output = Errors(), None, None
    temp = ".cpu600-" + uuid.uuid4().hex
    made = False
    attempt = {"path": str(path), "bytes": len(data), "sha256": c.digest(data),
               "successful_write_bytes": 0, "data_fsynced": False,
               "published": False, "parent_fsynced": False, "descriptor": None}
    budget.write_attempts.append(attempt)
    try:
        parent, name = api._open_status_parent(str(path))
        if expected is not None:
            info = os.stat(name, dir_fd=parent, follow_symlinks=False)
            c.need(metadata(info) == expected["metadata"], "WRITE_COMPARE_AND_SWAP_CHANGED")
        output = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                         os.O_NOFOLLOW | os.O_CLOEXEC, 0o600, dir_fd=parent)
        made = True
        while attempt["successful_write_bytes"] < len(data):
            offset = attempt["successful_write_bytes"]
            written = os.write(output, data[offset:])
            c.need(type(written) is int and 0 < written <= len(data) - offset,
                   "WRITE_RETURN_INVALID")
            attempt["successful_write_bytes"] += written
        os.fsync(output)
        attempt["data_fsynced"] = True
        errors.clean("write_json.output.close", lambda: os.close(output))
        output = None
        errors.raise_first()
        if expected is None:
            os.link(temp, name, src_dir_fd=parent, dst_dir_fd=parent, follow_symlinks=False)
        else:
            c.need(metadata(os.stat(name, dir_fd=parent, follow_symlinks=False)) ==
                   expected["metadata"], "WRITE_COMPARE_AND_SWAP_CHANGED")
            os.replace(temp, name, src_dir_fd=parent, dst_dir_fd=parent)
            made = False
        attempt["published"] = True
        # Remove the temporary hard link before declaring the resulting nlink.
        if made:
            os.unlink(temp, dir_fd=parent)
            made = False
        os.fsync(parent)
        attempt["parent_fsynced"] = True
        info = os.stat(name, dir_fd=parent, follow_symlinks=False)
        private_regular(info, len(data))
        c.need(info.st_size == len(data), "WRITE_SIZE")
        attempt["descriptor"] = {"path": str(path), "bytes": len(data),
                                  "sha256": c.digest(data), "metadata": metadata(info)}
    except BaseException as exc:
        if errors.primary is not exc:
            errors.add("write_json", exc)
    finally:
        if output is not None:
            errors.clean("write_json.output.close", lambda: os.close(output))
        if made and parent is not None:
            errors.clean("write_json.temp.unlink", lambda: os.unlink(temp, dir_fd=parent))
        if parent is not None:
            errors.clean("write_json.parent.close", lambda: os.close(parent))
    errors.raise_first()
    budget.writes.append(attempt["descriptor"])
    return attempt["descriptor"]


def put_once(api, path, value, budget):
    raw, pin = read_file(api, path, c.LIMITS["json_bytes"], budget, allow_absent=True)
    if raw is not None:
        c.need(raw == c.canonical(value) + b"\n", "CREATE_ONLY_CONFLICT")
        return pin
    return write_json(api, path, value, budget)


@contextmanager
def file_lock(api, path):
    errors, parent, fd = Errors(), None, None
    try:
        parent, name = api._open_status_parent(str(path))
        fd = os.open(name, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW |
                     os.O_NONBLOCK | os.O_CLOEXEC, 0o600, dir_fd=parent)
        private_regular(os.fstat(fd), 1048576)
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    except BaseException as exc:
        errors.add("file_lock", exc)
    finally:
        if fd is not None:
            errors.clean("file_lock.close", lambda: os.close(fd))
        if parent is not None:
            errors.clean("file_lock.parent.close", lambda: os.close(parent))
    errors.raise_first()


def manager_lock(api, journal):
    return file_lock(api, journal.root / "bootstrap.lock")


def worker_ended(job, budget, proc=Path("/proc")):
    pid, ticks = job.get("worker_pid"), job.get("worker_start_ticks")
    c.need(type(pid) is int and pid > 0 and type(ticks) is str and ticks.isdigit(),
           "ORIGINAL_WORKER_IDENTITY_REQUIRED")
    errors, fd, absent, raw = Errors(), None, False, None
    try:
        try:
            fd = os.open(str(proc / str(pid) / "stat"), os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        except FileNotFoundError:
            absent = True
        if not absent:
            budget.charge("read_bytes", 8193)
            raw = os.read(fd, 8193)
            c.need(len(raw) <= 8192 and b")" in raw, "WORKER_STAT_INVALID")
    except BaseException as exc:
        errors.add("worker_observation", exc)
    finally:
        if fd is not None:
            errors.clean("worker_stat.close", lambda: os.close(fd))
    errors.raise_first()
    if absent:
        return {"original_pid": pid, "original_start_ticks": ticks, "observation": "PID_ABSENT_THIS_READ"}
    fields = raw.rsplit(b")", 1)[1].split()
    c.need(len(fields) > 19 and fields[19].isdigit(), "WORKER_STAT_INVALID")
    c.need(fields[19].decode() != ticks, "ORIGINAL_WORKER_STILL_PRESENT")
    return {"original_pid": pid, "original_start_ticks": ticks,
            "observation": "PID_REUSED_DIFFERENT_START_TICKS"}


@contextmanager
def database(api, path, budget, *, write_reservation):
    """No CREATE/ALTER. A writer reservation prevents concurrent dispatch."""
    path = Path(path)
    errors, parent, fd, db = Errors(), None, None, None
    try:
        parent, name = api._open_status_parent(str(path))
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=parent)
        before = os.fstat(fd)
        private_regular(before, 128 * 1024**2)
        for suffix in ("-wal", "-shm", "-journal"):
            try:
                auxiliary = os.stat(name + suffix, dir_fd=parent, follow_symlinks=False)
            except FileNotFoundError:
                continue
            private_regular(auxiliary, 128 * 1024**2)
        mode = "rw" if write_reservation else "ro"
        db = sqlite3.connect(path.as_uri() + "?mode=" + mode, uri=True,
                             isolation_level=None, timeout=1)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA synchronous=FULL")
        db.set_progress_handler(lambda: int(time.monotonic() - budget.start > c.LIMITS["seconds"]), 1000)
        db.execute("BEGIN IMMEDIATE" if write_reservation else "BEGIN")
        c.need(db.execute("PRAGMA quick_check(1)").fetchone()[0] == "ok", "DATABASE_INVALID")
        c.need((os.stat(name, dir_fd=parent, follow_symlinks=False).st_dev,
                os.stat(name, dir_fd=parent, follow_symlinks=False).st_ino) ==
               (before.st_dev, before.st_ino), "DATABASE_REPLACED")
        yield db
        after = os.stat(name, dir_fd=parent, follow_symlinks=False)
        c.need((after.st_dev, after.st_ino) == (before.st_dev, before.st_ino), "DATABASE_REPLACED")
    except BaseException as exc:
        errors.add("database", exc)
    finally:
        if db is not None:
            errors.clean("database.rollback", db.rollback)
            errors.clean("database.close", db.close)
        if fd is not None:
            errors.clean("database.fd.close", lambda: os.close(fd))
        if parent is not None:
            errors.clean("database.parent.close", lambda: os.close(parent))
    errors.raise_first()


def rows(db, table, where, arguments, cap, count):
    c.need(table in {"jobs", "events"} and where in {"job_id=?", "endpoint=?", "request_id=?"},
           "FIXED_SQL_REQUIRED")
    columns = [r[1] for r in db.execute("PRAGMA table_info(" + table + ")")]
    c.need(1 <= len(columns) <= 64 and all(re.fullmatch(r"[a-z_][a-z0-9_]*", x)
                                         for x in columns), "DATABASE_COLUMNS")
    expression = "+".join('coalesce(length(CAST("' + x + '" AS BLOB)),0)' for x in columns)
    sizes = db.execute("SELECT " + expression + " FROM " + table + " WHERE " +
                       where + " LIMIT ?", (*arguments, count + 1)).fetchall()
    c.need(len(sizes) <= count and all(type(r[0]) is int and 0 <= r[0] <= cap for r in sizes),
           "DATABASE_ROW_BYTE_CAP")
    order = " ORDER BY seq" if table == "events" else ""
    return [dict(r) for r in db.execute("SELECT * FROM " + table + " WHERE " + where +
                                      order + " LIMIT ?", (*arguments, count + 1))]


def original_rows(db, job_id, endpoint):
    tables = dict(db.execute("SELECT name,type FROM sqlite_master WHERE name IN ('jobs','events')"))
    c.need(tables == {"jobs": "table", "events": "table"}, "ORIGINAL_TABLES_REQUIRED")
    unique_columns = set()
    for index in db.execute("PRAGMA index_list(jobs)"):
        if index[2] and not index[4]:
            name = '"' + index[1].replace('"', '""') + '"'
            unique_columns.add(tuple(r[2] for r in db.execute("PRAGMA index_info(" + name + ")")))
    c.need({("job_id",), ("idempotency_key",)} <= unique_columns, "ORIGINAL_UNIQUENESS")
    malformed = db.execute("SELECT 1 FROM jobs WHERE typeof(endpoint)!='text' "
        "OR length(CAST(endpoint AS BLOB)) NOT BETWEEN 1 AND 256 "
        "OR instr(endpoint,char(0))>0 LIMIT 1").fetchone()
    c.need(malformed is None, "ORIGINAL_ENDPOINT_COLUMN_TYPE")
    jobs = rows(db, "jobs", "endpoint=?", (endpoint,), 1048576, 1)
    c.need(len(jobs) == 1 and jobs[0]["job_id"] == job_id, "ENDPOINT_HAS_OTHER_JOBS")
    events = rows(db, "events", "job_id=?", (job_id,), 8192, 256)
    c.need(4 <= len(events) <= 256, "ORIGINAL_EVENT_COUNT")
    job = c.clone(jobs[0])
    for field, limit in (("code", 262144), ("profile_json", 65536),
                         ("private_input_json", 131072), ("artifacts_json", 32768)):
        c.need(type(job.get(field)) is str and len(job[field].encode()) <= limit, "ORIGINAL_FIELD_CAP")
    for old, new in (("private_input_json", "private_input"), ("artifacts_json", "artifacts"),
                     ("profile_json", "profile"), ("receipt_json", "receipt"), ("manifest_json", "manifest")):
        value = job.pop(old)
        job[new] = c.unique(value) if value is not None else None
    names = [r["event"] for r in events]
    c.need(names[:3] == ["queued", "dispatch_claimed", "private_stage_dispatch_intent"]
           and all(x == "observation_problem" for x in names[3:]), "ORIGINAL_EVENT_PATH")
    return jobs[0], events, job


def normal_path(home, request_id):
    return Path(home) / ".local/state/hepta-compute"


def read_normal(api, request_id, budget):
    home = Path(pwd.getpwuid(os.geteuid()).pw_dir)
    path = normal_path(home, request_id) / "router.sqlite3"
    with database(api, path, budget, write_reservation=False) as db:
        data = rows(db, "jobs", "request_id=?", (request_id,), 1048576, 1)
        c.need(len(data) == 1, "ORIGINAL_NORMAL_MISSING")
        row = data[0]
        normal = c.unique(row["data"])
        c.need(all(normal[k] == row[k] for k in ("request_id", "digest", "provider", "account", "state")),
               "NORMAL_DATABASE_JOIN")
    return normal


def input_files(api, normal, budget):
    home = Path(pwd.getpwuid(os.geteuid()).pw_dir)
    directory = normal_path(home, normal["request_id"]) / "jobs" / c.digest(normal["request_id"].encode())
    expected = {"source.py": (262144, normal["intent"]["source_sha256"]),
                "private-input-manifest.json": (131072, normal["intent"]["private_input_manifest_sha256"])}
    result = {}
    for name, (cap, sha) in expected.items():
        field = "source" if name == "source.py" else "private_input_manifest"
        c.need(normal[field] == str(directory / name), "NORMAL_FIXED_INPUT_PATH")
        raw, pin = read_file(api, directory / name, cap, budget)
        c.need(pin["sha256"] == sha, "NORMAL_INPUT_CHANGED")
        result[name] = pin
    return result


def registered(api, normal, job, budget):
    # This is the unchanged normal dispatch resolver; make_plan has no exec/provider call.
    import release_dispatcher as dispatcher
    raw, pin = read_file(api, dispatcher.__file__, 65536, budget, private=False)
    c.need(pin["sha256"] == c.DISPATCHER_SHA, "DISPATCHER_SOURCE_CHANGED")
    plan = dispatcher.make_plan([normal["account"], "--provision-key", normal["provision_key"],
                                "run", "status", "--job-id", job["job_id"], "--local"])
    c.need(plan.reason == "original_runner"
           and tuple(plan.command[1:5]) == ("-I", "-B", "-X", "pycache_prefix=/dev/null"),
           "ORIGINAL_REGISTERED_RUNNER_REQUIRED")
    release = Path(plan.command[5]).parent
    pins = {}
    for name, sha in c.PINS.items():
        raw, identity = read_file(api, release / name, 262144, budget, private=False)
        c.need(identity["sha256"] == sha, "ORIGINAL_SOURCE_CHANGED")
        pins[name] = identity
    return {"release": plan.release, "reason": plan.reason, "command": list(plan.command),
            "home": plan.home, "dispatcher": pin, "source_files": pins}


def snapshot(api, manager, normal, db, budget):
    c.normal_original(normal)
    record, _ = load_manager(api, manager, normal["provision_key"], budget)
    c.need(record.get("phase") == "bound", "ORIGINAL_MANAGER_NOT_BOUND")
    bootstrap = manager.journal.root
    root = bootstrap.parent / "jobs"
    c.need(bootstrap.name == "bootstrap" and record.get("jobs_state_dir") == str(root),
           "FIXED_ACCOUNT_JOBS_ROOT")
    rawrow, events, job = original_rows(db, normal["adapter_job_id"],
                                       normal["private_input_execution"]["endpoint"])
    scope = c.scope(record, job, normal)
    profile_path = bootstrap.parent / "profiles" / (c.digest(record["key"].encode()) + ".json")
    c.need(record["profile_path"] == str(profile_path), "FIXED_PROFILE_PATH")
    raw_profile, profile_pin = read_file(api, profile_path, 65536, budget)
    profile_data = c.unique(raw_profile)
    c.need(c.exact(profile_data, job["profile"]), "PROFILE_JOB_JOIN")
    profile = api.Profile(**profile_data)
    api.resources.verify_profile(record, profile)
    c.need(profile.fingerprint == job["profile_hash"]
           and profile.state_file == str(bootstrap / "credentials/sessions.json")
           and profile.expected_account_email.casefold() == record["account_email"].casefold()
           and all(getattr(profile, k) == record[v] for k, v in (
               ("endpoint", "endpoint"), ("kernel_id", "kernel_id"),
               ("session_id", "client_session_id"), ("session_name", "session_name")))
           and job["remote_dir"] == profile.remote_root + "/" + job["job_id"], "EXACT_PROFILE_JOIN")
    continuation = root / (job["job_id"] + ".stage-continuation-v1.json")
    raw, _ = read_file(api, continuation, 1048576, budget, allow_absent=True)
    c.need(raw is None, "CONTINUATION_EFFECT_UNRESOLVED")
    sources = registered(api, normal, job, budget)
    # The existing module is byte-bound by the source family above and by the
    # unchanged control-release manifest. It performs only chain validation.
    import stage_phase_receipts as phases
    raw, pin = read_file(api, phases.__file__, 262144, budget, private=False)
    c.need(pin["sha256"] == c.PINS["stage_phase_receipts.py"], "CHAIN_DECODER_IDENTITY")
    phase_path = root / (job["job_id"] + ".stage-receipts-v1.jsonl")
    diag_path = root / (job["job_id"] + ".private-upload-error-v1.json")
    phase, phase_pin = read_file(api, phase_path, 262144, budget)
    diagnostic_raw, diag_pin = read_file(api, diag_path, 65536, budget)
    diagnostic = c.unique(diagnostic_raw)
    failure = c.failure(job, phase, diagnostic, phases)
    details = c.unique(events[3]["details_json"])
    c.need(details.get("error_code") == failure["original_primary"]["class"],
           "EVENT_PRIMARY_JOIN")
    archive = Path(job["private_input"]["archive_path"])
    c.need(archive == root / (job["job_id"] + ".private-inputs.zip"), "FIXED_LOCAL_ARCHIVE_PATH")
    _, archive_pin = read_file(api, archive, 9437184, budget)
    c.need(archive_pin["bytes"] == job["private_input"]["contract"]["archive"]["bytes"]
           and archive_pin["sha256"] == job["private_input"]["contract"]["archive"]["sha256"],
           "ORIGINAL_ARCHIVE_CHANGED")
    return {"original_normal": c.clone(normal), "original_manager": c.clone(record),
            "row": rawrow, "events": events, "job": job, "scope": scope, "failure": failure,
            "phase_text": phase.decode(), "diagnostic_text": diagnostic_raw.decode(),
            "files": {"profile": profile_pin, "phases": phase_pin,
                      "diagnostic": diag_pin, "archive": archive_pin},
            "registered": sources, "worker": worker_ended(job, budget),
            "input_files": input_files(api, normal, budget)}


def recheck(api, manager, snap, db, budget):
    row, events, job = original_rows(db, snap["job"]["job_id"], snap["job"]["endpoint"])
    c.need(c.exact(row, snap["row"]) and c.exact(events, snap["events"]), "ORIGINAL_LEDGER_CHANGED")
    record, _ = load_manager(api, manager, snap["original_manager"]["key"], budget)
    original = record[c.FIELD]["original"] if record.get("phase") == c.PHASE else record
    c.need(c.exact(original, snap["original_manager"]), "ORIGINAL_MANAGER_CHANGED")
    caps = {"profile": 65536, "phases": 262144, "diagnostic": 65536, "archive": 9437184}
    for name, pin in snap["files"].items():
        _, current = read_file(api, pin["path"], caps[name], budget)
        c.need(c.exact(current, pin), "ORIGINAL_FILE_CHANGED")
    root = manager.journal.root.parent / "jobs"
    raw, _ = read_file(api, root / (job["job_id"] + ".stage-continuation-v1.json"),
                       1048576, budget, allow_absent=True)
    c.need(raw is None, "CONTINUATION_EFFECT_UNRESOLVED")
    c.need(c.exact(input_files(api, snap["original_normal"], budget), snap["input_files"]),
           "NORMAL_INPUT_CHANGED")
    c.need(c.exact(registered(api, snap["original_normal"], job, budget), snap["registered"]),
           "REGISTERED_ORIGINAL_CHANGED")
    return worker_ended(job, budget)


def load_manager(api, manager, key, budget):
    raw, pin = read_file(api, manager.journal.path(key), 1048576, budget)
    record = c.unique(raw)
    c.need(type(record) is dict and type(record.get("schema")) is int
           and record["schema"] == 1 and record.get("key") == key,
           "ORIGINAL_MANAGER_SCHEMA")
    c.need(record["account_email"].casefold() == manager.backend.account["account_email"].casefold()
           and manager.backend.account.get("status") == "authorized", "AUTHORIZED_BOUND_ACCOUNT")
    api.resources.from_record(record)
    if record.get("phase") == c.PHASE:
        c.retained_manager(record)
    return record, pin

