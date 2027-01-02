"""Control-only regression using original R2 snapshots and ordinary directories.

No systemd service, official compiler, model, or native code is executed.
Permission failures are explicit injected cases; reader namespace fixtures are
synthetic and never replace the original R2 evidence.
"""
import ast, copy, errno, hashlib, json, os, resource, shutil, signal, stat, sys
import tempfile, time, traceback, types
from pathlib import Path

START = time.monotonic()
OUT = None
RECORDS = []
CHECKS = 0
MOCK_STOPS = 0
CASE_NAMES = """
original_R2_rejects_actual_terminal
running_original_nonempty
terminal_removed_held_directory
terminal_present_empty_original
terminal_still_populated_rejected
running_empty_property_rejected
running_foreign_path_rejected
terminal_foreign_path_rejected
new_invocation_rejected
missing_invocation_rejected
foreign_unit_rejected
foreign_description_rejected
changed_exec_pid_rejected
terminal_main_pid_nonzero_rejected
terminal_inactive_rejected
terminal_wrong_substate_rejected
terminal_wrong_exit_class_rejected
terminal_nonzero_status_rejected
terminal_failed_result_rejected
terminal_not_loaded_rejected
terminal_not_retained_rejected
pidfd_not_exited_rejected
original_capture_missing_rejected
held_fd_replaced_rejected
directory_path_reused_rejected
directory_renamed_rejected
directory_symlink_rejected
event_symlink_rejected
event_fifo_rejected_without_block
missing_event_rejected
duplicate_population_rejected
invalid_population_rejected
event_over4096_rejected
injected_event_EPERM_rejected
injected_path_EPERM_rejected
event_path_replaced_during_read_rejected
event_changed_during_read_rejected
directory_replaced_during_read_rejected
reader_unknown_rejected
reader_changed_capture_inode_rejected
reader_missing_deleted_link_rejected
reader_removed_with_present_path_rejected
reader_populated_record_rejected
reader_duplicate_event_rejected
reader_event_identity_mismatch_rejected
foreign_invocation_never_mock_stopped
changed_terminal_never_mock_stopped
bound_empty_property_mock_stop
bound_nonempty_property_mock_stop
""".split()


def need(v, message):
    global CHECKS
    CHECKS += 1
    if not v:
        raise ValueError(message)


def pin(b):
    return {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}


def strict(raw):
    def pairs(rows):
        d = {}
        for k, v in rows:
            need(k not in d, "duplicate JSON key")
            d[k] = v
        return d
    def bad(v):
        raise ValueError("nonfinite JSON")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)


def read(p, cap=1 << 20):
    before = p.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_size <= cap, "bounded regular input")
    key = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    with os.fdopen(fd, "rb") as f:
        need(key(os.fstat(f.fileno())) == key(before), "original input descriptor")
        raw = f.read(cap + 1)
        need(len(raw) == before.st_size and f.read(1) == b"", "complete input EOF")
        need(key(os.fstat(f.fileno())) == key(before), "unchanged descriptor")
    need(key(p.lstat()) == key(before), "unchanged input path")
    return raw


