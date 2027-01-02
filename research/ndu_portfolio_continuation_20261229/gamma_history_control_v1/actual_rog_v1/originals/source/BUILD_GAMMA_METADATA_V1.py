"""Fresh Gamma metadata binding; no model, candidate, reference or unittest."""
import ast
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time

START = time.monotonic()
ROOT = Path("/home/qian-qi/.local/share/ndu-gamma-history-ordinary-ca8ebade3ce1-v1")
PYTHON = "/home/qian-qi/.local/share/ndu-natural-residual-env-recovery-ca8ebade3ce1-v3/venv/bin/python"
PYTHON_SHA = "e50d468e8b0adfb05733f5b87b3cff34829c4a8c1aea50c865aa8bdfe4bb150f"
SOURCE_PACKET = "84dbf5b5b27e9d32d44dad80de9519850cefc9ec"
ROOT_ACCEPTANCE = "c0e98c6e3d0055def26e8ada93117b75344a0e36"

def need(ok, code):
    if not ok:
        raise ValueError(code)

def tick(*args):
    if args or time.monotonic() - START >= 90:
        raise TimeoutError("GAMMA_METADATA_90_SECONDS")

def raw(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")

def ident(data):
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
                git_blob=hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest())

def virtual(path):
    fd, first, data = None, None, bytearray()
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        need(stat.S_ISREG(os.fstat(fd).st_mode), "VIRTUAL_REGULAR")
        while len(data) <= 65536:
            tick()
            part = os.read(fd, min(4096, 65537 - len(data)))
            if not part:
                break
            data.extend(part)
        need(len(data) <= 65536, "VIRTUAL_CAP")
    except BaseException as error:
        first = error, error.__traceback__
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except BaseException as error:
                if first is None:
                    first = error, error.__traceback__
    if first:
        raise first[0].with_traceback(first[1])
    return bytes(data).decode("ascii").strip()

