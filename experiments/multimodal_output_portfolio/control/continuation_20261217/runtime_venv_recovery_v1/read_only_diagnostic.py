import hashlib, importlib.util, json, os, resource, stat, sys, time
started = time.monotonic()
report = {"schema": "hepta.stdlib-runtime-readonly-preflight.v1",
          "complete": False, "restored": False, "model_imported": False,
          "network_requested": False, "limits_changed": False, "paths": []}
try:
    expected = "/usr/bin/python3.12"
    report["python"] = {"executable": sys.executable, "version": sys.version,
                        "version_info": list(sys.version_info[:3]), "platform": sys.platform}
    fd = os.open(expected, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        before = os.fstat(f.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_size != 8014048:
            raise ValueError("fixed system executable identity")
        digest = hashlib.sha256()
        for block in iter(lambda: f.read(1048576), b""):
            digest.update(block)
        after = os.fstat(f.fileno())
    key = lambda v: [v.st_dev, v.st_ino, v.st_size, v.st_mtime_ns, v.st_ctime_ns]
    report["binary"] = {"bytes": before.st_size, "sha256": digest.hexdigest(),
                        "stat_before": key(before), "stat_after": key(after)}
    import venv
    report["venv"] = {"module": venv.__file__, "EnvBuilder_available": callable(venv.EnvBuilder)}
    for path in (
        "/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/venv",
        "/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6/venv",
        "/home/qian-qi/HeptaRuntimeTasks/ndu-fixed-input-extents-20261218-v1/verify_01",
        "/home/qian-qi/HeptaRuntimeTasks/ndu-fixed-input-extents-20261218-v1/assembly_model_02/model",
        "/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6/wheelhouse"):
        try:
            v = os.lstat(path)
            report["paths"].append({"path": path, "exists": True, "mode": v.st_mode,
                                    "uid": v.st_uid, "gid": v.st_gid, "stat": key(v)})
        except FileNotFoundError:
            report["paths"].append({"path": path, "exists": False})
    report["rlimits"] = {str(k): list(resource.getrlimit(k)) for k in
                         (resource.RLIMIT_CPU, resource.RLIMIT_AS, resource.RLIMIT_FSIZE)}
    report["complete"] = (sys.executable == expected and sys.version_info[:3] == (3, 12, 3)
        and sys.platform == "linux" and key(before) == key(after)
        and digest.hexdigest() == "665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a")
except BaseException as exc:
    report["error"] = {"type": type(exc).__name__, "text": str(exc)[:1024]}
report["elapsed_seconds"] = time.monotonic()-started
report["model_modules_loaded"] = sorted(k for k in sys.modules if k.split(".")[0] in
                                        {"torch", "transformers", "numpy", "PIL", "av"})
print(json.dumps(report, sort_keys=True, allow_nan=False), flush=True)
raise SystemExit(0 if report["complete"] and not report["model_modules_loaded"] else 2)
