"""Create only the absent fixed transport venv using the observed system Python."""
import hashlib, json, os, stat, sys, time, venv
START = time.monotonic()
SYSTEM = "/usr/bin/python3.12"
EXPECTED = "665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a"
TASKS = "/home/qian-qi/HeptaRuntimeTasks"
PARENT = TASKS + "/ndu-natural36-desktop-20261217-v1"
TARGET = PARENT + "/venv"
R = {"schema": "hepta.fixed-transport-stdlib-restore.v1", "complete": False,
     "target": TARGET, "network_requested": False, "pip_requested": False,
     "previous_environment_restored": False, "science_environment_restored": False,
     "limits_changed": False, "target_claimed": False, "files": [], "symlinks": [],
     "interpreter_spawn_verified": False, "group_absent_verified": False}
def stamp(s):
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns]
def identity(path, maximum):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        a = os.fstat(f.fileno())
        if not stat.S_ISREG(a.st_mode) or a.st_size > maximum:
            raise ValueError("regular bounded file required: " + path)
        h = hashlib.sha256()
        for b in iter(lambda: f.read(1048576), b""):
            h.update(b)
        z = os.fstat(f.fileno())
    if stamp(a) != stamp(z) or stamp(z) != stamp(os.lstat(path)):
        raise ValueError("file changed: " + path)
    return {"path": path, "bytes": a.st_size, "sha256": h.hexdigest(),
            "mode": stat.S_IMODE(a.st_mode), "stat_before": stamp(a), "stat_after": stamp(z)}
try:
    if sys.executable != SYSTEM or sys._base_executable != SYSTEM:
        raise ValueError("fixed system Python path")
    if sys.platform != "linux" or sys.version_info[:3] != (3, 12, 3):
        raise ValueError("fixed Python 3.12.3 on Linux required")
    R["system"] = identity(SYSTEM, 8014048)
    if R["system"]["bytes"] != 8014048 or R["system"]["sha256"] != EXPECTED:
        raise ValueError("system Python changed")
    R["python_version"] = sys.version
    R["venv_module"] = identity(venv.__file__, 1048576)
    for p in (TASKS, PARENT):
        if p == PARENT and not os.path.lexists(p):
            os.mkdir(p, 0o700)
            R["parent_created"] = True
        s = os.lstat(p)
        if not stat.S_ISDIR(s.st_mode) or s.st_uid != os.geteuid():
            raise ValueError("owned real directory required: " + p)
    os.mkdir(TARGET, 0o700)
    claimed = os.lstat(TARGET)
    R["target_claimed"] = True
    R["target_claim_stat"] = stamp(claimed)
    R["builder_arguments"] = {"system_site_packages": False, "clear": False,
        "symlinks": False, "upgrade": False, "with_pip": False, "upgrade_deps": False}
    venv.EnvBuilder(**R["builder_arguments"]).create(TARGET)
    entries = 0
    for base, dirs, files in os.walk(TARGET, followlinks=False):
        for name in sorted(dirs + files):
            p = os.path.join(base, name)
            s = os.lstat(p)
            entries += 1
            if entries > 64:
                raise ValueError("unexpected venv entry count")
            if stat.S_ISLNK(s.st_mode):
                link = os.readlink(p)
                if os.path.relpath(p, TARGET) != "lib64" or link != "lib":
                    raise ValueError("unexpected venv symlink")
                R["symlinks"].append({"path": p, "target": link, "stat": stamp(s)})
            elif stat.S_ISREG(s.st_mode):
                R["files"].append(identity(p, 8014048))
            elif not stat.S_ISDIR(s.st_mode):
                raise ValueError("unexpected venv file type")
    R["total_regular_bytes"] = sum(x["bytes"] for x in R["files"])
    if R["total_regular_bytes"] > 33554432:
        raise ValueError("new venv byte bound")
    index = {x["path"]: x for x in R["files"]}
    for name in ("python", "python3", "python3.12"):
        row = index[TARGET + "/bin/" + name]
        if row["bytes"] != 8014048 or row["sha256"] != EXPECTED or not row["mode"] & 0o111:
            raise ValueError("copied executable identity")
    with open(TARGET + "/pyvenv.cfg", "r", encoding="utf-8") as f:
        R["pyvenv_cfg"] = f.read(16384)
    if "include-system-site-packages = false" not in R["pyvenv_cfg"]:
        raise ValueError("site-package isolation")
    if os.listdir(TARGET + "/lib/python3.12/site-packages"):
        raise ValueError("stdlib-only environment must have empty site-packages")
    current = os.lstat(TARGET)
    if (current.st_dev, current.st_ino) != (claimed.st_dev, claimed.st_ino):
        raise ValueError("target directory changed")
    R["target_final_stat"] = stamp(current)
    R["complete"] = time.monotonic() - START <= 50
except BaseException as exc:
    R["error"] = {"type": type(exc).__name__, "text": str(exc)[:2048]}
R["elapsed_seconds"] = time.monotonic() - START
R["model_modules_loaded"] = sorted(k for k in sys.modules if k.split(".")[0] in
                                  {"torch", "transformers", "numpy", "PIL", "av"})
print(json.dumps(R, sort_keys=True, allow_nan=False), flush=True)
raise SystemExit(0 if R["complete"] and not R["model_modules_loaded"] else 2)