def write(p, obj):
    raw = (json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    with p.open("xb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    return pin(raw)


def properties(raw):
    out = {}
    for line in raw.decode("ascii").splitlines():
        k, sep, v = line.partition("=")
        need(sep and k not in out, "original systemctl property")
        out[k] = v
    return out


def extract(raw, names, namespace):
    selected = [x for x in ast.parse(raw).body if isinstance(x, ast.FunctionDef) and x.name in names]
    need({x.name for x in selected} == set(names) and len(selected) == len(names), "exact control functions")
    exec(compile(ast.Module(body=selected, type_ignores=[]), "<frozen-control>", "exec"), namespace)
    return namespace


def reject(fn, expected=None):
    try:
        fn()
    except (ValueError, OSError) as exc:
        if expected:
            need(isinstance(exc, expected), "specific expected rejection class")
        return {"type": type(exc).__name__, "message": str(exc), "errno": getattr(exc, "errno", None)}
    raise AssertionError("expected control rejection did not occur")


def emit(detail):
    row = {"ordinal": len(RECORDS), "name": CASE_NAMES[len(RECORDS)], "passed": True, "detail": detail}
    RECORDS.append(row)
    with (OUT / "CASE_RECORDS.jsonl").open("ab") as f:
        f.write((json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n").encode())
        f.flush(); os.fsync(f.fileno())


class OSProxy:
    def __init__(self, overrides):
        self.overrides = overrides
    def __getattr__(self, name):
        return self.overrides.get(name, getattr(os, name))


class DeniedPath:
    def __init__(self, real):
        self.real = real
    def __str__(self):
        return str(self.real)
    def lstat(self):
        raise PermissionError(errno.EPERM, "injected original path permission denial")


class MutatingRead:
    def __init__(self, f, mutate):
        self.f, self.mutate, self.done = f, mutate, False
    def __enter__(self):
        self.f.__enter__(); return self
    def __exit__(self, *a):
        return self.f.__exit__(*a)
    def fileno(self):
        return self.f.fileno()
    def read(self, n):
        raw = self.f.read(n)
        if not self.done:
            self.done = True
            self.mutate()
        return raw


class Fixture:
    def __init__(self, source, before, after):
        self.top = Path(tempfile.mkdtemp(prefix="case-", dir=OUT))
        self.root = self.top / "original"; self.root.mkdir()
        (self.root / "cgroup.events").write_text("populated 0\nfrozen 0\n")
        self.before, self.after = copy.deepcopy(before), copy.deepcopy(after)
        self.state = {"unit": before["Id"][:-8], "description": before["Description"],
                      "cgroup": before["ControlGroup"], "invocation": before["InvocationID"],
                      "unit_before": copy.deepcopy(before), "main_pidfd_exited": True}
        self.ns = {"C": types.SimpleNamespace(need=need), "STATE": self.state, "CGFD": None,
                   "STOP_ATTEMPTED": False, "Path": Path, "os": os, "stat": stat}
        extract(source, ["identity", "group_root", "directory_info", "directory_key",
                        "capture_original_cgroup", "group_events", "stop_original"], self.ns)
        self.ns["group_root"] = lambda: self.root
        self.ns["capture_original_cgroup"]()
    def __enter__(self):
        return self
    def __exit__(self, *args):
        if self.ns["CGFD"] is not None:
            os.close(self.ns["CGFD"]); self.ns["CGFD"] = None
        shutil.rmtree(self.top)
    def terminal(self, value=None):
        self.ns["identity"](self.after if value is None else value, permit_empty=True, label="original_terminal_0")
        return self.state["cgroup_observations"][-1]
    def remove(self):
        (self.root / "cgroup.events").unlink(); self.root.rmdir()
    def mock_stop(self, latest):
        self.state["unit_after_main"] = copy.deepcopy(self.after)
        stopped = dict(self.after, ActiveState="inactive", SubState="dead", LoadState="not-found",
                       InvocationID="", ControlGroup="")
        calls = []
        def show(label):
            return copy.deepcopy(latest if label == "pre_stop_identity" else stopped)
        def command(argv, label, seconds):
            global MOCK_STOPS
            need(label == "stop_original_service" and seconds == 8 and
                 argv == ["/mock/sudo", "-n", "--", "/mock/systemctl", "stop",
                          self.state["unit"] + ".service"], "only original mock stop target")
            MOCK_STOPS += 1; calls.append(argv)
            if self.root.exists():
                self.remove()
            return {"exit_code": 0}, b"", b""
        self.ns.update(show=show, command=command, tool=lambda n: "/mock/" + n)
        return calls


def synthetic_reader_record(f, row):
    # Explicit namespace-only test projection. These are not original cgroup
    # records and are not used by any numerical/native acceptance.
    cap, r = copy.deepcopy(f.state["cgroup_capture"]), copy.deepcopy(row)
    real, virtual = str(f.root), "/sys/fs/cgroup" + f.state["cgroup"]
    cap["filesystem_path"] = cap["fd_link"] = virtual
    r["filesystem_path"] = virtual
    for k in ("fd_link_before", "fd_link_after"):
        need(r[k] in (real, real + " (deleted)"), "namespace-only mechanical projection")
        r[k] = virtual + r[k][len(real):]
    return r, cap, f.state["cgroup"]


def main():
    global OUT
    resource.setrlimit(resource.RLIMIT_CPU, (10, 12))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 << 20, 8 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGALRM, signal.SIG_DFL)
    signal.signal(signal.SIGXCPU, signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGALRM, signal.SIGXCPU})
    signal.alarm(30)
    pp = Path(sys.argv[1]); protocol_raw = read(pp)
    need(pin(protocol_raw)["sha256"] == sys.argv[2], "fixed protocol")
    protocol = strict(protocol_raw); pins = protocol["files"]
    need(protocol["expected_cases"] == CASE_NAMES, "complete frozen case set")
    need({p.name for p in pp.parent.iterdir()} == set(pins) | {pp.name}, "closed input directory")
    data = {}
    for name, wanted in pins.items():
        data[name] = read(pp.parent / name); need(pin(data[name]) == wanted, "all fixed input bytes")
    need(pin(read(Path(__file__))) == pins["regress_terminal_identity.py"], "exact executed driver")
    exe = Path(sys.executable).resolve(); env = protocol["python"]
    need(str(exe) == env["resolved_path"] and pin(read(exe, 64 << 20)) == env["binary"] and
         sys.version == env["version"] and sys.platform == "linux", "actual frozen interpreter")
    need(sys.flags.isolated == 1 and sys.flags.no_site == 1 and sys.dont_write_bytecode,
         "isolated no-site no-bytecode")
    OUT = Path(protocol["output"]); OUT.mkdir(mode=0o700)
    write(OUT / "INTENT.json", {"protocol": pin(protocol_raw), "cases": 49,
                               "native_calls": 0, "official_calls": 0, "systemd_commands": 0})
    old, new = data["ORIGINAL_LAUNCH_R2.py"], data["launch_repaired.py"]
    reader, old_reader = data["reader_repaired.py"], data["ORIGINAL_READER_R2.py"]
    marker = b"    final_raw = bounded("
    need(old_reader[old_reader.index(marker):] == reader[reader.index(marker):],
         "entire numerical reader suffix unchanged")
    before = properties(data["ACTUAL_R2_RUNNING.stdout"])
    after = properties(data["ACTUAL_R2_TERMINAL.stdout"])
    need(before["ControlGroup"] and not after["ControlGroup"] and
         before["InvocationID"] == after["InvocationID"] and
         before["MainPID"] == after["ExecMainPID"] and after["MainPID"] == "0" and
         after["ExecMainCode"] == "1" and after["ExecMainStatus"] == "0" and
         after["Result"] == "success" and after["ActiveState"] == "active" and
         after["SubState"] == "exited", "exact actual R2 failure boundary")
    check_reader = extract(reader, ["check_cgroup_observation"], {"need": need})["check_cgroup_observation"]
    def F():
        return Fixture(new, before, after)
    def audit(f, row):
        v = synthetic_reader_record(f, row); check_reader(*v); return v
    with F() as f:
        old_ns = extract(old, ["identity"], {"C": types.SimpleNamespace(need=need),
                                            "STATE": copy.deepcopy(f.state)})
        emit(reject(lambda: old_ns["identity"](after), ValueError))
    with F() as f:
        f.ns["identity"](before); emit({"running_original_accepted": True})
    with F() as f:
        f.remove(); row = f.terminal(); audit(f, row)
        emit({"mode": row["mode"], "reader_accepted": True})
    with F() as f:
        row = f.terminal(); audit(f, row)
        emit({"mode": row["mode"], "reader_accepted": True})
    with F() as f:
        (f.root / "cgroup.events").write_text("populated 1\nfrozen 0\n")
        emit(reject(f.terminal, ValueError))
    with F() as f:
        emit(reject(lambda: f.ns["identity"](dict(before, ControlGroup="")), ValueError))
    with F() as f:
        emit(reject(lambda: f.ns["identity"](dict(before, ControlGroup="/system.slice/foreign.service")), ValueError))
    mutations = [
        ("ControlGroup", "/system.slice/foreign.service"), ("InvocationID", "f" * 32),
        ("InvocationID", ""), ("Id", "foreign.service"), ("Description", "foreign"),
        ("ExecMainPID", str(int(before["MainPID"]) + 1)), ("MainPID", before["MainPID"]),
        ("ActiveState", "inactive"), ("SubState", "running"), ("ExecMainCode", "2"),
        ("ExecMainStatus", "1"), ("Result", "failed"), ("LoadState", "not-found"),
        ("RemainAfterExit", "no")]
    for key, value in mutations:
        with F() as f:
            emit(reject(lambda: f.terminal(dict(after, **{key: value})), ValueError))
    with F() as f:
        f.state["main_pidfd_exited"] = False; emit(reject(f.terminal, ValueError))
    with F() as f:
        del f.state["cgroup_capture"]; emit(reject(f.terminal, ValueError))
    with F() as f:
        os.close(f.ns["CGFD"]); other = f.top / "other"; other.mkdir()
        f.ns["CGFD"] = os.open(other, os.O_RDONLY | os.O_DIRECTORY)
        emit(reject(f.terminal, ValueError))
    with F() as f:
        f.root.rename(f.top / "old"); f.root.mkdir()
        (f.root / "cgroup.events").write_text("populated 0\n")
        emit(reject(f.terminal, ValueError))
    with F() as f:
        f.root.rename(f.top / "renamed"); emit(reject(f.terminal, ValueError))
    with F() as f:
        moved = f.top / "moved"; f.root.rename(moved); f.root.symlink_to(moved, target_is_directory=True)
        emit(reject(f.terminal, ValueError))
    with F() as f:
        event = f.root / "cgroup.events"; event.unlink()
        target = f.top / "target"; target.write_text("populated 0\n"); event.symlink_to(target)
        emit(reject(f.terminal, ValueError))
    with F() as f:
        event = f.root / "cgroup.events"; event.unlink(); os.mkfifo(event)
        emit(reject(f.terminal, ValueError))
    with F() as f:
        (f.root / "cgroup.events").unlink(); emit(reject(f.terminal, FileNotFoundError))
    for event in ("populated 0\npopulated 1\n", "populated 2\n", "x" * 4097):
        with F() as f:
            (f.root / "cgroup.events").write_text(event); emit(reject(f.terminal, ValueError))
    with F() as f:
        def denied_open(path, *a, **kw):
            if path == "cgroup.events":
                raise PermissionError(errno.EPERM, "injected cgroup.events permission denial")
            return os.open(path, *a, **kw)
        f.ns["os"] = OSProxy({"open": denied_open})
        emit(reject(f.terminal, PermissionError))
    with F() as f:
        f.ns["group_root"] = lambda: DeniedPath(f.root)
        emit(reject(f.terminal, PermissionError))
    for kind in ("event_path", "event_bytes", "directory_path"):
        with F() as f:
            def mutate():
                if kind == "event_path":
                    (f.root / "cgroup.events").rename(f.top / "old_event")
                    (f.root / "cgroup.events").write_text("populated 0\n")
                elif kind == "event_bytes":
                    (f.root / "cgroup.events").write_text("populated 0\nfrozen 0\n\n")
                else:
                    f.root.rename(f.top / "old_directory"); f.root.mkdir()
                    (f.root / "cgroup.events").write_text("populated 0\n")
            f.ns["os"] = OSProxy({"fdopen": lambda fd, mode: MutatingRead(os.fdopen(fd, mode), mutate)})
            emit(reject(f.terminal, ValueError))
    for kind in ("unknown", "capture_inode", "deleted_link", "present_path",
                 "populated", "duplicate", "event_identity"):
        with F() as f:
            if kind in ("deleted_link", "present_path"):
                f.remove()
            row, cap, path = synthetic_reader_record(f, f.terminal())
            if kind == "unknown":
                row["status"] = "unknown"
            elif kind == "capture_inode":
                cap["directory"]["inode"] += 1
            elif kind == "deleted_link":
                row["fd_link_after"] = cap["filesystem_path"]
            elif kind == "present_path":
                row["path_after"] = copy.deepcopy(cap["directory"])
            elif kind == "populated":
                row["raw"] = "populated 1\n"; row["values"] = {"populated": "1"}
            elif kind == "duplicate":
                row["raw"] += "populated 0\n"
            else:
                row["event_file_after"][1] += 1
            emit(reject(lambda: check_reader(row, cap, path), ValueError))
    with F() as f:
        calls = f.mock_stop(dict(after, InvocationID="f" * 32))
        detail = reject(f.ns["stop_original"], ValueError)
        need(calls == [], "foreign invocation cannot issue a stop")
        emit(detail)
    with F() as f:
        calls = f.mock_stop(dict(after, ControlGroup=before["ControlGroup"], ExecMainPID="999999"))
        detail = reject(f.ns["stop_original"], ValueError)
        need(calls == [], "changed retained identity cannot issue a stop")
        emit(detail)
    for empty in (True, False):
        with F() as f:
            latest = dict(after, ControlGroup="" if empty else before["ControlGroup"])
            calls = f.mock_stop(latest)
            f.ns["stop_original"]()
            need(len(calls) == 1 and f.state["systemd_scope_closed"] is True and
                 f.state["cgroup_observed_empty"] is True, "one bound mock stop and group closure")
            audit(f, f.state["cgroup_after_stop"])
            emit({"mock_commands": len(calls), "actual_systemd_commands": 0,
                  "mode": f.state["cgroup_after_stop"]["mode"]})
    need(len(RECORDS) == len(CASE_NAMES) == 49 and MOCK_STOPS == 2, "all49 cases and two mock stops")
    for name, expected in pins.items():
        need(pin(read(pp.parent / name)) == expected, "all sources and original snapshots unchanged")
    need(pin(read(pp)) == pin(protocol_raw) and
         {p.name for p in pp.parent.iterdir()} == set(pins) | {pp.name},
         "protocol and closed input namespace unchanged")
    need(not any(n == "hepta" or n.startswith("hepta.") for n in sys.modules), "no official imports")
    result = {"schema": "fee-act.actions-terminal-identity-regression.r0", "status": "passed",
              "cases": 49, "passed_cases": 49, "checks": CHECKS,
              "case_records": pin(read(OUT / "CASE_RECORDS.jsonl")),
              "protocol": pin(protocol_raw), "input_pins": pins,
              "original_R2_actual_control_snapshots": 2,
              "actual_cgroup_kernel_lifecycle_tests": 0,
              "ordinary_directory_lifecycle_cases": True,
              "permission_errors_are_explicit_injected_cases": True,
              "reader_namespace_cases_are_synthetic_control_fixtures": True,
              "mock_stop_commands": 2, "actual_systemd_commands": 0,
              "official_imports": 0, "official_function_calls": 0, "native_calls": 0,
              "samples": 0, "fits": 0, "R2_workflow_failure_unchanged": True,
              "numerical_reader_suffix_byte_identical": True,
              "CPU_seconds": time.process_time(), "wall_seconds": time.monotonic() - START}
    rp = write(OUT / "RESULT.json", result)
    write(OUT / "CLOSED.json", {"schema": "fee-act.terminal-regression-closed.r0", "result": rp})
    fd = os.open(OUT, os.O_RDONLY | os.O_DIRECTORY); os.fsync(fd); os.close(fd)
    need(time.monotonic() - START < 30, "complete regression wall bound")
    print(json.dumps({"status": "passed", "cases": 49, "result": rp,
                      "official_calls": 0, "native_calls": 0}, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except BaseException as exc:
        if OUT is not None:
            try:
                write(OUT / "FAILURE.json", {"type": type(exc).__name__, "message": str(exc),
                      "traceback": traceback.format_exc(), "completed_cases": len(RECORDS),
                      "official_calls": 0, "native_calls": 0})
            except BaseException:
                pass
        traceback.print_exc()
        raise SystemExit(1)
