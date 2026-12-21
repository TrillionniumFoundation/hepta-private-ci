"""Deploy the already-published source/input bytes only; no model execution."""
from pathlib import Path, PurePosixPath
import base64
import hashlib
import io
import json
import os
import sys
import zipfile

ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/pft-functional-kl-actual-v1-aa90530a")
EXPECTED_ARCHIVE = "bb5bdfc240cbfd7351bb0a04eaddc50a48c69eafdd512a7337c935d667a8856a"
EXPECTED_WRAPPER = "62b8a17fb2b0714d6a10c843d164b6ce52780087412053baad2983d550bf0f21"
BASE_RELATIVE = Path("repo/research/pft_boundary_solver_20261214/continuation_20261220")
payload = json.loads(sys.stdin.buffer.read(1048577))
archive = base64.b64decode(payload["archive_base64"],validate=True)
wrapper = base64.b64decode(payload["wrapper_base64"],validate=True)
manifest = payload["manifest"]
if hashlib.sha256(archive).hexdigest() != EXPECTED_ARCHIVE:
    raise ValueError("registered source/input transport differs")
if hashlib.sha256(wrapper).hexdigest() != EXPECTED_WRAPPER:
    raise ValueError("registered launch wrapper differs")
if manifest["archive_sha256"] != EXPECTED_ARCHIVE or manifest["archive_bytes"] != len(archive):
    raise ValueError("deployment manifest transport identity differs")
files = {}
with zipfile.ZipFile(io.BytesIO(archive)) as z:
    infos = z.infolist()
    if len(infos) != 33 or len({i.filename for i in infos}) != 33:
        raise ValueError("source/input member count or uniqueness differs")
    if set(z.namelist()) != set(manifest["files"]):
        raise ValueError("exact transport membership differs")
    for info in infos:
        name = PurePosixPath(info.filename)
        if name.is_absolute() or ".." in name.parts or str(name) != info.filename or info.is_dir():
            raise ValueError("invalid transport member path")
        expected = manifest["files"][info.filename]
        if info.file_size != expected["bytes"]:
            raise ValueError("declared source/input member size differs")
        data = z.read(info)
        if len(data) != expected["bytes"] or hashlib.sha256(data).hexdigest() != expected["sha256"]:
            raise ValueError("exact source/input member identity differs")
        files[info.filename] = data
stage, final = ROOT / ".actual_source_stage_v1", ROOT / "actual_source_v1"
launch, receipt_path = ROOT / "launch_actual_once.py", ROOT / "DEPLOYMENT_RECEIPT_v1.json"
for path in (stage,final,launch,receipt_path):
    if path.exists() or path.is_symlink():
        raise ValueError("create-only deployment identity already exists: " + str(path))
stage.mkdir(parents=True,exist_ok=False)
for name,data in files.items():
    path = stage / BASE_RELATIVE / name
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as stream:stream.write(data)
for name,expected in manifest["files"].items():
    path = stage / BASE_RELATIVE / name
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected["sha256"]:
        raise ValueError("independent deployed file readback differs")
with launch.open("xb") as stream:stream.write(wrapper)
if hashlib.sha256(launch.read_bytes()).hexdigest() != EXPECTED_WRAPPER:
    raise ValueError("independent launch wrapper readback differs")
os.rename(stage,final)
receipt = {"schema":"pft.functional-kl-actual.deployment-receipt.v1",
           "source_commit":"d7fb3b6e42feeb627d45b7c5c96c590ca4bcd1d6",
           "mock_results_commit":"701fcddbbf23b2dfbb019c7be58a35ee52e6e4fe",
           "source_freeze_sha256":"1fea64d51244f2b31b201062e8f78bc0e63fabb7b2e8893f97d065b4899c6eb2",
           "archive_sha256":EXPECTED_ARCHIVE,"wrapper_sha256":EXPECTED_WRAPPER,
           "source_destination":str(final/BASE_RELATIVE),
           "source_input_file_count":33,"every_file_independently_read_back":True,
           "npz_members_read":0,"model_loads":0,"solver_calls":0,
           "scientific_study_started":False,"complete_model_runtime_preflight":False}
with receipt_path.open("x") as stream:json.dump(receipt,stream,indent=2);stream.write("\n")
print(json.dumps(receipt),flush=True)

