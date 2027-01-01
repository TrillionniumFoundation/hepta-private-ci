import hashlib, importlib.util, json, os, pathlib, resource, signal, stat, sys, time, traceback, zipfile
START = time.monotonic()
FIRST = None
SECONDARY = []
READ = 0
LIMIT = 64 << 20
def timeout(*args):
    raise TimeoutError("BOOTSTRAP_METADATA_30_SECONDS")
signal.signal(signal.SIGALRM, timeout)
signal.setitimer(signal.ITIMER_REAL, 30)
os.sched_setaffinity(0, {0})
resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
def keep(label, error):
    global FIRST
    item = (label, error, error.__traceback__)
    if FIRST is None:
        FIRST = item
    else:
        SECONDARY.append({"where": label, "type": type(error).__name__, "message": str(error)})
def attempt(label, fn):
    try:
        return fn()
    except BaseException as error:
        keep(label, error)
        return None
def close_preserving(obj, primary):
    try:
        obj.close()
    except BaseException as error:
        if primary is None:
            raise
        SECONDARY.append({"where": "close", "type": type(error).__name__, "message": str(error)})
def read_stream(stream, cap):
    global READ
    parts = []
    size = 0
    while True:
        chunk = stream.read(min(65536, cap + 1 - size))
        if not chunk:
            break
        size += len(chunk)
        READ += len(chunk)
        if size > cap or READ > LIMIT:
            raise ValueError("BOUNDED_READ_CAP")
        parts.append(chunk)
    return b"".join(parts)
