"""Materialize the published HIA metadata r2 source and compile syntax only."""
import ast
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback

START=time.monotonic()
PACKET=Path("/home/qian-qi/work/ndu-head-action-oracle-29c21622-20261225-v1/HIA_METADATA_R2_PACKET.original.json")
OUT=Path("/home/qian-qi/work/ndu-head-action-oracle-29c21622-20261225-v1/hia_metadata_r2_source")
EXPECTED_PACKET="d27cb6c19b1be4027a81f8d1896e0e9c334d3c12a91cce229475a54af489a7e0"
EXPECTED_MANIFEST="55535f4f1e96978857ab48f4ba37fe5c5da54e9214b84b013ddbc5c1e6c1f188"

def write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as f:
        f.write(data);f.flush();os.fsync(f.fileno())

def record(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def main():
    os.umask(0o077)
    OUT.mkdir(exist_ok=False)
    failure=None
    rows={}
    syntax=[]
    try:
        raw=PACKET.read_bytes()
        if len(raw)!=296339 or hashlib.sha256(raw).hexdigest()!=EXPECTED_PACKET:
            raise ValueError("Original r2 packet differs")
        packet=json.loads(raw)
        files=packet["files"]
        if len(files)!=27:
            raise ValueError("Expected exactly 27 candidate files")
        mf=files["SOURCE_MANIFEST.json"].encode("utf-8")
        if hashlib.sha256(mf).hexdigest()!=EXPECTED_MANIFEST:
            raise ValueError("Source manifest differs")
        members=json.loads(mf)["files"]
        if set(files)!=set(members)|{"SOURCE_MANIFEST.json"}:
            raise ValueError("Source inventory differs")
        for name,text in files.items():
            rel=Path(name)
            if rel.is_absolute() or ".." in rel.parts or "\\" in name:
                raise ValueError("Unsafe member")
            data=text.encode("utf-8")
            actual=record(data)
            if name!="SOURCE_MANIFEST.json" and members[name]!=actual:
                raise ValueError("Source member differs: "+name)
            path=OUT/"source"/rel
            write(path,data)
            if path.read_bytes()!=data:
                raise ValueError("Materialized bytes differ")
            rows[name]=actual
            if name.endswith(".py"):
                ast.parse(text,filename=name)
                compile(text,name,"exec",dont_inherit=True)
                syntax.append(name)
        outcome={"passed":True,"role":"static_source_materialization",
            "source_manifest":EXPECTED_MANIFEST,"packet":record(raw),
            "files":rows,"AST_compile_only":syntax,"candidate_imports":0,
            "mapping_qualifications":0,"metadata_capture_calls":0,
            "solver_calls":0,"native_calls":0,"model_calls":0,
            "wall_seconds":time.monotonic()-START}
        write(OUT/"STATIC_PREPARATION.json",(json.dumps(outcome,sort_keys=True,indent=2)+"\n").encode())
    except BaseException as exc:
        failure={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
        try:write(OUT/"FAILURE.json",(json.dumps(failure,indent=2)+"\n").encode())
        except BaseException:traceback.print_exc()
        traceback.print_exc()
    finally:
        result={"passed":failure is None,"files":len(rows),"AST_compile_only":len(syntax),
                "error":failure,"wall_seconds":time.monotonic()-START}
        try:write(OUT/"PROCESS.json",(json.dumps(result,indent=2)+"\n").encode())
        except BaseException:
            failure={"stage":"process_record"};traceback.print_exc()
        print(json.dumps(result),flush=True)
    return 0 if failure is None else 1

if __name__=="__main__":
    raise SystemExit(main())
