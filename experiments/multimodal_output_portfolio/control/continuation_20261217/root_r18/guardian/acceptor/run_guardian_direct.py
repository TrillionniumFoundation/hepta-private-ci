"""ROOT-only DIRECT fixed-binary one-case diagnostic; not a nextest/full-core gate."""
import fcntl, hashlib, json, os, re, resource, stat, subprocess, sys, time, traceback
from pathlib import Path

ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-f60-guardian-short-tmp-v2")
SHORT = Path("/home/qian-qi/n7")
CASE = "suite::network_approval::guardian_receives_exact_trigger_for_single_network_request"
CACHE = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-f57-rog-native-v1/build_cache")
START = time.monotonic()
os.umask(0o077)

def need(ok, message):
    if not ok:
        raise RuntimeError(message)

def write_new(path, raw):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())

def save_json(name, value):
    raw = (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()
    write_new(ROOT / name, raw)
    return raw

def pin_file(expected):
    path = Path(expected["path"])
    need(path.is_absolute(), "absolute pinned source")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as f:
        a = os.fstat(f.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_size == expected["bytes"], "regular pinned size: " + str(path))
        h = hashlib.sha256()
        g = hashlib.sha1(b"blob " + str(a.st_size).encode() + b"\0") if "git_blob" in expected else None
        size = 0
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
            if g:
                g.update(block)
            size += len(block)
        b = os.fstat(f.fileno())
    attrs = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    need(all(getattr(a, k) == getattr(b, k) for k in attrs), "stable full read: " + str(path))
    need(size == expected["bytes"] and h.hexdigest() == expected["sha256"], "full SHA256: " + str(path))
    if g:
        need(g.hexdigest() == expected["git_blob"], "Git blob: " + str(path))
    return dict(path=str(path), bytes=size, sha256=h.hexdigest(),
                git_blob=g.hexdigest() if g else None, device=a.st_dev, inode=a.st_ino,
                mtime_ns=a.st_mtime_ns, ctime_ns=a.st_ctime_ns)

def output_pin(path):
    h = hashlib.sha256()
    size = 0
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            size += len(block)
            h.update(block)
    return dict(path=str(path), bytes=size, sha256=h.hexdigest(), complete_read=True)

def metrics():
    own, child = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
    v = dict(wall_seconds=time.monotonic() - START,
             self_cpu_seconds=own.ru_utime + own.ru_stime,
             waited_child_cpu_seconds=child.ru_utime + child.ru_stime,
             self_maxrss_kib=own.ru_maxrss, waited_child_maxrss_kib=child.ru_maxrss)
    lines = Path("/proc/self/cgroup").read_text().splitlines()
    groups = [x.split(":", 2)[2] for x in lines if x.startswith("0::")]
    need(len(groups) == 1 and groups[0].startswith("/") and ".." not in Path(groups[0]).parts, "cgroup v2 identity")
    group = Path("/sys/fs/cgroup" + groups[0])
    v["cgroup"] = str(group)
    v["limits"] = {k: (group / k).read_text().strip() for k in ("cpu.max", "memory.max")}
    need(v["limits"] == {"cpu.max": "400000 100000", "memory.max": "17179869184"}
         and os.getpriority(os.PRIO_PROCESS, 0) == 15, "frozen H resource limits")
    v["cgroup_observed"] = {k: (group / k).read_text().strip() for k in ("cpu.stat", "memory.current", "memory.peak")}
    return v

def temp_admission(require_capacity):
    need(SHORT.resolve(strict=True) == SHORT and ROOT.resolve(strict=True) == ROOT, "physical canonical directories")
    st = SHORT.lstat()
    need(stat.S_ISDIR(st.st_mode) and stat.S_IMODE(st.st_mode) == 0o700
         and st.st_uid == os.getuid() and st.st_dev == ROOT.stat().st_dev, "owned 0700 short physical directory")
    suffix = "/codex-linux-sandbox-proxy-4294967295-4294967295-127/proxy-route-18446744073709551615.sock"
    need(len(os.fsencode(SHORT)) + len(suffix) <= 107, "unchanged proxy path budget")
    fs = os.statvfs(SHORT)
    v = dict(path=str(SHORT), bytes=len(os.fsencode(SHORT)), worst_case_socket_bytes=len(os.fsencode(SHORT)) + len(suffix),
             available_bytes=fs.f_bavail * fs.f_frsize, available_inodes=fs.f_favail,
             mode=oct(stat.S_IMODE(st.st_mode)), device=st.st_dev, inode=st.st_ino)
    if require_capacity:
        need(v["available_bytes"] >= 16 << 30 and v["available_inodes"] >= 200000, "same private filesystem capacity admission")
    return v

def unique(pairs):
    v = {}
    for k, x in pairs:
        need(k not in v, "duplicate JSON key")
        v[k] = x
    return v

def main():
    need(len(sys.argv) == 2 and re.fullmatch(r"[0-9a-f]{64}", sys.argv[1]), "fixed whole INPUT SHA256")
    raw = sys.stdin.buffer.read((128 << 10) + 1)
    need(len(raw) <= 128 << 10 and hashlib.sha256(raw).hexdigest() == sys.argv[1], "whole fixed INPUT")
    cfg = json.loads(raw, object_pairs_hook=unique)
    need(cfg["schema"] == "hepta.f60.guardian-short-tmp-input.v1" and cfg["root"] == str(ROOT)
         and cfg["short_tmp"] == str(SHORT) and cfg["case"] == CASE, "exact diagnostic identity")
    need(ROOT.parent.resolve(strict=True) == ROOT.parent
         and SHORT.parent.resolve(strict=True) == SHORT.parent, "canonical parents")
    need(not os.path.lexists(ROOT) and not os.path.lexists(SHORT), "both new directories must be absent; no adoption or cleanup")
    ROOT.mkdir(mode=0o700, exist_ok=False)
    write_new(ROOT / "INPUT.json", raw)
    outcome = dict(schema="hepta.f60.guardian-short-tmp-result.v1", status="failed",
                   one_case_accepted=False, full_core_gate_complete=False,
                   diagnostic_kind="direct_fixed_existing_binary", nextest_invoked=False,
                   strict_TMP_only_causal_experiment=False,
                   all_23_root_cause_confirmed=False, remote_body_coverage=False,
                   production_source_writes=0, compilation_commands=0, automatic_retry=False,
                   shared_tmp_cleanup=False, manual_Rust_PID_kills=False,
                   H_final_telemetry_required=True, input_sha256=sys.argv[1])
    lease = None
    try:
        SHORT.mkdir(mode=0o700, exist_ok=False)
        outcome["tmp_before"] = temp_admission(True)
        outcome["resources_before"] = metrics()
        for k, value in cfg["environment"].items():
            need(os.environ.get(k) == value, "frozen environment: " + k)
        need(all(os.environ.get(k) == str(SHORT) for k in ("TMPDIR", "TMP", "TEMP")), "only short TMP intervention")
        need(os.environ.get("CODEX_SANDBOX") != "seatbelt"
             and "CODEX_SANDBOX_NETWORK_DISABLED" not in os.environ,
             "honor sandbox controls; never unset them to force execution")
        need(os.environ.get("CODEX_TEST_ENVIRONMENT") in (None, "local")
             and "CODEX_TEST_REMOTE_ENV" not in os.environ, "same actual local harness")
        lease = os.open(CACHE / ".hepta-native-gate.lock", os.O_RDONLY | os.O_NOFOLLOW)
        st = os.fstat(lease)
        need(stat.S_ISREG(st.st_mode) and st.st_uid == os.getuid() and st.st_nlink == 1
             and st.st_mode & 0o022 == 0, "existing owner-controlled cache lease")
        fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        outcome["before"] = [pin_file(p) for p in cfg["pins"]]
        need(len({p["path"] for p in cfg["pins"]}) == len(cfg["pins"])
             and any(p["path"] == cfg["test_binary"] for p in cfg["pins"]),
             "unique full-byte pins including the selected existing test binary")
        argv = [cfg["test_binary"], "--exact", CASE, "--nocapture"]
        need(time.monotonic() - START < 90, "no child admitted after 90s in 180s task")
        outcome["invocation"] = dict(argv=argv, cwd=cfg["cwd"], environment=cfg["environment"],
                                     test_binary=cfg["test_binary"], no_build=True, launcher="direct_libtest",
                                     nextest_invoked=False, original_full_core_gate=False)
        save_json("STARTED.json", outcome)
        out_path, err_path = ROOT / "guardian.stdout", ROOT / "guardian.stderr"
        with out_path.open("xb") as out, err_path.open("xb") as err:
            child = subprocess.run(argv, cwd=cfg["cwd"], env=dict(os.environ),
                                   stdin=subprocess.DEVNULL, stdout=out, stderr=err, check=False)
            out.flush()
            err.flush()
            os.fsync(out.fileno())
            os.fsync(err.fileno())
        outcome["exit_code"] = child.returncode
        outcome["stdout"], outcome["stderr"] = output_pin(out_path), output_pin(err_path)
        outcome["after"] = [pin_file(p) for p in cfg["pins"]]
        outcome["pins_unchanged"] = outcome["before"] == outcome["after"]
        outcome["tmp_after"] = temp_admission(False)
        need(outcome["stdout"]["bytes"] + outcome["stderr"]["bytes"] <= 64 << 20,
             "bounded acceptance parse; complete unfiltered outputs already retained")
        text = out_path.read_text("utf-8") + "\n" + err_path.read_text("utf-8")
        skips = [line for line in text.splitlines() if re.search(r"skipping test|skipped test|^\s*test\s+\S+\s+\.\.\.\s+ignored\b", line, re.I)]
        body_rows = re.findall(r"(?m)^\s*test (\S+) \.\.\. (ok|FAILED|ignored)\s*$", text)
        runs = re.findall(r"(?m)^\s*running (\d+) tests?\s*$", text)
        results = re.findall(r"(?m)^\s*test result: (\S+)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out; finished in [^\n]+$", text)
        outcome["acceptance"] = dict(exit_zero=child.returncode == 0, body_rows=body_rows,
                                     run_counts=runs, libtest_results=results, skip_markers=skips)
        need(child.returncode == 0 and body_rows == [(CASE, "ok")] and runs == ["1"]
             and len(results) == 1 and results[0][:5] == ("ok", "1", "0", "0", "0")
             and not skips and outcome["pins_unchanged"],
             "direct exact case actually executed and passed, complete fixed inputs")
        outcome["one_case_accepted"] = True
        outcome["status"] = "complete"
    except BaseException as e:
        outcome["error"] = repr(e)
        outcome["traceback"] = traceback.format_exc()
        if "before" in outcome:
            try:
                outcome["failure_postimages"] = [pin_file(p) for p in cfg["pins"]]
                outcome["failure_pins_unchanged"] = outcome["before"] == outcome["failure_postimages"]
            except BaseException as post:
                outcome["failure_postimage_error"] = repr(post)
        for name in ("stdout", "stderr"):
            path = ROOT / ("guardian." + name)
            if path.is_file():
                outcome[name] = output_pin(path)
    finally:
        if lease is not None:
            os.close(lease)
        try:
            outcome["resources_at_result"] = metrics()
        except BaseException as e:
            outcome["resource_error"] = repr(e)
            outcome["status"] = "failed"
            outcome["one_case_accepted"] = False
        save_json("RESULT.json", outcome)
        fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        print(json.dumps(outcome, sort_keys=True), flush=True)
    return 0 if outcome["one_case_accepted"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
