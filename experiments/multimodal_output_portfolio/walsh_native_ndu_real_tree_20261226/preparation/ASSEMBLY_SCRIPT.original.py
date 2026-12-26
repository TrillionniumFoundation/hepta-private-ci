"""Create-only source assembly and AST/compile-only; no candidate imports."""
import ast
import difflib
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback
import zipfile

def digest(data):
    return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}

def json_bytes(value):
    return (json.dumps(value,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+"\n").encode()

def write(path,raw):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    first=None
    try:
        remaining=memoryview(raw)
        while remaining:
            count=os.write(fd,remaining)
            if type(count) is not int or not 0<count<=len(remaining):
                raise OSError("Nonprogressing create-only metadata write")
            remaining=remaining[count:]
        os.fsync(fd)
    except BaseException as e:first=e
    finally:
        try:os.close(fd)
        except BaseException as e:
            if first is None:first=e
    if first is not None:raise first
    if path.read_bytes()!=raw:raise OSError("Complete metadata readback differs")
    return digest(raw)

def save(path,value):
    return write(path,json_bytes(value))

def bounded(path,wanted,cap):
    p=Path(path)
    if not p.is_absolute() or any(a.is_symlink() for a in (p,*p.parents)):
        raise ValueError("Absolute original path without symlinks")
    st=p.stat()
    if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or not 0<=st.st_size<=cap:
        raise ValueError("Bounded single-link original")
    raw=p.read_bytes();after=p.stat()
    if (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns):
        raise ValueError("Original changed during metadata read")
    if digest(raw)!=wanted:raise ValueError("Original source identity differs: "+str(p))
    return raw

def relative(name):
    p=Path(name)
    if p.is_absolute() or ".." in p.parts or p.as_posix()!=name:
        raise ValueError("Canonical relative source name")
    return p

def inventory(root):
    out={}
    for p in sorted(root.rglob("*")):
        if p.is_symlink():raise ValueError("Unexpected output symlink")
        if p.is_file():
            if p.stat().st_size>4<<20:raise ValueError("Static artifact size cap")
            out[p.relative_to(root).as_posix()]=digest(p.read_bytes())
    return out

def main():
    if len(sys.argv)!=4:raise ValueError("spec path, exact bytes and SHA")
    specpath=Path(sys.argv[1])
    wanted={"bytes":int(sys.argv[2]),"sha256":sys.argv[3]}
    raw=bounded(specpath,wanted,1<<20)
    spec=json.loads(raw)
    if (spec["schema"]!="ndu.walsh-native-tree.static-assembly.v1"
        or spec["source_only"] is not True or spec["scientific_imports_or_runs"]!=0):
        raise ValueError("Pure source preparation profile")
    root=Path(spec["root"])
    if not root.is_absolute() or root.parent!=Path("/home/qian-qi/work"):
        raise ValueError("Declared independent project root")
    root.mkdir(exist_ok=False)
    prep=root/"preparation";prep.mkdir()
    started=time.monotonic();status=1;error=None;report=None
    archive=None;final_errors=[]
    try:
        write(prep/"ASSEMBLY_SPEC.original.json",raw)
        write(prep/"ASSEMBLY_SCRIPT.original.py",Path(__file__).read_bytes())
        save(prep/"ADMISSION.json",{"argv":sys.argv,"normal_job_id":os.environ.get("HEPTA_RUNTIME_JOB_ID"),
            "source_only":True,"candidate_imports":0,"numeric_runs":0,"input_NPZ_reads":0})
        prior=Path(spec["inherited_root"])
        mraw=(prior/"SOURCE_MANIFEST.json").read_bytes()
        if hashlib.sha256(mraw).hexdigest()!=spec["inherited_manifest_sha256"]:
            raise ValueError("Original complete C0 manifest differs")
        prior_rows=json.loads(mraw)["files"]
        inherited=spec["inherited_members"]
        if len(inherited)!=65 or any(not k.startswith("vendor_c0/") or prior_rows.get(k)!=v
                                    for k,v in inherited.items()):
            raise ValueError("Exact65 source-only inheritance")
        source_files={}
        for name,wanted in inherited.items():
            relative(name)
            data=bounded(prior/name,wanted,1<<20)
            source_files[name]=data.decode("utf-8")
        if set(source_files)&set(spec["new_source_files"]):raise ValueError("Source name collision")
        source_files.update(spec["new_source_files"])
        execution_files=spec["execution_files"]
        source_rows=json.loads(source_files["SOURCE_MANIFEST.json"])["files"]
        executor_rows=json.loads(execution_files["EXECUTOR_MANIFEST.json"])["files"]
        if hashlib.sha256(source_files["SOURCE_MANIFEST.json"].encode()).hexdigest()!=spec["source_manifest_sha256"]:
            raise ValueError("New source manifest differs")
        if hashlib.sha256(execution_files["EXECUTOR_MANIFEST.json"].encode()).hexdigest()!=spec["executor_manifest_sha256"]:
            raise ValueError("New execution manifest differs")
        if set(source_files)!=set(source_rows)|{"SOURCE_MANIFEST.json"}:
            raise ValueError("Complete source closure")
        if set(execution_files)!=set(executor_rows)|{"EXECUTOR_MANIFEST.json"}:
            raise ValueError("Complete executor closure")
        all_files={}
        for prefix,files,rows in (("source",source_files,source_rows),("execution",execution_files,executor_rows)):
            for name,text in files.items():
                relative(name)
                data=text.encode("utf-8")
                if name not in ("SOURCE_MANIFEST.json","EXECUTOR_MANIFEST.json") and digest(data)!=rows[name]:
                    raise ValueError("Frozen member digest mismatch")
                full=prefix+"/"+name
                write(root/full,data);all_files[full]=text
        d=spec["original_draft"]
        oldraw=bounded(Path(d["path"]),{k:d[k] for k in ("bytes","sha256")},1<<20)
        olddraft=json.loads(oldraw)
        review={"PRE_FREEZE_8MODULE_DRAFT.original.json":oldraw.decode("utf-8")}
        for name,text in spec["baseline_texts"].items():
            relative(name);review["baselines/"+name]=text
        pieces=[]
        for left,right in spec["diff_pairs"]:
            pieces.extend(difflib.unified_diff(spec["baseline_texts"][left].splitlines(True),
                all_files[right].splitlines(True),fromfile="baseline/"+left,tofile=right))
        review["INTEGRATION_EXACT.patch"]="".join(pieces)
        pieces=[]
        for name,before in olddraft["files"].items():
            right="source/research/"+name
            pieces.extend(difflib.unified_diff(before.splitlines(True),
                all_files[right].splitlines(True),fromfile="preserved_draft/"+name,tofile=right))
        review["PREFREEZE_REVIEW_EXACT.patch"]="".join(pieces)
        for name,text in review.items():write(prep/"review"/name,text.encode("utf-8"))
        pending=spec["pending_science_request"]
        if pending["args"].count("PENDING_ROOT_PUBLICATION")!=1:
            raise ValueError("Science stays explicitly unauthorized")
        save(prep/"PENDING_SCIENCE_REQUEST.json",pending)
        ast_rows=[]
        for name,text in sorted(all_files.items()):
            if name.endswith(".py"):
                tree=ast.parse(text,filename=name)
                compile(tree,name,"exec",dont_inherit=True,optimize=0)
                ast_rows.append({"path":name,**digest(text.encode()),"AST_compile_only":True})
        if len(ast_rows)!=71:raise ValueError("Frozen71 Python source members")
        package={"schema":"ndu.walsh-native-tree.source-packet.v1","root":str(root),
            "status":"source prepared; scientific run not started",
            "source_manifest_sha256":spec["source_manifest_sha256"],
            "executor_manifest_sha256":spec["executor_manifest_sha256"],
            "source_files":source_files,"execution_files":execution_files,
            "review_files":review,"pending_science_request":pending,
            "scientific_imports_or_runs":0}
        packet=write(root/"SOURCE_PACKET.original.json",json_bytes(package))
        index={"source_files":{k:digest(v.encode()) for k,v in source_files.items()},
               "execution_files":{k:digest(v.encode()) for k,v in execution_files.items()},
               "review_files":{k:digest(v.encode()) for k,v in review.items()}}
        save(prep/"SOURCE_PACKET_INDEX.json",index)
        group1={"schema":"ndu.walsh-native-tree.review-group.v1",
                "source_manifest_sha256":spec["source_manifest_sha256"],
                "files":{k:v for k,v in source_files.items() if k.startswith("research/")},
                "prefreeze_diff":review["PREFREEZE_REVIEW_EXACT.patch"]}
        group2={"schema":"ndu.walsh-native-tree.review-group.v1",
                "files":{k:v for k,v in source_files.items() if not k.startswith(("research/","vendor_c0/"))},
                "execution_files":execution_files,
                "integration_diff":review["INTEGRATION_EXACT.patch"]}
        groups={}
        for name,value in (("REVIEW_GROUP_01.json",group1),("REVIEW_GROUP_02.json",group2)):
            groups[name]=write(prep/name,json_bytes(value))
        actual=inventory(root/"source")
        if actual!={k:digest(v.encode()) for k,v in source_files.items()}:
            raise ValueError("Complete actual source readback differs")
        actual_ex=inventory(root/"execution")
        if actual_ex!={k:digest(v.encode()) for k,v in execution_files.items()}:
            raise ValueError("Complete actual executor readback differs")
        report={"schema":"ndu.walsh-native-tree.static-report.v1","status":"PASSED",
          "source_manifest_sha256":spec["source_manifest_sha256"],
          "executor_manifest_sha256":spec["executor_manifest_sha256"],
          "source_members_with_manifest":len(source_files),
          "executor_members_with_manifest":len(execution_files),
          "inherited_C0_members_byte_equal":65,"AST_compile_only":ast_rows,
          "source_packet":packet,"review_groups":groups,
          "candidate_module_imports":0,"NPZ_or_target_reads":0,
          "native_compile_runs":0,"scientific_runs":0,
          "normal_job_id":os.environ.get("HEPTA_RUNTIME_JOB_ID"),
          "wall_seconds":time.monotonic()-started}
        save(prep/"STATIC_REPORT.json",report)
        status=0
    except BaseException as e:
        error={"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()}
        try:save(prep/"STATIC_FAILURE.json",error)
        except BaseException as e2:final_errors.append({"stage":"failure","error":repr(e2)})
    finally:
        try:
            files=inventory(root)
            save(prep/"PRE_ARCHIVE_MANIFEST.json",files)
            files=inventory(root)
            if sum(v["bytes"] for v in files.values())>6<<20:
                raise ValueError("Static complete artifact cap")
            zp=root.with_name(root.name+".source-only.zip")
            with zipfile.ZipFile(zp,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=1) as z:
                for name in files:z.write(root/name,name)
            with zipfile.ZipFile(zp) as z:
                if set(z.namelist())!=set(files) or len(z.infolist())!=len(files):
                    raise ValueError("Static archive membership")
                for name,row in files.items():
                    if digest(z.read(name))!=row:raise ValueError("Static archive SHA/CRC readback")
            archive={"path":str(zp),**digest(zp.read_bytes()),"members":len(files),
                     "all_SHA_and_CRC_readback":True}
        except BaseException as e:
            status=1;final_errors.append({"stage":"static_archive","error":repr(e)})
        if final_errors:status=1
        handoff={"schema":"ndu.walsh-native-tree.static-handoff.v1",
           "status":"PASSED" if status==0 else "FAILED","root":str(root),
           "error":error,"finalization_errors":final_errors,"archive":archive,
           "report":None if report is None else digest(json_bytes(report)),
           "science_started":False,"candidate_imports":0,"NPZ_or_target_reads":0,
           "normal_job_id":os.environ.get("HEPTA_RUNTIME_JOB_ID")}
        try:save(prep/"STATIC_HANDOFF.json",handoff)
        except BaseException:status=1
    print(json.dumps({"status":"PASSED" if status==0 else "FAILED","root":str(root),
       "source_manifest_sha256":spec["source_manifest_sha256"],
       "executor_manifest_sha256":spec["executor_manifest_sha256"],
       "science_started":False,"archive":archive},sort_keys=True),flush=True)
    return status

if __name__=="__main__":raise SystemExit(main())
