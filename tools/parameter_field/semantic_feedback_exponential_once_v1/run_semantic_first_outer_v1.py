"""Run the frozen semantic exponential seven-group profile exactly once."""
import hashlib, json, os, resource, subprocess, sys, time, zipfile
from pathlib import Path
START = time.perf_counter()
BASE = Path("/home/qian-qi/.local/share/hepta-pft/research-20270102-05110")
SOURCE_ZIP = BASE/"semantic_exponential_first_source_v1.zip"
SOURCE_ROOT = BASE/"semantic_exponential_first_source_v1"
OUTPUT = BASE/"semantic_exponential_first_once_v1"
LOCK = BASE/"semantic_exponential_first_once_v1.lock"
RESULT = BASE/"PFT_SEMANTIC_EXPONENTIAL_FIRST_TASK_RESULT_V1.json"
EVIDENCE = BASE/"PFT_SEMANTIC_EXPONENTIAL_FIRST_EVIDENCE_V1.zip"
SOURCE_SHA = "5f8305eeff7d7102d168663df26f889ce206229a4f4b45a91fac1417bf77293b"
FREEZE = "2ec311cf21616eb3929e33a3858b340bafa46c8a4f9c7f264aa9f20a21a91a64"
EXPECTED = [{"bytes":2194,"path":"once/EXECUTION_FREEZE.json","sha256":"2ec311cf21616eb3929e33a3858b340bafa46c8a4f9c7f264aa9f20a21a91a64"},{"bytes":887,"path":"once/RUNNER_PREPARATION_RECEIPT.json","sha256":"f92b6c8d5827ca3f05c3add5b67f121d93a711abcb7a14ca6bad044470d33ca6"},{"bytes":1022,"path":"once/RUNNER_STATIC_PARSE.json","sha256":"c5b53a73290992814516e6eb46aea64c43564d94581a1a7e1f571aba83db19f3"},{"bytes":9743,"path":"once/SEMANTIC_EXPONENTIAL_ONCE_SPEC_V1_ZH.md","sha256":"d00cbf21824683e71aba6ce1c27ab57c53e03f30090bd2f7072bd390c51b5416"},{"bytes":19472,"path":"once/check_semantic_once_metadata.py","sha256":"4f854fa48b7b64323b522dd28a7a882b6bf87dbf9794495926551b4656ad4dcc"},{"bytes":23557,"path":"once/run_semantic_exponential_once.py","sha256":"fd2a30bfa068e6a6a779d896ceb002e77813585f1761dda8997f0588161e53af"},{"bytes":18051,"path":"once/semantic_once_audit.py","sha256":"230a6cd64e4c90359b8b229b1ee7ab7bce87de015d8aed101ca42f3d5f8fdd75"},{"bytes":1036,"path":"science/PREPARATION_RECEIPT.json","sha256":"4135481dabd5b4d113e7ac3c7c651854c87e237aea0789b015940980b8152fe9"},{"bytes":12500,"path":"science/SEMANTIC_EXPONENTIAL_PROFILE_PROOF_ZH.md","sha256":"f196f066de62bcb122744028618980bdbb8059d8606b2f33d864beac1bdd7bd4"},{"bytes":9218,"path":"science/SEMANTIC_EXPONENTIAL_PROFILE_SPEC_V1_ZH.md","sha256":"b4ff8e168bc427a746b2a698cb8025f8015273b3f28214be7ffa32e0a1761c1d"},{"bytes":2121,"path":"science/SOURCE_FREEZE.json","sha256":"564b9e5f4dc1c709b9b062225e8833db0d2b02cdc083170e4b9cdd09ed872740"},{"bytes":1276,"path":"science/STATIC_PARSE.json","sha256":"219b3b75e8417e48b5f76a9ddf251c863a838d149339dc216dc7e9dd270d373d"},{"bytes":12273,"path":"science/frozen_dependencies/gaussian_dyadic_reference.py","sha256":"8d5ea677bb5702757ca280c67c0668d3a067557803f972ab89ff263f57c1433c"},{"bytes":1724,"path":"science/semantic_exponential_fixtures.py","sha256":"911583676c9cb9bd9e7b14668d91074f7a0740528695cc6538c937e91771844e"},{"bytes":18345,"path":"science/semantic_exponential_profile.py","sha256":"167a48862a6c8b4b943b090d936fe85b65157b1d83a26c65240eec5585f5cd8a"},{"bytes":11613,"path":"science/semantic_exponential_storage.py","sha256":"39d487e7f991bc8179541db8b76a23ed275e214afe7620f5eede179d40ff3bca"},{"bytes":12264,"path":"science/test_semantic_exponential_profile.py","sha256":"d0520f005e4200a0a562ebe15af67103fd8bb951bc5375ff12b12e0d38253f19"}]
if any(p.exists() for p in (SOURCE_ROOT, OUTPUT, LOCK, RESULT, EVIDENCE)):
    raise SystemExit("create-only first-run path exists; no execution")
raw = SOURCE_ZIP.read_bytes()
if len(raw) != 56151 or hashlib.sha256(raw).hexdigest() != SOURCE_SHA:
    raise SystemExit("source archive byte identity mismatch; no execution")
