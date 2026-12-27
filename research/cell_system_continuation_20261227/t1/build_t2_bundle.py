#!/usr/bin/env python3
"""Package frozen T2 source and public data for a real external CPU replay."""
import base64
import gzip
import hashlib
import io
import json
from pathlib import Path
import tarfile


WRAPPER = '''"""Offline T2 replay on exposed historical C; no fresh/native/RSI claim."""
import base64,gzip,hashlib,io,json,os,subprocess,sys,tarfile,time
from pathlib import Path,PurePosixPath
PAYLOAD = "__PAYLOAD__"
PAYLOAD_SHA256 = "__DIGEST__"
def main():
    started=time.perf_counter()
    data=base64.b64decode(PAYLOAD,validate=True)
    if hashlib.sha256(data).hexdigest()!=PAYLOAD_SHA256: raise ValueError("payload identity")
    output=Path.cwd();root=output/"hepta_t2_payload";root.mkdir(exist_ok=False)
    with tarfile.open(fileobj=io.BytesIO(gzip.decompress(data)),mode="r:") as archive:
        seen=set()
        for item in archive.getmembers():
            name=PurePosixPath(item.name)
            if not item.isfile() or name.is_absolute() or ".." in name.parts or item.name in seen: raise ValueError("archive path")
            seen.add(item.name)
            target=root/str(name);target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(archive.extractfile(item).read())
    manifest=json.loads((root/"BUNDLE_INPUTS.json").read_text())
    for row in manifest:
        raw=(root/row["path"]).read_bytes()
        if len(raw)!=row["bytes"] or hashlib.sha256(raw).hexdigest()!=row["sha256"]: raise ValueError("input identity: "+row["path"])
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1",OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1")
    launch=time.perf_counter();failure=None
    try:
        process=subprocess.run([sys.executable,"-B","run_t2.py","--run-name","t2_external"],cwd=root,env=env,capture_output=True,timeout=210,check=False)
        stdout,stderr,code=process.stdout,process.stderr,process.returncode
    except subprocess.TimeoutExpired as exc:
        stdout,stderr,code=exc.stdout or b"",exc.stderr or b"",124
        failure={"type":"TimeoutExpired","timeout_seconds":210}
    (output/"hepta_t2.stdout.log").write_bytes(stdout)
    (output/"hepta_t2.stderr.log").write_bytes(stderr)
    records=[]
    for item in sorted(root.rglob("*")):
        if item.is_file():
            raw=item.read_bytes();records.append({"path":str(item.relative_to(root)),"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw)})
    result={"scope":"external reference reproduction; runtime identity must be supplied by execution service","fresh_confirmation":False,"native_hia_calls":0,"new_agentd_acknowledgements":0,"payload_sha256":PAYLOAD_SHA256,"returncode":code,"failure":failure,"execution_wall_seconds":time.perf_counter()-launch,"total_wall_seconds":time.perf_counter()-started,"files":records}
    scores=root/"runs/t2_external/scores.json"
    if scores.exists(): result["T2_scores"]=json.loads(scores.read_text())
    forecasts=root/"runs/t2_external/future_forecasts.jsonl.gz"
    if forecasts.exists(): result["forecast_uncompressed_sha256"]=hashlib.sha256(gzip.decompress(forecasts.read_bytes())).hexdigest()
    (output/"hepta_t2_result.json").write_text(json.dumps(result,sort_keys=True,indent=2)+"\\n")
    with tarfile.open(output/"hepta_t2_artifacts.tar.gz","w:gz") as archive:
        for item in sorted((root/"runs").rglob("*")):
            if item.is_file(): archive.add(item,arcname=str(item.relative_to(root)))
        archive.add(root/"protocol",arcname="protocol")
        archive.add(root/"BUNDLE_INPUTS.json",arcname="BUNDLE_INPUTS.json")
    print(json.dumps({"returncode":code,"result":"hepta_t2_result.json","artifacts":"hepta_t2_artifacts.tar.gz","wall_seconds":result["total_wall_seconds"]},indent=2))
    if code: raise SystemExit(1)
if __name__=="__main__": main()
'''


def main():
    base = Path(__file__).resolve().parent
    root = base / "T2"
    inputs = json.loads((root / "FETCHED_SOURCES.json").read_text())
    names = [row["relative_path"] for row in inputs]
    names += ["FETCHED_SOURCES.json", "fit_t2.py", "frozen_temporal.py", "run_t2.py", "score_t2.py", "t2_methods.py", "protocol/T2.json", "protocol/CODE_LOCK.json"]
    contents = {}
    for name in sorted(names):
        raw = (root / name).read_bytes()
        contents[name] = raw
    for row in inputs:
        raw = contents[row["relative_path"]]
        if len(raw) != row["bytes"] or hashlib.sha256(raw).hexdigest() != row["sha256"]:
            raise AssertionError("frozen source changed: " + row["relative_path"])
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        if blob != row["git_blob"]:
            raise AssertionError("git blob mismatch: " + row["relative_path"])
    code_lock = json.loads(contents["protocol/CODE_LOCK.json"])
    for name, digest in code_lock["files"].items():
        if hashlib.sha256(contents[name]).hexdigest() != digest:
            raise AssertionError("code lock: " + name)
    manifest = [{"path": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()} for name, raw in sorted(contents.items())]
    contents["BUNDLE_INPUTS.json"] = (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode()
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w", format=tarfile.USTAR_FORMAT) as archive:
        for name, raw in sorted(contents.items()):
            entry = tarfile.TarInfo(name)
            entry.size, entry.mode, entry.mtime = len(raw), 0o644, 0
            archive.addfile(entry, io.BytesIO(raw))
    payload = gzip.compress(stream.getvalue(), mtime=0)
    digest = hashlib.sha256(payload).hexdigest()
    wrapper = WRAPPER.replace("__PAYLOAD__", base64.b64encode(payload).decode()).replace("__DIGEST__", digest).encode()
    compile(wrapper, "cloud_entry_t2.py", "exec")
    if len(wrapper) > 262144:
        raise AssertionError("source exceeds public-ml profile")
    (base / "cloud_entry_t2.py").write_bytes(wrapper)
    result = {"scope": "frozen offline reference T2 replay; no fresh confirmation", "source_file": "cloud_entry_t2.py", "source_sha256": hashlib.sha256(wrapper).hexdigest(), "source_bytes": len(wrapper), "payload_sha256": digest, "payload_gzip_bytes": len(payload), "inputs": manifest, "payload_file_count_including_manifest": len(contents)}
    (base / "T2_CLOUD_BUNDLE_MANIFEST.json").write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "inputs"}, indent=2))


if __name__ == "__main__":
    main()
