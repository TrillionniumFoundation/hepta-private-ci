"""Resume the canonical HCSN archive writer with fsynced Git blob acceptances.

The original archive module retains its sole owner lock, expected Git identities,
collision checks, ordinary ref update and readback. This adapter only memoizes
successful immutable blob creations for this repository. One controlled restart
tests durable resume before the tree/ref stages. No science process is managed.
"""
from datetime import datetime, timezone
from pathlib import Path
import argparse
import base64
import hashlib
import importlib.util
import json
import os
import sys
import uuid

PUBLISH_SHA = "64303c005f5261382107ec56ecccec111a1d1bbf9e12f2e2cd574c035003e9cc"
RECORD_SHA = "55fa4b75a357413083708ad6ba83949a94f402e69d7d5f921fea5f01711f4221"
SUPERVISOR_SHA = "924366d2a341f9577baec0fb97d62a1ad4143e0cf130c000d111488262d3da17"
EXPECTED_REPO = "TrillionniumFoundation/hepta-private-ci"
class SafeRestart(BaseException):
    pass

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def utc():
    return datetime.now(timezone.utc).isoformat()

def save(path, obj):
    payload=(json.dumps(obj,sort_keys=True)+"\n").encode()
    tmp=path.with_name("."+path.name+"."+uuid.uuid4().hex+".tmp")
    with tmp.open("xb") as f:
        f.write(payload);f.flush();os.fsync(f.fileno())
    os.replace(tmp,path)
    fd=os.open(str(path.parent),os.O_RDONLY)
    try: os.fsync(fd)
    finally: os.close(fd)

def event(area,kind,**fields):
    rec=dict(event=kind,at=utc(),**fields)
    with (area/"events.jsonl").open("a") as f:
        f.write(json.dumps(rec,sort_keys=True)+"\n");f.flush();os.fsync(f.fileno())
    print(json.dumps(rec,sort_keys=True),flush=True)

def load_module(root):
    src=root/"continuation-tools-counts-callback-v3"
    if digest(src/"publish_rounds.py")!=PUBLISH_SHA or digest(src/"study_records.py")!=RECORD_SHA or digest(root/"supervise.py")!=SUPERVISOR_SHA:
        raise ValueError("source identity changed")
    sys.path.insert(0,str(src))
    spec=importlib.util.spec_from_file_location("original_archive_writer",src/"publish_rounds.py")
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    if module.REPO!=EXPECTED_REPO or module.BRANCH!="research/hcsn-bridge-ranking-nov30":
        raise ValueError("publication destination changed")
    fixed=root/"continuation-state/strict-turn-tools-1130-v1/study_records.indexfix_candidate.py"
    if digest(fixed)!="82805ba8208aef19e4e75c2f327923f4fe2f76b05bfa17bd583a11d8ab3e3c24":
        raise ValueError("tested snapshot module identity changed")
    implementation=importlib.util.spec_from_file_location("hcsn_verified_snapshot",fixed)
    fixed_module=importlib.util.module_from_spec(implementation);implementation.loader.exec_module(fixed_module)
    module.snapshot_for_round=fixed_module.snapshot_for_round
    return module

def adapter(module,area,generation,restart_test):
    original=module.request
    cache=area/"objects";cache.mkdir(exist_ok=True)
    reused=set()
    def request(method,path,body=None,missing=False):
        if (method,path)!=("POST","git/blobs"):
            try: return original(method,path,body,missing)
            except RuntimeError as exc:
                # A tree cannot reference a collected loose blob. Reprove every
                # cached object in that case instead of accepting stale state.
                if (method,path)==("POST","git/trees") and "422" in str(exc):
                    for entry in body.get("tree",[]):
                        f=cache/(entry["sha"]+".json")
                        if f.exists():f.unlink()
                    event(area,"tree_rejected_reverify",generation=generation)
                raise
        if body.get("encoding")!="base64": raise ValueError("unexpected codec")
        raw=base64.b64decode(body["content"],validate=True)
        sha=module.blob_id(raw);path_cache=cache/(sha+".json");wanted=(sha,len(raw),hashlib.sha256(raw).hexdigest())
        if path_cache.exists():
            record=json.loads(path_cache.read_text())
            if (record["sha"],record["bytes"],record["sha256"])!=wanted or record["repo"]!=EXPECTED_REPO:
                raise ValueError("cached content differs")
            if sha not in reused:
                event(area,"reused_remote_acceptance",sha=sha,generation=generation,accepted_generation=record["generation"])
                reused.add(sha)
            return {"sha":sha}
        resp=original(method,path,body,missing)
        if resp.get("sha")!=sha:raise ValueError("remote object identity mismatch")
        record=dict(sha=sha,bytes=len(raw),sha256=wanted[2],repo=EXPECTED_REPO,generation=generation,at=utc())
        save(path_cache,record)
        event(area,"confirmed_remote_blob",sha=sha,bytes=len(raw),generation=generation)
        if restart_test and not (area/"restart-armed.json").exists() and len(list(cache.glob("*.json")))>=3:
            save(area/"restart-armed.json",dict(generation=generation,at=utc(),object=sha))
            raise SafeRestart()
        return resp
    return request

def run(root):
    module=load_module(root)
    area=root/"continuation-state"/"archive-resume-81306b1f"
    area.mkdir(mode=0o700,exist_ok=True)
    generation=uuid.uuid4().hex
    event(area,"start_original_writer_generation",generation=generation,publisher_sha256=PUBLISH_SHA)
    module.request=adapter(module,area,generation,True)
    try:
        module.archive(root)
    except SafeRestart:
        event(area,"safe_blob_boundary_restart",generation=generation)
        os.execv(sys.executable,[sys.executable,"-u",str(Path(__file__).resolve()),str(root)])
def regression(root):
    import tempfile
    module=load_module(root); actual=module.request
    with tempfile.TemporaryDirectory() as d:
        area=Path(d);calls=[]
        def fake(method,path,body=None,missing=False):
            calls.append(path)
            if path=="git/trees":raise RuntimeError("GitHub POST failed: 422")
            raw=base64.b64decode(body["content"]);return {"sha":module.blob_id(raw)}
        module.request=fake; raw=b"original archive regression";oid=module.blob_id(raw)
        body=dict(encoding="base64",content=base64.b64encode(raw).decode())
        one=adapter(module,area,"1",False);assert one("POST","git/blobs",body)["sha"]==oid
        second=adapter(module,area,"2",False);assert second("POST","git/blobs",body)["sha"]==oid and len(calls)==1
        try:second("POST","git/trees",{"tree":[{"sha":oid}]})
        except RuntimeError:pass
        else: raise ValueError("422 handling failed")
        assert not (area/"objects"/(oid+".json")).exists()
        assert second("POST","git/blobs",body)["sha"]==oid and len(calls)==3
        f=area/"objects"/(oid+".json");data=json.loads(f.read_text());data["bytes"]+=1;save(f,data)
        try:second("POST","git/blobs",body)
        except ValueError:pass
        else: raise ValueError("tamper rejection failed")
        module.request=actual
    print(json.dumps(dict(regression="passed",cases=4,publisher_sha256=PUBLISH_SHA)),flush=True)
if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("root",type=Path);parser.add_argument("--regression",action="store_true")
    a=parser.parse_args(); (regression if a.regression else run)(a.root.resolve())
