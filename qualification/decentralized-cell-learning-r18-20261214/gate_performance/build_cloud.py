"""Build a source-limit-bounded, lossless, self-contained R18 performance entry."""
import argparse
import base64
import hashlib
import json
import lzma
from pathlib import Path

HERE=Path(__file__).resolve().parent
TEMPLATE=r'''import base64, hashlib, json, lzma, os, pathlib, platform, resource, subprocess, sys, tempfile, time, zipfile
out=pathlib.Path.cwd()
outer_wall=time.perf_counter_ns();outer_cpu=time.process_time_ns()
before=resource.getrusage(resource.RUSAGE_CHILDREN)
compressed=base64.b85decode(PAYLOAD.encode())
if hashlib.sha256(compressed).hexdigest()!=COMPRESSED_SHA:raise ValueError("compressed identity")
packed=lzma.decompress(compressed,memlimit=134217728)
if len(packed)!=PACK_BYTES or hashlib.sha256(packed).hexdigest()!=PACK_SHA:
    raise ValueError("input pack identity")
header_bytes=int.from_bytes(packed[:8],"little")
if not 0<header_bytes<131072:raise ValueError("manifest length")
manifest=json.loads(packed[8:8+header_bytes])
if hashlib.sha256(packed[8:8+header_bytes]).hexdigest()!=MEMBER_MANIFEST_SHA:
    raise ValueError("member manifest identity")
offset=8+header_bytes;seen=set()
with tempfile.TemporaryDirectory(prefix="hepta-r18-gate-performance-") as directory:
    root=pathlib.Path(directory)
    for member in manifest["files"]:
        name=member["path"];p=pathlib.PurePosixPath(name)
        if p.is_absolute() or ".." in p.parts or name in seen:raise ValueError("unsafe/duplicate member")
        seen.add(name);size=member["bytes"]
        if not isinstance(size,int) or size<0 or offset+size>len(packed):raise ValueError("member extent")
        data=packed[offset:offset+size];offset+=size
        if hashlib.sha256(data).hexdigest()!=member["sha256"]:raise ValueError("member digest")
        target=root.joinpath(*p.parts);target.parent.mkdir(parents=True,exist_ok=True)
        with target.open("xb") as f:f.write(data)
    if offset!=len(packed):raise ValueError("trailing pack bytes")
    transport={"schema":"r18-gate-lossless-input-transport-v1","pack_bytes":PACK_BYTES,
        "pack_sha256":PACK_SHA,"compressed_sha256":COMPRESSED_SHA,
        "member_manifest_sha256":MEMBER_MANIFEST_SHA,"members":manifest["files"],
        "unpack_cpu_ns":time.process_time_ns()-outer_cpu,
        "unpack_wall_ns":time.perf_counter_ns()-outer_wall,
        "verified_before_execution":True,"network_required":False}
    if "--verify-only" in sys.argv:
        print(json.dumps({"verify_only":True,"files":len(seen),"pack_sha256":PACK_SHA}),flush=True)
    else:
        with (out/"gate_perf_transport.json").open("x") as f:json.dump(transport,f,indent=2,sort_keys=True);f.write("\n")
        results=root/"results";results.mkdir()
        command=[sys.executable,"-B",str(root/"performance/run.py"),"--fast",str(root/"fast"),
                 "--direct",str(root/"direct"),"--gate",str(root/"gate"),"--output",str(results)]
        error=None;child_wall=time.perf_counter_ns()
        with (results/"process_stdout.txt").open("x") as stdout,(results/"process_stderr.txt").open("x") as stderr:
            try:code=subprocess.run(command,cwd=root,stdout=stdout,stderr=stderr,timeout=550,check=False).returncode
            except subprocess.TimeoutExpired:code=124;error="child timeout550; partial evidence retained"
        child_wall=time.perf_counter_ns()-child_wall;after=resource.getrusage(resource.RUSAGE_CHILDREN)
        summary={}
        if (results/"results.json").is_file():
            try:summary=json.loads((results/"results.json").read_bytes())
            except (ValueError,OSError) as exc:error=(error or "")+"; result read error "+str(exc)
        members=[]
        for p in sorted(results.rglob("*")):
            if p.is_file():
                data=p.read_bytes();members.append({"path":str(p.relative_to(results)),"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()})
        with (results/"collected_manifest.json").open("x") as f:json.dump({"files":members},f,indent=2,sort_keys=True);f.write("\n")
        with zipfile.ZipFile(out/"gate_perf_artifacts.zip","x",zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
            for p in sorted(results.rglob("*")):
                if p.is_file():archive.write(p,str(p.relative_to(results)))
        complete=code==0 and summary.get("complete") is True and len(summary.get("runs",[]))==12
        report={"schema":"r18-gate-cloud-performance-execution-v1","pack_sha256":PACK_SHA,
                "performance_manifest_sha256":manifest["performance_manifest_sha256"],
                "qualified_gate_manifest_sha256":manifest["qualified_gate_manifest_sha256"],
                "experiment_exit_code":code,"error":error,"complete":complete,
                "timing_runs":len(summary.get("runs",[])),"child_wall_ns":child_wall,
                "child_cpu_seconds":after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
                "rusage_children_maxrss_before":before.ru_maxrss,
                "rusage_children_maxrss_after":after.ru_maxrss,
                "maxrss_scope":"cumulative kernel child-process maximum, not isolated experiment peak",
                "maxrss_units":"KiB on this Linux target; bytes on macOS",
                "outer_observed_cpu_ns":time.process_time_ns()-outer_cpu,
                "outer_wall_ns":time.perf_counter_ns()-outer_wall,
                "python":sys.version,"platform":platform.platform(),"cpu_count":os.cpu_count(),
                "requested_device":"cpu","shadow_enabled":False,"sparse_enabled":False,
                "artifact_bytes":(out/"gate_perf_artifacts.zip").stat().st_size,
                "artifact_sha256":hashlib.sha256((out/"gate_perf_artifacts.zip").read_bytes()).hexdigest()}
        with (out/"gate_perf_execution.json").open("x") as f:json.dump(report,f,indent=2,sort_keys=True);f.write("\n")
        print(json.dumps(report),flush=True)
        if not complete:raise SystemExit(code if code else 1)
'''