with zipfile.ZipFile(SOURCE_ZIP) as archive:
    if sorted(archive.namelist()) != sorted(row["path"] for row in EXPECTED):
        raise SystemExit("source roster mismatch; no execution")
    SOURCE_ROOT.mkdir(exist_ok=False)
    for row in EXPECTED:
        name = row["path"]
        if Path(name).is_absolute() or ".." in Path(name).parts:
            raise SystemExit("invalid source member path")
        if archive.getinfo(name).file_size != row["bytes"]:
            raise SystemExit("source member size mismatch")
        data = archive.read(name)
        if hashlib.sha256(data).hexdigest() != row["sha256"]:
            raise SystemExit("source member identity mismatch")
        path = SOURCE_ROOT/name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            if stream.write(data) != len(data):
                raise OSError("short deployment write")
command = [sys.executable, "-I", "-B", str(SOURCE_ROOT/"once/run_semantic_exponential_once.py"),
           "--source-root", str(SOURCE_ROOT/"science"), "--output", str(OUTPUT),
           "--once-lock", str(LOCK), "--freeze-sha256", FREEZE]
before = resource.getrusage(resource.RUSAGE_CHILDREN)
started = time.perf_counter()
run = subprocess.run(command, capture_output=True, check=False)
wall = time.perf_counter()-started
after = resource.getrusage(resource.RUSAGE_CHILDREN)
report = {
    "schema": "pft.semantic-exponential-first.task.v1",
    "actual_backend": "HeptaRuntime ROG operator CPU",
    "scientific_launches": 1, "automatic_retry": False, "returncode": run.returncode,
    "source_archive_sha256": SOURCE_SHA, "execution_freeze_sha256": FREEZE,
    "scientific_source_freeze_sha256": "564b9e5f4dc1c709b9b062225e8833db0d2b02cdc083170e4b9cdd09ed872740",
    "source_files": EXPECTED, "command": command, "python": sys.version,
    "complete_controller_process_wall_seconds": wall,
    "os_reaped_child_user_cpu_seconds": after.ru_utime-before.ru_utime,
    "os_reaped_child_system_cpu_seconds": after.ru_stime-before.ru_stime,
    "os_reaped_child_peak_rss_kib": after.ru_maxrss,
    "stdout": run.stdout.decode("utf-8", errors="replace"),
    "stderr": run.stderr.decode("utf-8", errors="replace"),
    "native_adoption": False, "additional_consensus_credit": 0}
for name, key in (("RUN_RESULT.json", "controller"), ("WORKER_RESULT.json", "worker"),
                  ("METADATA_CHECK.json", "metadata_check"), ("DELIVERY_RECEIPT.json", "delivery")):
    path = OUTPUT/name
    if path.is_file() and path.stat().st_size <= 8*1024**2:
        data = path.read_bytes()
        report[key] = json.loads(data)
        report[key+"_file_sha256"] = hashlib.sha256(data).hexdigest()
    else:
        report[key] = {"status": "missing-or-incomplete", "qualified": False}
files = []
for root, prefix in ((SOURCE_ROOT, "deployment_source"), (OUTPUT, "output")):
    if root.exists():
        for path in sorted(root.rglob("*")):
            if path.is_symlink():
                raise SystemExit("evidence symlink; original output retained")
            if path.is_file():
                files.append((path, prefix+"/"+path.relative_to(root).as_posix()))
if LOCK.is_file():
    files.append((LOCK, "outer_once_lock.json"))
if len(files) > 512 or sum(p.stat().st_size for p,_ in files) > 128*1024**2:
    raise SystemExit("outer evidence budget; original output retained")
members = []
with zipfile.ZipFile(EVIDENCE, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
    for path, name in files:
        data = path.read_bytes()
        archive.writestr(name, data)
        members.append({"path": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
data = EVIDENCE.read_bytes()
with EVIDENCE.open("r+b") as stream:
    os.fsync(stream.fileno())
report["archive"] = {"path": str(EVIDENCE), "bytes": len(data),
                     "sha256": hashlib.sha256(data).hexdigest(), "files": members}
report["outer_wall_seconds_before_final_receipt_encoding"] = time.perf_counter()-START
report["nested_cpu_observations_overlap"] = True
report["qualified"] = (run.returncode == 0 and
                       report["controller"].get("status") == "functional_plan_passed" and
                       report["metadata_check"].get("metadata_valid") is True and
                       report["delivery"].get("qualified") is True)
with RESULT.open("x", encoding="utf-8") as stream:
    json.dump(report, stream, sort_keys=True, indent=2, allow_nan=False)
    stream.write("\n")
    stream.flush()
    os.fsync(stream.fileno())
print(json.dumps({"qualified": report["qualified"], "returncode": run.returncode,
    "receipt": str(RESULT), "archive": str(EVIDENCE), "archive_bytes": len(data),
    "archive_sha256": report["archive"]["sha256"]}), flush=True)
raise SystemExit(0 if report["qualified"] else 1)
