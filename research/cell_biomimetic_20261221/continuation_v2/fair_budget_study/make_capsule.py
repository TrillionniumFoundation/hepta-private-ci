"""Package frozen sources; never generate trial data in this command."""
import base64
import hashlib
import io
import json
from pathlib import Path
import zipfile

HERE = Path(__file__).resolve().parent
freeze_raw = (HERE / "SOURCE_FREEZE.json").read_bytes()
freeze = json.loads(freeze_raw)
stream = io.BytesIO()
with zipfile.ZipFile(stream, "w") as archive:
    for name in sorted([*freeze["files"], "SOURCE_FREEZE.json"]):
        raw = (HERE / name).read_bytes()
        if name != "SOURCE_FREEZE.json" and hashlib.sha256(raw).hexdigest() != freeze["files"][name]:
            raise RuntimeError("Frozen source changed: " + name)
        info = zipfile.ZipInfo(name, date_time=(2026, 12, 21, 0, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        archive.writestr(info, raw)
payload = stream.getvalue()
source = '''"""One frozen scientific run and one independent saved-data audit."""
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import zipfile
PAYLOAD = __PAYLOAD__
PAYLOAD_SHA = __PAYLOAD_SHA__
FREEZE_SHA = __FREEZE_SHA__
p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--workdir", type=Path, required=True)
p.add_argument("--artifact", type=Path, required=True)
p.add_argument("--execution-location", required=True)
a = p.parse_args()
a.workdir, a.artifact = a.workdir.resolve(), a.artifact.resolve()
if a.workdir in a.artifact.parents:
    raise RuntimeError("Archive must be outside source directory")
if a.artifact.exists():
    raise FileExistsError(a.artifact)
a.workdir.mkdir(parents=True, exist_ok=False)
source_dir = a.workdir / "source"
source_dir.mkdir()
raw = base64.b64decode(PAYLOAD)
assert hashlib.sha256(raw).hexdigest() == PAYLOAD_SHA
with zipfile.ZipFile(io.BytesIO(raw)) as archive:
    for item in archive.infolist():
        name = Path(item.filename)
        if name.is_absolute() or ".." in name.parts:
            raise RuntimeError("Unsafe source path")
        target = source_dir / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(archive.read(item))
evidence = a.workdir / "evidence_v1"
commands = [
 [sys.executable,"-B",str(source_dir/"run_fair_budget.py"),"--output",str(evidence),
  "--expected-freeze-sha256",FREEZE_SHA,"--execution-location",a.execution_location],
 [sys.executable,"-B",str(source_dir/"verify_fair_budget.py"),"--evidence",str(evidence),
  "--expected-freeze-sha256",FREEZE_SHA,"--report",str(evidence/"INDEPENDENT_CHECK.json")]]
results = []
try:
    for index, command in enumerate(commands):
        done = subprocess.run(command, timeout=1700, check=False, capture_output=True, text=True)
        (a.workdir/("stage_"+str(index)+".stdout.txt")).write_text(done.stdout)
        (a.workdir/("stage_"+str(index)+".stderr.txt")).write_text(done.stderr)
        results.append({"stage":index,"returncode":done.returncode,"command":command})
        print(json.dumps(results[-1]), flush=True)
        if done.returncode:
            break
except Exception as error:
    results.append({"exception":type(error).__name__,"message":str(error)})
success = len(results)==2 and all(r.get("returncode")==0 for r in results)
receipt = {"status":"PASS" if success else "FAILED_OR_INCOMPLETE", "freeze_sha256":FREEZE_SHA,
 "execution_location_operator_label":a.execution_location,"stages":results,
 "provider_attestation":"must be supplied separately; location label proves no provider"}
(a.workdir/"CAPSULE_RESULT.json").write_text(json.dumps(receipt,indent=2)+"\\n")
a.artifact.parent.mkdir(parents=True, exist_ok=True)
with tarfile.open(a.artifact,"w:gz",compresslevel=6) as archive:
    archive.add(a.workdir,arcname="fair_budget_study",recursive=True)
raw = a.artifact.read_bytes()
print(json.dumps({"status":receipt["status"],"artifact":str(a.artifact),"artifact_bytes":len(raw),
 "artifact_sha256":hashlib.sha256(raw).hexdigest(),"freeze_sha256":FREEZE_SHA}),flush=True)
if len(raw)>128*1024*1024:
    raise RuntimeError("Artifact exceeds transport limit")
sys.exit(0 if success else 1)
'''
source = source.replace("__PAYLOAD__", repr(base64.b64encode(payload).decode()))
source = source.replace("__PAYLOAD_SHA__", repr(hashlib.sha256(payload).hexdigest()))
source = source.replace("__FREEZE_SHA__", repr(hashlib.sha256(freeze_raw).hexdigest()))
raw = source.encode()
if len(raw) >= 256 * 1024:
    raise RuntimeError("Capsule exceeds source limit")
(HERE / "RUN_CAPSULE.py").write_bytes(raw)
manifest = {"source_freeze_sha256": hashlib.sha256(freeze_raw).hexdigest(),
            "capsule_sha256": hashlib.sha256(raw).hexdigest(), "capsule_bytes": len(raw),
            "bundle_sha256": hashlib.sha256(payload).hexdigest(), "bundle_bytes": len(payload),
            "packager_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "status": "packaged only; no trial execution"}
(HERE / "CAPSULE_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")
print(json.dumps(manifest))