def bounded(path, cap):
    p = pathlib.Path(path)
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
    f = os.fdopen(fd, "rb")
    primary = None
    try:
        info = os.fstat(f.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > cap:
            raise ValueError("REGULAR_FILE_CAP")
        data = read_stream(f, cap)
        if len(data) != info.st_size:
            raise ValueError("FILE_CHANGED_SIZE")
        return data
    except BaseException as error:
        primary = error
        raise
    finally:
        close_preserving(f, primary)
def pin(path, cap):
    p = pathlib.Path(path).resolve(strict=True)
    data = bounded(p, cap)
    return {"path": str(p), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
AUTH = "/home/qian-qi/.local/share/ndu-natural-residual-transport-ca8ebade3ce1-v1/EXECUTION_AUTHORIZATION_V1.json"
AUTH_SHA = "419faabec765683065964287d9e8f92d8fd90adbf12e6eb22ffcee30b73bbcf0"
ROOT = "/home/qian-qi/.local/share/ndu-natural-residual-env-recovery-ca8ebade3ce1-v3"
out = {"schema": "hepta.natural46.readonly-bootstrap-preconditions.v1",
       "request": "ndu-natural46-rog-bootstrap-preconditions-ca8ebade3ce1-v1",
       "root_contract_acceptance": "feb3ee12c80e35066028b07c9f955c11ffdde261",
       "remote_environment_mutations": 0, "package_downloads": 0,
       "installation_attempts": 0, "model_calls": 0, "science_calls": 0, "subprocess_calls": 0}
def scan_wheel(path, version):
    row = pin(path, 32 << 20)
    z = zipfile.ZipFile(path)
    primary = None
    try:
        infos = z.infolist()
        if len(infos) > 10000 or len({i.filename for i in infos}) != len(infos):
            raise ValueError("WHEEL_MEMBER_COUNT")
        wanted = ("pip/_internal/cli/cmdoptions.py", "pip/_internal/commands/install.py")
        selected = [i for i in infos if i.filename.endswith(".dist-info/METADATA") or i.filename in wanted]
        texts = {}
        for info in selected:
            if not 0 <= info.file_size <= 2 << 20:
                raise ValueError("PIP_MEMBER_CAP")
            stream = z.open(info)
            inner = None
            try:
                data = read_stream(stream, info.file_size)
                if len(data) != info.file_size:
                    raise ValueError("PIP_MEMBER_SIZE")
                texts[info.filename] = data.decode("utf-8")
            except BaseException as error:
                inner = error
                raise
            finally:
                close_preserving(stream, inner)
        joined = "\n".join(texts.values())
        flags = ["--isolated", "--disable-pip-version-check", "--no-index", "--find-links",
                 "--no-deps", "--only-binary", "--no-compile", "--no-cache-dir", "--require-hashes", "--report"]
        row["selected_metadata_sources"] = {k: {"bytes": len(v.encode()), "sha256": hashlib.sha256(v.encode()).hexdigest()} for k, v in texts.items()}
        row["required_flag_literals"] = {flag: flag in joined for flag in flags}
        row["flag_scope"] = "Static source occurrence only; absence here is not proof of unsupported CLI. Actual new-venv pip help/install remains a later bound gate."
        row["filename_matches_ensurepip_version"] = path.name == "pip-" + version + "-py3-none-any.whl"
        return row
    except BaseException as error:
        primary = error
        raise
    finally:
        close_preserving(z, primary)
def inspect():
    out["python"] = pin("/usr/bin/python3.12", 16 << 20)
    if out["python"]["bytes"] != 8020928 or out["python"]["sha256"] != "e50d468e8b0adfb05733f5b87b3cff34829c4a8c1aea50c865aa8bdfe4bb150f" or sys.version_info[:3] != (3, 12, 3):
        raise ValueError("PYTHON_PIN")
    out["python_version"] = sys.version
    out["machine"] = os.uname().machine
    out["glibc"] = os.confstr("CS_GNU_LIBC_VERSION")
    out["cpu_affinity"] = sorted(os.sched_getaffinity(0))
    out["rlimit_as"] = list(resource.getrlimit(resource.RLIMIT_AS))
    out["rlimit_cpu"] = list(resource.getrlimit(resource.RLIMIT_CPU))
    out["negative_AUTH_before"] = pin(AUTH, 16384)
    if out["negative_AUTH_before"]["bytes"] != 1835 or out["negative_AUTH_before"]["sha256"] != AUTH_SHA:
        raise ValueError("NEGATIVE_AUTH_PIN")
    try:
        st = os.lstat(ROOT)
    except FileNotFoundError:
        out["proposed_environment_root"] = {"path": ROOT, "exists": False}
    else:
        out["proposed_environment_root"] = {"path": ROOT, "exists": True, "mode": st.st_mode, "uid": st.st_uid}
    fs = os.statvfs("/home/qian-qi/.local/share")
    out["free_bytes"] = fs.f_bavail * fs.f_frsize
    out["modules"] = {}
    for name in ("venv", "ensurepip", "pip"):
        spec = importlib.util.find_spec(name)
        row = {"available": spec is not None, "origin": None if spec is None else spec.origin}
        if spec and spec.origin and spec.origin not in ("built-in", "frozen"):
            row["source_identity"] = pin(spec.origin, 2 << 20)
        out["modules"][name] = row
    out["pip_wheels"] = []
    out["bootstrap_components_present"] = False
    out["actual_bootstrap_and_pip_cli_validated"] = False
    if not out["modules"]["ensurepip"]["available"]:
        out["blocker"] = "PINNED_SYSTEM_PYTHON_HAS_NO_ENSUREPIP_MODULE"
        return
    import ensurepip
    version = ensurepip.version()
    out["ensurepip_version"] = version
    roots = [pathlib.Path(ensurepip.__file__).resolve().parent / "_bundled"]
    extra = getattr(ensurepip, "_WHEEL_PKG_DIR", None)
    if extra:
        roots.append(pathlib.Path(extra))
    out["known_wheel_locations"] = list(dict.fromkeys(str(p) for p in roots))
    count = 0
    for name in out["known_wheel_locations"]:
        root = pathlib.Path(name)
        if not root.is_dir():
            continue
        candidates = []
        for p in root.iterdir():
            candidates.append(p)
            if len(candidates) > 64:
                raise ValueError("BOOTSTRAP_DIRECTORY_CAP")
        for path in sorted(candidates):
            if not path.name.startswith("pip-") or not path.name.endswith(".whl"):
                continue
            count += 1
            if count > 8 or path.is_symlink():
                raise ValueError("BOOTSTRAP_WHEEL_DOMAIN")
            out["pip_wheels"].append(scan_wheel(path, version))
    out["bootstrap_components_present"] = out["modules"]["venv"]["available"] and any(r["filename_matches_ensurepip_version"] for r in out["pip_wheels"])
def after():
    out["negative_AUTH_after"] = pin(AUTH, 16384)
    if out["negative_AUTH_after"]["sha256"] != AUTH_SHA or out["negative_AUTH_after"]["bytes"] != 1835:
        raise ValueError("NEGATIVE_AUTH_CHANGED")
    if "negative_AUTH_before" in out and out["negative_AUTH_after"] != out["negative_AUTH_before"]:
        raise ValueError("NEGATIVE_AUTH_IDENTITY_CHANGED")
attempt("readonly_inspection", inspect)
attempt("negative_auth_after", after)
out["completed"] = FIRST is None
out["read_bytes"] = READ
out["elapsed_seconds"] = time.monotonic() - START
out["secondary_errors"] = SECONDARY
if FIRST is not None:
    label, error, tb = FIRST
    out["error"] = {"where": label, "type": type(error).__name__, "message": str(error), "traceback": "".join(traceback.format_exception(type(error), error, tb))}
raw = (json.dumps(out, sort_keys=True, ensure_ascii=True, separators=(",", ":")) + "\n").encode()
if len(raw) > 131072:
    raise ValueError("METADATA_OUTPUT_CAP")
sys.stdout.buffer.write(raw)
sys.stdout.buffer.flush()
if time.monotonic() - START > 30:
    raise TimeoutError("BOOTSTRAP_FINAL_DEADLINE")
raise SystemExit(0 if FIRST is None else 1)
