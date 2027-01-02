"""Launch the first frozen dyadic Gaussian reference suite on HeptaRuntime ROG CPU."""
import hashlib, json, os, resource, subprocess, sys, time, zipfile
from pathlib import Path
START = time.perf_counter()
BASE = Path("/home/qian-qi/.local/share/hepta-pft/research-20270102-05110")
SOURCE_ZIP = BASE / "gaussian_dyadic_reference_source_v1.zip"
SOURCE_ROOT = BASE / "gaussian_dyadic_reference_source_v1"
OUTPUT = BASE / "gaussian_dyadic_reference_first_v1"
RESULT = BASE / "PFT_GAUSSIAN_DYADIC_REFERENCE_TASK_RESULT_V1.json"
EVIDENCE = BASE / "PFT_GAUSSIAN_DYADIC_REFERENCE_EVIDENCE_V1.zip"
SOURCE_SHA = "62d7bfa266bc734c503396f5b5b314a5291bb8798f55b6e9d46af589d75b33ed"
RUNNER_FREEZE = "6523590d827479d611a7a88af7e289413ae06f3d25bc084e859eab9077696cb3"
EXPECTED = [{"path":"runner/GAUSSIAN_DYADIC_FIRST_RUN_SPEC_V1.md","bytes":11475,"sha256":"0acdbb0d504c0fa1e8f1205caed72351d1db1d87b6f1333a7705d7fd43810d95"},{"path":"runner/PREPARATION_RECEIPT.json","bytes":1409,"sha256":"65e523eabdd7d7f62090d43cdaad821a6232e0fcde2944464499454ab9778bab"},{"path":"runner/SOURCE_MANIFEST.json","bytes":2480,"sha256":"6523590d827479d611a7a88af7e289413ae06f3d25bc084e859eab9077696cb3"},{"path":"runner/gaussian_dyadic_first_run_fixtures.py","bytes":12250,"sha256":"dde8aaf0bc7cf18ee61c4374620075b80c8c893a9f2d81d6736a2daf79787149"},{"path":"runner/run_gaussian_dyadic_reference.py","bytes":20039,"sha256":"8aff0ffe0d687173103742e6afcf0254a396010500ab1f2726d3784a1d8942b0"},{"path":"target/PFT_GAUSSIAN_DYADIC_REFERENCE_ZH.md","bytes":7523,"sha256":"0cd93e8365944bc6a8e74ca11593de730c6fbfcd2914e6a3b79a4b8a15c25f39"},{"path":"target/gaussian_dyadic_reference.py","bytes":12273,"sha256":"8d5ea677bb5702757ca280c67c0668d3a067557803f972ab89ff263f57c1433c"}]
if any(path.exists() for path in (SOURCE_ROOT, OUTPUT, RESULT, EVIDENCE)):
    raise SystemExit("create-only task paths already exist; no execution")
raw = SOURCE_ZIP.read_bytes()
if hashlib.sha256(raw).hexdigest() != SOURCE_SHA:
    raise SystemExit("execution source archive identity mismatch")
with zipfile.ZipFile(SOURCE_ZIP) as archive:
    if sorted(archive.namelist()) != sorted(row["path"] for row in EXPECTED):
        raise SystemExit("execution source roster mismatch")
    SOURCE_ROOT.mkdir(exist_ok=False)
    for row in EXPECTED:
        name = row["path"]
        if Path(name).is_absolute() or ".." in Path(name).parts:
            raise SystemExit("execution source path")
        if archive.getinfo(name).file_size != row["bytes"]:
            raise SystemExit("execution source size")
        data = archive.read(name)
        if hashlib.sha256(data).hexdigest() != row["sha256"]:
            raise SystemExit("execution source member identity")
        path = SOURCE_ROOT / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)
command = [sys.executable, "-I", "-B", str(SOURCE_ROOT/"runner/run_gaussian_dyadic_reference.py"),
    "--source-dir", str(SOURCE_ROOT/"target"), "--output-dir", str(OUTPUT),
    "--manifest-sha256", RUNNER_FREEZE,
    "--frozen-commit", "68eb2c52b6d7ae5d89f6ba07d8ac99d367696f06"]
before = resource.getrusage(resource.RUSAGE_CHILDREN)
started = time.perf_counter()
run = subprocess.run(command, capture_output=True, check=False)
wall = time.perf_counter() - started
after = resource.getrusage(resource.RUSAGE_CHILDREN)
report = {"schema": "pft.gaussian-dyadic-reference-first.task.v1", "actual_backend": "HeptaRuntime ROG operator CPU",
    "scientific_launches": 1, "automatic_retry": False, "returncode": run.returncode,
    "source_archive_sha256": SOURCE_SHA, "runner_manifest_sha256": RUNNER_FREEZE,
    "source_files": EXPECTED, "command": command, "python": sys.version,
    "complete_supervisor_process_wall_seconds": wall,
    "os_reaped_child_user_cpu_seconds": after.ru_utime-before.ru_utime,
    "os_reaped_child_system_cpu_seconds": after.ru_stime-before.ru_stime,
    "os_reaped_child_peak_rss_kib": after.ru_maxrss,
    "stdout": run.stdout.decode("utf-8", errors="replace"),
    "stderr": run.stderr.decode("utf-8", errors="replace"),
    "native_adoption": False, "additional_consensus_credit": 0}
for name, key in (("FINAL.json","supervisor"), ("STATE.json","worker")):
    path = OUTPUT/name
    if path.is_file() and path.stat().st_size <= 8*1024**2:
        data = path.read_bytes()
        report[key] = json.loads(data)
        report[key+"_file_sha256"] = hashlib.sha256(data).hexdigest()
    else:
        report[key] = {"status": "missing-or-incomplete"}
files = []
for root, prefix in ((SOURCE_ROOT, "source"), (OUTPUT, "output")):
    if root.exists():
        for path in sorted(root.rglob("*")):
            if path.is_file():
                if path.is_symlink():
                    raise SystemExit("evidence contains symlink")
                files.append((path, prefix+"/"+path.relative_to(root).as_posix()))
if len(files) > 20000 or sum(path.stat().st_size for path,_ in files) > 600*1024**2:
    raise SystemExit("evidence package budget; original output retained")
members = []
with zipfile.ZipFile(EVIDENCE, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
    for path, name in files:
        data = path.read_bytes()
        archive.writestr(name, data)
        members.append({"path": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
data = EVIDENCE.read_bytes()
report["archive"] = {"path": str(EVIDENCE), "bytes": len(data),
    "sha256": hashlib.sha256(data).hexdigest(), "files": members}
report["outer_wall_seconds_before_final_receipt_encoding"] = time.perf_counter()-START
report["nested_cpu_observations_overlap"] = True
with RESULT.open("x", encoding="utf-8") as stream:
    json.dump(report, stream, sort_keys=True, indent=2, allow_nan=False)
    stream.write("\n")
    stream.flush()
    os.fsync(stream.fileno())
print(json.dumps({"status": report["supervisor"].get("status"),
    "returncode": run.returncode, "receipt": str(RESULT),
    "archive_bytes": len(data), "archive_sha256": report["archive"]["sha256"]}), flush=True)
raise SystemExit(0 if run.returncode == 0 and report["supervisor"].get("status") == "passed_fixed_suite" else 1)
