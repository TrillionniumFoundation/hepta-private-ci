"""Normal Colab task: stage exact reference bytes, run once, preserve all originals."""
import base64
import datetime
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback
import zipfile

PAYLOAD = "PAYLOAD_BASE64"
started = time.perf_counter()
stage = Path.cwd()/"RANK_ONE_PAYLOAD"
stage.mkdir(exist_ok=False)
sources = stage/"sources"
sources.mkdir()
record = dict(schema="rank-one-colab-execution-v1",complete=False,
              started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
              python=sys.version,python_executable=sys.executable,model_forwards=0,
              package_installation=False,automatic_retry=False,child_dispatched=False,fatal=None)
child = None
try:
    payload = json.loads(base64.b64decode(PAYLOAD,validate=True))
    if set(payload)!= {"files","sha256"} or set(payload["files"])!=set(payload["sha256"]):
        raise ValueError("Exact frozen source mapping required")
    for name, value in payload["files"].items():
        if Path(name).name!=name:
            raise ValueError("Plain declared source filenames required")
        raw = value.encode()
        if hashlib.sha256(raw).hexdigest()!=payload["sha256"][name]:
            raise ValueError("Source identity mismatch")
        with (sources/name).open("xb") as stream:
            stream.write(raw)
    record["source_sha256"] = payload["sha256"]
    record["mpmath_version"] = importlib.metadata.version("mpmath")
    if record["mpmath_version"]!="1.3.0":
        raise ValueError("Frozen mpmath1.3.0 environment unavailable; no installation or retry")
    with (stage/"ADMISSION.original.json").open("x") as stream:
        json.dump(record,stream,indent=2)
    command = [sys.executable,"-I","-B",str(sources/"execute_once.py"),str(stage/"execution")]
    with (stage/"WRAPPER_STDOUT.original.txt").open("xb") as out, (stage/"WRAPPER_STDERR.original.txt").open("xb") as err:
        child = subprocess.Popen(command,stdout=out,stderr=err)
        record.update(child_dispatched=True,command=command)
        try:
            code = child.wait(timeout=110)
        except subprocess.TimeoutExpired:
            child.kill()
            code = child.wait()
            record["timed_out"] = True
    record["child_exit_code"] = code
    if code!=0:
        raise RuntimeError("Frozen once-only audit failed")
    inner = json.loads((stage/"execution/END.original.json").read_text())
    result = json.loads((stage/"execution/results/RESULT.json").read_text())
    if not inner["complete"] or result["checks"]!=315 or result["passed"]!=315 or result["failure"]:
        raise RuntimeError("Outer return and complete scientific result differ")
    record.update(complete=True,scientific_result=result,child_receipt=inner)
except BaseException:
    record["fatal"] = traceback.format_exc()
finally:
    if child is not None and child.poll() is None:
        child.kill()
        record["cleanup_exit_code"] = child.wait()
    record.update(finished_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  task_wall_seconds=time.perf_counter()-started)
    with (stage/"COLAB_PHASE.original.json").open("x") as stream:
        json.dump(record,stream,indent=2)
    files = {str(p.relative_to(stage)):p.read_bytes() for p in sorted(stage.rglob("*")) if p.is_file()}
    files["COLAB_JOB.executed.py"] = Path(__file__).read_bytes()
    archive = Path.cwd()/"RANK_ONE_COLAB_ORIGINALS.zip"
    with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for name,raw in files.items():
            z.writestr(name,raw)
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None or set(z.namelist())!=set(files) or any(z.read(n)!=v for n,v in files.items()):
            raise RuntimeError("Original archive differs")
    data = archive.read_bytes()
    record["archive"] = dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),
                           all_members_byte_verified=True,members={n:dict(bytes=len(v),sha256=hashlib.sha256(v).hexdigest()) for n,v in files.items()})
    if len(data)>2097152 or time.perf_counter()-started>180:
        record.update(complete=False,artifact_or_wall_contract_exceeded=True)
    with (Path.cwd()/"RANK_ONE_COLAB_EXECUTION.json").open("x") as stream:
        json.dump(record,stream,indent=2)
        stream.write("\n")
print(json.dumps(dict(complete=record["complete"],fatal=record["fatal"],archive=record["archive"]["sha256"])),flush=True)
raise SystemExit(0 if record["complete"] else 4)

