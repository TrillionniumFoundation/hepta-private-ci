"""Own one bounded local schema qualification and retain full terminal child costs."""
import hashlib, json, os, pathlib, resource, signal, sys, time
ROOT = pathlib.Path("/workspace/scratch/9712401570d1/pft_owner_qualification_v1")
SOURCE = ROOT / "source"
ACTUAL = ROOT / "actual_v1"
os.umask(0o077)
ACTUAL.mkdir(exist_ok=False)
START = time.monotonic()
def sha(b): return hashlib.sha256(b).hexdigest()
def write_new(path, obj):
    raw = (json.dumps(obj, sort_keys=True, indent=2, ensure_ascii=True) + "\n").encode("ascii")
    with path.open("xb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    return {"bytes": len(raw), "sha256": sha(raw)}
admission = json.loads((ROOT / "ROOT_ADMISSION_V1.json").read_bytes())
source_pre = {}
for expected in admission["source_checks"]:
    path = SOURCE / expected["name"]
    if path.is_symlink() or not path.is_file(): raise ValueError("source type")
    raw = path.read_bytes()
    actual = {"bytes": len(raw), "sha256": sha(raw)}
    if actual != {k:expected[k] for k in ("bytes","sha256")}: raise ValueError("source identity")
    source_pre[expected["name"]] = actual
argv = [sys.executable, "-I", "-B", str(SOURCE / "qualify_field_owner.py")]
write_new(ACTUAL / "STARTED_V1.json", {
    "schema":"pft.owner-qualification-outer-start.v1",
    "source_identity_verified":source_pre, "argv":argv, "one_child":True,
    "execution_scope":"synthetic schema only; no model, real owner, CAS or network",
    "clock":"monotonic duration; no claimed calendar timestamp"})
out = (ACTUAL / "stdout.json").open("xb")
err = (ACTUAL / "stderr.bin").open("xb")
child_start = time.monotonic()
pid = os.fork()
if pid == 0:
    try:
        os.setsid()
        os.nice(15)
        resource.setrlimit(resource.RLIMIT_CPU, (9,10))
        resource.setrlimit(resource.RLIMIT_AS, (192*1024*1024,)*2)
        resource.setrlimit(resource.RLIMIT_FSIZE, (131072,)*2)
        resource.setrlimit(resource.RLIMIT_CORE, (0,0))
        resource.setrlimit(resource.RLIMIT_NOFILE, (40,40))
        null = os.open(os.devnull, os.O_RDONLY)
        os.dup2(null,0); os.dup2(out.fileno(),1); os.dup2(err.fileno(),2)
        out.close(); err.close(); os.close(null)
        os.chdir(SOURCE)
        os.execve(sys.executable, argv, {"PATH":"/usr/bin:/bin","LANG":"C.UTF-8","PYTHONHASHSEED":"0"})
    except BaseException as exc:
        os.write(2, ("outer pre-exec error: "+type(exc).__name__+": "+str(exc)+"\n").encode()[:4096])
        os._exit(126)
out.close(); err.close()
deadline = child_start + 25
kill_at = None
waited = None
timed_out = False
while True:
    w = os.wait4(pid, os.WNOHANG)
    if w[0] == pid:
        waited = w
        break
    now = time.monotonic()
    if now >= deadline and kill_at is None:
        timed_out = True
        try: os.killpg(pid, signal.SIGKILL)
        except ProcessLookupError: pass
        kill_at = now
    if kill_at is not None and now >= kill_at + 2:
        break
    time.sleep(0.01)
child_wall = time.monotonic() - child_start
stdout = (ACTUAL / "stdout.json").read_bytes()
stderr = (ACTUAL / "stderr.bin").read_bytes()
terminal = waited is not None
exit_code = os.waitstatus_to_exitcode(waited[1]) if terminal else None
usage = waited[2] if terminal else None
source_post = {}
for name in source_pre:
    b = (SOURCE / name).read_bytes()
    source_post[name] = {"bytes":len(b),"sha256":sha(b)}
result = None
parse_error = None
try: result = json.loads(stdout)
except BaseException as exc: parse_error = type(exc).__name__ + ": " + str(exc)
success = bool(terminal and exit_code == 0 and not timed_out and
    not stderr and len(stdout) <= 131072 and source_pre == source_post and
    result and result.get("status") == "all_fixed_synthetic_controls_passed" and
    result.get("calls") == {"attempted":64,"returned":20,"schema_rejected":44,
      "unexpected_exceptions":0,"validated":64,"mismatches":0} and
    result.get("report_complete") is True and result.get("source_post_complete") is True)
receipt = {
    "schema":"pft.owner-qualification-outer-result.v1",
    "status":"SUCCESS" if success else "FAILED" if terminal else "UNKNOWN",
    "argv":argv, "one_child_pid":pid, "terminal_reaped":terminal,
    "exit_code":exit_code, "timed_out":timed_out, "retry_dispatched":False,
    "stdout":{"bytes":len(stdout),"sha256":sha(stdout)},
    "stderr":{"bytes":len(stderr),"sha256":sha(stderr)},
    "child_whole_process_cost":None if usage is None else {
       "user_cpu_seconds":usage.ru_utime,"system_cpu_seconds":usage.ru_stime,
       "total_cpu_seconds":usage.ru_utime+usage.ru_stime,
       "peak_rss_kib":usage.ru_maxrss,"wall_seconds_fork_through_reap":child_wall,
       "scope":"wait4 terminal usage; includes child imports, limits, all calls, postchecks, JSON serialization and stdout; excludes outer staging and transport"},
    "source_pre":source_pre,"source_post":source_post,
    "source_unchanged":source_pre == source_post, "parse_error":parse_error,
    "result_status":None if result is None else result.get("status"),
    "observed_calls":None if result is None else result.get("calls"),
    "outer_wall_prefix_before_receipt":time.monotonic()-START,
    "whole_workflow_cost_complete":False,
    "models":0,"cloud_calls":0,"production_owner_access":0,"real_CAS":0,"production_adoption":False}
identity=write_new(ACTUAL / "OUTER_RESULT_V1.json",receipt)
print(json.dumps({"status":receipt["status"],"receipt":identity,"calls":receipt["observed_calls"],
                 "child_cost":receipt["child_whole_process_cost"],"stdout":receipt["stdout"]},sort_keys=True))
raise SystemExit(0 if success else 1)
