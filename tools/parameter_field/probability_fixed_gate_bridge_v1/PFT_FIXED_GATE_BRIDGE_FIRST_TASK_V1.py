"""Launch the five frozen finite-precision bridge cases once on the HeptaRuntime ROG CPU."""
import hashlib, json, os, resource, subprocess, sys, time, zipfile
from pathlib import Path
START = time.perf_counter()
BASE = Path("/home/qian-qi/.local/share/hepta-pft/research-20270102-05110")
SOURCE_ZIP = BASE / "fixed_gate_bridge_first_source_v1.zip"
SOURCE_ROOT = BASE / "fixed_gate_bridge_first_source_v1"
OUTPUT = BASE / "fixed_gate_bridge_first_once_v1"
RESULT = BASE / "PFT_FIXED_GATE_BRIDGE_FIRST_TASK_RESULT_V1.json"
EVIDENCE = BASE / "PFT_FIXED_GATE_BRIDGE_FIRST_EVIDENCE_V1.zip"
SOURCE_SHA = "5ca1b53282845eda47fd4981f3739ba24fb260c5f8d2d02264932a656e7226cb"
RUNNER_FREEZE = "1ede0390c3bbaa6c93725b1b0ac56c6fae891a6b7c423dbb85eeecf22340f286"
EXPECTED = [{"path":"fixed_gate_bridge_v1/FIXED_GATE_BRIDGE_SPEC_V1.md","bytes":9268,"sha256":"b1cc61e9cb379bc5f09dc9a1946018995acbe9633feff35131bb187f03d662f3"},{"path":"fixed_gate_bridge_v1/SOURCE_FREEZE.json","bytes":4326,"sha256":"1ede0390c3bbaa6c93725b1b0ac56c6fae891a6b7c423dbb85eeecf22340f286"},{"path":"fixed_gate_bridge_v1/bridge_exact_bounds.py","bytes":10252,"sha256":"58618cae3a35054adbf35bb9d8ba16e6936390c000638640623fec4a5c4c9c77"},{"path":"fixed_gate_bridge_v1/bridge_fixtures.py","bytes":1825,"sha256":"4fa7ab1c328d1df0e3eaacef24d448c4d55c21eec16400416149c399717df14a"},{"path":"fixed_gate_bridge_v1/bridge_training.py","bytes":14606,"sha256":"3ce1e9b76a963c29bdda6f7cd99fbf8cc15a2cb433fd0d6383b6f55e5880eaf7"},{"path":"fixed_gate_bridge_v1/frozen_dependencies/dyadic_simplex_common.py","bytes":14350,"sha256":"390320be74b29e368b1857d5185d8bafbc8c27fba38c9ffa34885f6a92af0194"},{"path":"fixed_gate_bridge_v1/frozen_dependencies/dyadic_simplex_verifier.py","bytes":12623,"sha256":"6610d30c8fe0f4639dddaacd6d60e308688832eeb65075ba72245152d38c8383"},{"path":"fixed_gate_bridge_v1/frozen_dependencies/dyadic_simplex_writer.py","bytes":7428,"sha256":"ccc63ba58abd21bc7d3cde62de079b192b15bbce5edd61b9948b2c4cf7dd2a82"},{"path":"fixed_gate_bridge_v1/frozen_dependencies/gaussian_dyadic_reference.py","bytes":12273,"sha256":"8d5ea677bb5702757ca280c67c0668d3a067557803f972ab89ff263f57c1433c"},{"path":"fixed_gate_bridge_v1/frozen_dependencies/stage1_run_audit.py","bytes":16162,"sha256":"16019150e529e0fc76b7be6ed01b6232012259e932195ba7a74abf6b252921e3"},{"path":"fixed_gate_bridge_v1/frozen_dependencies/stage1_run_storage.py","bytes":12828,"sha256":"7a4171314f24e2b86494a811a312485bfb6230062c3c2ac50ffcf3f79509da3f"},{"path":"fixed_gate_bridge_v1/frozen_dependencies/verify_waterfill_exact.py","bytes":14365,"sha256":"9bc931e6da891149a832cd5022f6d91afb16706eb39e79d1f68083ba3c48e07c"},{"path":"fixed_gate_bridge_v1/frozen_dependencies/waterfill_exact.py","bytes":14368,"sha256":"a5ab58decd7075b787007296a1fd8abf663a15691b88c900c2ba8ed4f01bdecd"},{"path":"fixed_gate_bridge_v1/run_fixed_gate_bridge_once.py","bytes":16574,"sha256":"3e9578fe6e86c79c9663d070032b86d8ebbdcc413a53a4fb199863e62218673f"},{"path":"PROBABILITY_FIELD_FIXED_GATE_FINITE_PRECISION_BRIDGE_DESIGN_ZH.md","bytes":17884,"sha256":"fa53c9fdbcd68d49942755575d987f313afbdf94643326fa4d9ac26bba2dbd4d"},{"path":"STATIC_SOURCE_RECEIPT.json","bytes":652,"sha256":"81bc5852ef0589c87769483c6f8ee2f264b97d0d825bd5426229889229aa9eaa"}]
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
command = [sys.executable, "-I", "-B", str(SOURCE_ROOT/"fixed_gate_bridge_v1/run_fixed_gate_bridge_once.py"),
    "--dependency-root", str(SOURCE_ROOT/"fixed_gate_bridge_v1/frozen_dependencies"),
    "--output", str(OUTPUT), "--freeze-sha256", RUNNER_FREEZE]
before = resource.getrusage(resource.RUSAGE_CHILDREN)
started = time.perf_counter()
run = subprocess.run(command, capture_output=True, check=False)
wall = time.perf_counter() - started
after = resource.getrusage(resource.RUSAGE_CHILDREN)
report = {"schema": "pft.fixed-gate-bridge-first.task.v1", "actual_backend": "HeptaRuntime ROG operator CPU",
    "scientific_launches": 1, "automatic_retry": False, "returncode": run.returncode,
    "source_archive_sha256": SOURCE_SHA, "runner_freeze_sha256": RUNNER_FREEZE,
    "source_files": EXPECTED, "command": command, "python": sys.version,
    "complete_supervisor_process_wall_seconds": wall,
    "os_reaped_child_user_cpu_seconds": after.ru_utime-before.ru_utime,
    "os_reaped_child_system_cpu_seconds": after.ru_stime-before.ru_stime,
    "os_reaped_child_peak_rss_kib": after.ru_maxrss,
    "stdout": run.stdout.decode("utf-8", errors="replace"),
    "stderr": run.stderr.decode("utf-8", errors="replace"),
    "native_adoption": False, "additional_consensus_credit": 0}
for name, key in (("SUPERVISOR_RESULT.json","supervisor"), ("WORKER_RESULT.json","worker")):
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
raise SystemExit(0 if run.returncode == 0 and report["supervisor"].get("status") == "functional_plan_passed" else 1)
