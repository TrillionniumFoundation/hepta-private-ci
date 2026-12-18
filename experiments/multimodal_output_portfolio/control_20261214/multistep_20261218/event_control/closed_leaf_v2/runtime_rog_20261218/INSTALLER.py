import datetime, hashlib, json, os, pathlib, platform, subprocess, sys, time, traceback
root = pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/ndu-event-control-v2-7c1edf-81f0")
root.mkdir(mode=0o700, parents=True, exist_ok=False)
start = time.monotonic()
receipt = {"started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(), "system_python": sys.version, "system_executable": sys.executable, "platform": platform.platform(), "root": str(root), "steps": [], "scientific_execution": False}
(root / "INSTALL_START.json").write_text(json.dumps(receipt, indent=2) + "\n")
code = 1
try:
    commands = [
        ("venv", [sys.executable, "-m", "venv", str(root / "venv")], 60),
        ("packages", [str(root / "venv/bin/python"), "-m", "pip", "install", "--only-binary=:all:", "--no-cache-dir", "--no-input", "--disable-pip-version-check", "--retries", "0", "--timeout", "30", "--report", str(root / "INSTALL_REPORT.json"), "numpy==2.3.5", "scipy==1.17.0", "mpmath==1.3.0"], 160),
    ]
    for label, command, timeout in commands:
        with (root / (label + ".stdout.raw.txt")).open("xb") as out, (root / (label + ".stderr.raw.txt")).open("xb") as err:
            done = subprocess.run(command, stdout=out, stderr=err, timeout=timeout, check=False)
        receipt["steps"].append({"name": label, "command": command, "exit_code": done.returncode})
        if done.returncode:
            raise RuntimeError("environment preparation failed: " + label)
    probe = "import json,sys,platform,numpy,scipy.integrate,scipy.special,mpmath\nv={'numpy':numpy.__version__,'scipy':__import__('scipy').__version__,'mpmath':mpmath.__version__}\nassert v=={'numpy':'2.3.5','scipy':'1.17.0','mpmath':'1.3.0'},v\nprint(json.dumps({'python':sys.version,'executable':sys.executable,'platform':platform.platform(),'machine':platform.machine(),'versions':v,'native_imports':['scipy.integrate','scipy.special'],'scientific_execution':False},sort_keys=True))\n"
    command = [str(root / "venv/bin/python"), "-I", "-c", probe]
    with (root / "ENVIRONMENT.json").open("xb") as out, (root / "environment.stderr.raw.txt").open("xb") as err:
        done = subprocess.run(command, stdout=out, stderr=err, timeout=30, check=False, env=dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1"))
    receipt["steps"].append({"name": "environment_imports", "command": command, "exit_code": done.returncode})
    if done.returncode:
        raise RuntimeError("numeric environment validation failed")
    code = 0
except BaseException:
    receipt["fatal"] = traceback.format_exc()
finally:
    receipt.update(finished_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), wall_seconds=time.monotonic()-start, exit_code=code)
    receipt["files"] = {p.name: {"bytes": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(root.iterdir()) if p.is_file() and p.name != "INSTALL_END.json"}
    (root / "INSTALL_END.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, sort_keys=True))
raise SystemExit(code)