def digest(raw):return hashlib.sha256(raw).hexdigest()

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--fast",type=Path,default=HERE.parent/"r17_fast")
    p.add_argument("--direct",type=Path,default=HERE.parent/"r17_direct")
    p.add_argument("--gate",type=Path,default=HERE.parent/"r18_gate")
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    files={}
    perf=json.loads((HERE/"FROZEN_PERFORMANCE.json").read_text())
    for name,want in perf["files"].items():
        raw=(HERE/name).read_bytes()
        if digest(raw)!=want:raise ValueError("performance source "+name)
    fast=json.loads((args.fast/"FROZEN_IMPLEMENTATION.json").read_text())["files"]
    names=["FROZEN_IMPLEMENTATION.json","PROTOCOL.md","BACKEND_CLARIFICATION.md","fast_guard.py",
           "fast_blas.py","test_fast.py","references.py","run.py","inherited/r15_replay.py",
           "inherited/r16_replay.py","inherited/residual_guard.py","inherited/test_residual_guard.py",
           "inputs/cases.npz","expected/predictions-8-q24_exact.npz","expected/predictions-256-q24_exact.npz"]
    for name in names:
        raw=(args.fast/name).read_bytes()
        if name!="FROZEN_IMPLEMENTATION.json" and digest(raw)!=fast[name]:raise ValueError("fast member "+name)
        files["fast/"+name]=raw
    direct=json.loads((args.direct/"FROZEN_DIRECT.json").read_text())["files"]
    for name in ["FROZEN_DIRECT.json","PROTOCOL.md","direct_guard.py","run.py","test_direct.py"]:
        raw=(args.direct/name).read_bytes()
        if name!="FROZEN_DIRECT.json" and digest(raw)!=direct["direct/"+name]:raise ValueError("direct member")
        files["direct/"+name]=raw
    gate=json.loads((args.gate/"FROZEN_QUALIFICATION.json").read_text())["files"]
    for name in list(gate)+["FROZEN_QUALIFICATION.json"]:
        raw=(args.gate/name).read_bytes()
        if name in gate and digest(raw)!=gate[name]:raise ValueError("gate member")
        files["gate/"+name]=raw
    for name in ["PROTOCOL.md","ORDER.json","run.py","build_cloud.py","FROZEN_PERFORMANCE.json"]:
        files["performance/"+name]=(HERE/name).read_bytes()
    header={"schema":"r18-gate-input-members-v1",
            "performance_manifest_sha256":digest((HERE/"FROZEN_PERFORMANCE.json").read_bytes()),
            "qualified_gate_manifest_sha256":digest((args.gate/"FROZEN_QUALIFICATION.json").read_bytes()),
            "files":[{"path":name,"bytes":len(files[name]),"sha256":digest(files[name])} for name in sorted(files)]}
    header_raw=json.dumps(header,sort_keys=True,separators=(",",":")).encode()
    raw=len(header_raw).to_bytes(8,"little")+header_raw+b"".join(files[name] for name in sorted(files))
    compressed=lzma.compress(raw,preset=6)
    task=("PACK_SHA="+repr(digest(raw))+"\nPACK_BYTES="+repr(len(raw))+
          "\nMEMBER_MANIFEST_SHA="+repr(digest(header_raw))+"\nCOMPRESSED_SHA="+repr(digest(compressed))+
          "\nPAYLOAD="+repr(base64.b85encode(compressed).decode())+"\n"+TEMPLATE)
    compile(task,"r18_gate_cloud_task.py","exec")
    if len(task.encode())>262144:raise ValueError("source limit exceeded before any plan/execute")
    with args.output.open("x") as f:f.write(task)
    report={"schema":"r18-gate-cloud-build-v1","source_bytes":len(task.encode()),"source_sha256":digest(task.encode()),
            "pack_bytes":len(raw),"pack_sha256":digest(raw),"compressed_bytes":len(compressed),
            "compressed_sha256":digest(compressed),"member_manifest_sha256":digest(header_raw),
            "members":header["files"]}
    print(json.dumps(report,indent=2,sort_keys=True))

if __name__=="__main__":main()