def main():
    os.umask(0o077)
    signal.signal(signal.SIGALRM, tick)
    signal.setitimer(signal.ITIMER_REAL, 90)
    resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
    resource.setrlimit(resource.RLIMIT_CPU, (60, 60))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20, 4 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    need(0 in os.sched_getaffinity(0), "CPU0_AVAILABLE")
    os.sched_setaffinity(0, {0})
    data = sys.stdin.buffer.read((1 << 20) + 1)
    need(len(data) <= 1 << 20 and hashlib.sha256(data).hexdigest() == sys.argv[1],
         "METADATA_STDIN_IDENTITY_AND_CAP")
    spec = json.loads(data)
    need(spec["schema"] == "hepta.gamma95.metadata-input.v1"
         and spec["source_packet"] == SOURCE_PACKET
         and spec["root_acceptance"] == ROOT_ACCEPTANCE, "SOURCE_AUTHORITY")
    need(not ROOT.exists() and ROOT.parent.resolve(strict=True) == ROOT.parent, "FRESH_OWNED_ROOT")
    need(sys.executable == PYTHON, "EXACT_INTERPRETER_ALIAS")
    python_raw = Path(sys.executable).resolve(strict=True).read_bytes()
    need(hashlib.sha256(python_raw).hexdigest() == PYTHON_SHA, "PYTHON_BINARY_PIN")
    free = os.statvfs(ROOT.parent).f_bavail * os.statvfs(ROOT.parent).f_frsize
    need(free >= 1 << 30, "REMOTE_FREE_1_GIB")
    cgroup_rows = [s.split(":", 2)[2] for s in virtual("/proc/self/cgroup").splitlines()
                   if s.startswith("0::")]
    need(len(cgroup_rows) == 1 and ".." not in Path(cgroup_rows[0]).parts, "OWN_CGROUP")
    cg = Path("/sys/fs/cgroup") / cgroup_rows[0].lstrip("/")
    resources = {n: virtual(cg / n) for n in ("cpu.max", "memory.max", "memory.current", "memory.events")}
    quota, period = resources["cpu.max"].split()
    need(quota != "max" and int(quota) == int(period)
         and resources["memory.max"] == str(2 << 30), "CGROUP_CPU1_MEMORY2G")
    files = spec["files"]
    need(len(files) == 101 and len({f["path"] for f in files}) == 101, "SOURCE_COUNT_101")
    need(sum(f["bytes"] for f in files) <= 8 << 20, "SOURCE_EXPANDED_8_MIB")
    for row in files:
        path, text = row["path"], row["text"]
        need(type(path) is str and not path.startswith("/") and "\\" not in path
             and all(x not in ("", ".", "..") for x in path.split("/"))
             and len(path.encode()) <= 384, "SOURCE_RELATIVE_PATH")
        payload = text.encode("utf-8")
        need(len(payload) <= 2 << 20 and ident(payload) == {
             k: row[k] for k in ("bytes", "sha256", "git_blob")}, "SOURCE_BYTES_PIN")
    ROOT.mkdir(mode=0o700)
    source, control = ROOT / "source", ROOT / "control"
    source.mkdir(mode=0o700)
    control.mkdir(mode=0o700)
    for row in files:
        target = source / row["path"]
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        first = None
        try:
            view = memoryview(row["text"].encode("utf-8"))
            while view:
                tick()
                n = os.write(fd, view)
                need(n > 0, "SHORT_SOURCE_WRITE")
                view = view[n:]
            os.fsync(fd)
        except BaseException as error:
            first = error, error.__traceback__
        finally:
            try:
                os.close(fd)
            except BaseException as error:
                if first is None:
                    first = error, error.__traceback__
        if first:
            raise first[0].with_traceback(first[1])
    module_spec = importlib.util.spec_from_file_location("gamma_environment", source / "runtime_environment.py")
    ev = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(ev)
    environment = ev.observe()
    need(environment["numpy_version"] == "2.3.5", "EXACT_NUMPY_VERSION")
    source_pins, parsed = [], []
    for row in files:
        observed = ev.read(source / row["path"], 2 << 20)
        need(ident(observed) == {k: row[k] for k in ("bytes", "sha256", "git_blob")}, "SOURCE_READBACK")
        source_pins.append({k: row[k] for k in ("path", "bytes", "sha256", "git_blob")})
        if row["path"].endswith(".py"):
            ast.parse(observed, filename=row["path"])
            parsed.append(row["path"])
        tick()
    binding = json.loads(ev.read(source / "ORDINARY_BINDING_V1.json"))
    limits = json.loads(ev.read(source / "OUTPUT_LIMITS_V1.json"))
    need(binding["method_count"] == 6 and binding["mode"] == "FILE_MAIN"
         and binding["clocks"]["ordinary_process_phase_seconds"] == 720
         and limits["allowed_count"] == 19 and limits["total_ordinary_bytes_cap"] == 128 << 20,
         "ORIGINAL_ORDINARY_CONTRACT")
    actual, host, run_path = ROOT / "actual", ROOT / "host", control / "RUN.json"
    bootstrap = (
        "import importlib.util,json,resource,runpy,sys;from pathlib import Path;"
        "resource.setrlimit(resource.RLIMIT_FSIZE,(32<<20,32<<20));"
        "sp=importlib.util.spec_from_file_location('gamma_environment',sys.argv[1]);"
        "ev=importlib.util.module_from_spec(sp);sp.loader.exec_module(ev);"
        "r=json.loads(ev.read(sys.argv[2],262144));"
        "ob=ev.observe();ev.need(ob==r['environment'],'CHILD_ENVIRONMENT_CHANGED');"
        "ev.put(Path(r['actual_root'])/'ENVIRONMENT_CHILD.json',ev.raw(ob));"
        "sys.path[0:0]=r['import_roots'];sys.argv=[r['test_file']];"
        "runpy.run_path(r['test_file'],run_name='__main__')"
    )
    index = {r["path"]: r for r in files}
    run = dict(schema="hepta.gamma95.ordinary-run.v1",
        request_id="ndu-gamma-history-ordinary-ca8ebade3ce1-v1",
        source_packet=SOURCE_PACKET, source_acceptance=ROOT_ACCEPTANCE,
        source_root=str(source), actual_root=str(actual), host_root=str(host),
        science_root=str(actual / "science"), python_identity={k: environment["python"][k]
            for k in ("path", "bytes", "sha256")}, python_version=environment["python_version"],
        environment=environment, source_files=source_pins,
        launcher_sha256=index["RUN_GAMMA_ORDINARY.py"]["sha256"],
        cpu=0, per_process_AS_bytes=2 << 30, source_planned_call_counts=binding["planned_counts"],
        test_methods=sorted(binding["methods"]), science_output_limits=limits,
        import_roots=[str(source / p) for p in binding["import_roots"]],
        test_file=str(source / binding["file"]),
        argv=[PYTHON, "-I", "-B", "-c", bootstrap, str(source / "runtime_environment.py"),
              str(actual / "RUN_ORIGINAL.json")],
        clocks=binding["clocks"], prior_all_route_science_invocations=0,
        maximum_all_route_science_invocations=1, automatic_retry=False,
        transport=dict(expanded_including_manifest_bytes=160 << 20, zip_bytes=160 << 20,
            manifest_bytes=2 << 20, source_expanded_bytes=8 << 20,
            science_bytes=128 << 20, runtime_control_files=12, runtime_control_bound_bytes=21 << 20,
            originals_before_manifest=135, archive_members=136, path_bytes=384,
            data_read_chunk_bytes=65536, maximum_zip_reads=2560, collection_seconds=7200,
            read_parallelism=4, automatic_read_retry=0, volume_bytes=4 << 20,
            maximum_volumes=40, private_envelope_per_volume_bytes=16 << 20,
            local_active_bytes_cap=64 << 20, local_free_min_bytes=128 << 20,
            complete_remote_zip_first=True,
            Library_representation="ordered original ZIP byte volumes plus manifest",
            whole_zip_local_and_all_base64_materialization=False))
    run_data = raw(run)
    need(len(run_data) <= 262144, "RUN_256_KIB")
    envvars = {n:"1" for n in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS",
                "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")}
    envvars.update(PYTHONDONTWRITEBYTECODE="1", PYTHONHASHSEED="0",
                   GAMMA_HISTORY_ORDINARY_OUT=str(actual / "science"))
    invocation = dict(host="rog", executable=PYTHON,
        args=["-I", "-B", str(source / "RUN_GAMMA_ORDINARY.py"),
              str(run_path), ident(run_data)["sha256"]], cwd=str(ROOT), env=envvars,
        idempotency_key=run["request_id"], cpu_quota_percent=100,
        memory_max_bytes=2 << 30, timeout_seconds=780)
    controls = [("RUN.json", run_data), ("INVOCATION.json", raw(invocation)),
                ("ENVIRONMENT.json", raw(environment)),
                ("SOURCE_FREEZE.json", raw(dict(files=source_pins, source_input=ident(data))))]
    for name, payload in controls:
        ev.put(control / name, payload)
        need(ev.read(control / name) == payload, "CONTROL_EXACT_READBACK")
    receipt = dict(schema="hepta.gamma95.metadata-build-receipt.v1", passed=True,
        root=str(ROOT), source_count=len(source_pins), ast_count=len(parsed), ast_paths=parsed,
        sources=source_pins, environment=environment, cgroup_path=cgroup_rows[0],
        resources=resources, free_before_bytes=free, actual_exists=actual.exists(),
        host_exists=host.exists(), source_input=ident(data),
        controls=[dict(path=name, **ident(payload), text=payload.decode("ascii"))
                  for name, payload in controls],
        explicit_numpy_imports=1, Gamma_imports=0, model_calls=0,
        candidate_calls=0, reference_calls=0, unittest_calls=0)
    need(not actual.exists() and not host.exists(), "ACTUAL_STILL_FRESH")
    tick()
    encoded = raw(receipt)
    need(len(encoded) <= 512 << 10, "BUILD_RECEIPT_512_KIB")
    ev.put(control / "BUILD_RECEIPT.json", encoded)
    sys.stdout.buffer.write(encoded)
    sys.stdout.buffer.flush()
    tick()
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
