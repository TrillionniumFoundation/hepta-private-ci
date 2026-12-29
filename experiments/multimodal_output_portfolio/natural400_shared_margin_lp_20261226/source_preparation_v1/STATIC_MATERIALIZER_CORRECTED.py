"""Create-only source materialization and syntax checks; no candidate imports."""
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time
import traceback
import zipfile

START=time.monotonic()
EXPECTED=sys.argv[1]
raw=sys.stdin.buffer.read(1048577)
if len(raw)>1048576 or hashlib.sha256(raw).hexdigest()!=EXPECTED:
    raise ValueError("Complete fixed source packet required")
packet=json.loads(raw)
ROOT=Path("/home/qian-qi/work/ndu-natural400-shared-margin-lp-29c21622-20261226-v1")
if packet["owned_root"]!=str(ROOT) or packet["no_scientific_execution"] is not True:
    raise ValueError("Owned source-only root required")
os.umask(0o077)
ROOT.mkdir(mode=0o700,exist_ok=False)
records=[];checks={};error=None
def sha(b):return hashlib.sha256(b).hexdigest()
def info(path):
    b=path.read_bytes()
    return {"bytes":len(b),"sha256":sha(b)}
def write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as out:
        out.write(data);out.flush();os.fsync(out.fileno())
    if path.read_bytes()!=data:raise OSError("Source write/readback mismatch")
def js(value):return (json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
def dump(path,value):write(path,js(value))
try:
    write(ROOT/"SOURCE_PACKET.original.json",raw)
    mapping={}
    for domain,prefix in (("science_files","frozen_source"),("executor_files","frozen_source/execution"),
                          ("metadata_files","source_preparation_v1")):
        files=packet[domain]
        if type(files) is not dict or not files:raise ValueError("Complete flat source map")
        for name,text in files.items():
            if (type(name) is not str or type(text) is not str or "/" in name
                    or name in (".","..") or chr(0) in name):
                raise ValueError("Fixed regular flat file name/text")
            if domain!="metadata_files" and re.fullmatch(r"[A-Za-z0-9_]+[.][A-Za-z0-9_]+",name) is None:
                raise ValueError("Scientific member single-dot rule")
            if domain=="metadata_files" and name not in {"CHILD_OUTER_DELTA.patch","CHANGESET.json",
                    "OPERATOR_REQUEST.template.json","CAPACITY_SCOPE_ZH.md"}:
                raise ValueError("Exact external metadata allow-list")
            path=ROOT/prefix/name;data=text.encode()
            write(path,data);mapping[str(path.relative_to(ROOT))]=info(path)
    for group,manifest in (("science_files","SOURCE_MANIFEST.json"),("executor_files","EXECUTOR_MANIFEST.json")):
        files=packet[group];mraw=files[manifest].encode()
        expected=packet["source_manifest" if group=="science_files" else "executor_manifest"]
        decl=json.loads(mraw)["files"]
        actual={n:{"bytes":len(v.encode()),"sha256":sha(v.encode())} for n,v in files.items() if n!=manifest}
        if sha(mraw)!=expected or decl!=actual or len(decl)>96 or sum(v["bytes"] for v in decl.values())>1048576:
            raise ValueError("Frozen source member map/hash/cap")
        if any(v["bytes"]>262144 for v in decl.values()):raise ValueError("Per member bound")
    sf=packet["science_files"];ef=packet["executor_files"]
    plan=json.loads(ef["PLAN_FIXED.json"]);protocol=json.loads(sf["PROTOCOL.json"])
    if plan["source_manifest"]!=packet["source_manifest"] or plan["resources"]!=protocol["resources"]:
        raise ValueError("Plan/science/resource identity")
    if (plan["schema"]!="hepta.natural400.margin-robustness-real8.plan.v1"
            or protocol["schema"]!="hepta.natural400.margin-robustness-real8.protocol.v1"
            or plan["result_schema"]!="natural400.shared-text.real8.margin-robustness.v1.result"):
        raise ValueError("Exact schema cross-file contract")
    for name in ("checked_io.py","outer_support.py","natural400_identity.py","n4_fraction.py",
                 "nlm_counts.py","nlm_success.py"):
        if sf[name]!=ef[name]:raise ValueError("Same actual helper in child and outer")
    inherited=json.loads(sf["SOURCE_PROVENANCE.json"])["unchanged_inherited"]
    if len(inherited)!=43 or any(info(ROOT/"frozen_source"/n)!=v for n,v in inherited.items()):
        raise ValueError("Forty-three original inherited files")
    science_modules={n[:-3] for n in sf if n.endswith(".py")}
    allowed=set(sys.stdlib_module_names)|science_modules|{"numpy","scipy"}
    for prefix,files in (("frozen_source",sf),("frozen_source/execution",ef)):
        for name,text in sorted(files.items()):
            path=ROOT/prefix/name
            if name.endswith(".py"):
                tree=ast.parse(text,filename=str(path))
                compile(tree,str(path),"exec",dont_inherit=True,optimize=0)
                imports=[]
                for node in ast.walk(tree):
                    if isinstance(node,ast.Import):imports.extend(a.name.split(".")[0] for a in node.names)
                    elif isinstance(node,ast.ImportFrom) and node.module:imports.append(node.module.split(".")[0])
                if any(n not in allowed for n in imports):raise ValueError("Missing fixed import closure: "+name)
                records.append({"path":str(path.relative_to(ROOT)),**info(path),"AST":True,
                                "compile_without_import":True,"import_roots":sorted(set(imports))})
            elif name.endswith(".json"):json.loads(text)
    checks={"source_packet_sha":True,"science_manifest":True,"executor_manifest":True,
            "actual_full_file_bytes":True,"source_plan_schema":True,"same_resources":True,
            "43_original_inherited":True,"same_outer_helpers":True,"all_60_python_syntax":len(records)==60,
            "no_candidate_import":True,"no_LP_model_target_or_qualification":True}
    dump(ROOT/"source_preparation_v1/STATIC_SOURCE_RETURN_BEFORE_ASSERT.json",
         {"checks":checks,"syntax_records":records,"python":sys.version,
          "executable":str(Path(sys.executable).resolve()),"executable_file":info(Path(sys.executable)),
          "runtime_job_id":os.environ.get("HEPTA_RUNTIME_JOB_ID"),
          "candidate_imports":0,"LP_calls":0,"model_calls":0,"new_target_reads":0})
    if not all(checks.values()):raise AssertionError("Static source check failed")
    prefix=packet["git_prefix"];base=prefix.rsplit("/",1)[0]
    entries=[{"path":prefix+"/"+n,"content":v} for n,v in sorted(sf.items())]
    entries += [{"path":prefix+"/execution/"+n,"content":v} for n,v in sorted(ef.items())]
    entries += [{"path":base+"/source_preparation_v1/"+n,"content":v}
                for n,v in sorted(packet["metadata_files"].items())]
    groups=[];current=[]
    for entry in entries:
        trial=current+[entry]
        if current and len(js({"files":trial}))>180000:
            groups.append(current);current=[entry]
        else:current=trial
    if current:groups.append(current)
    group_records=[]
    for i,items in enumerate(groups,1):
        path=ROOT/"publication_groups"/("GROUP_%02d.json"%i)
        dump(path,{"files":items})
        group_records.append({"path":str(path),**info(path),"git_files":len(items)})
    dump(ROOT/"PUBLICATION_GROUPS.json",{"groups":group_records,"files":len(entries),
         "source_manifest":packet["source_manifest"],"executor_manifest":packet["executor_manifest"],
         "immutable_source_only":True,"no_git_mutation":True})
except BaseException as caught:
    error={"type":type(caught).__name__,"message":str(caught),"traceback":traceback.format_exc()}
    dump(ROOT/"STATIC_FAILURE.json",error)
    print(error["traceback"],file=sys.stderr,flush=True)
finally:
    report={"schema":"natural400.margin-lp.source-preparation.actual.v1","passed":error is None,
       "error":error,"source_manifest":packet["source_manifest"],"executor_manifest":packet["executor_manifest"],
       "python_files_syntax_checked":len(records),"checks":checks,
       "runtime_job_id":os.environ.get("HEPTA_RUNTIME_JOB_ID"),"wall_seconds":time.monotonic()-START,
       "scientific_imports":0,"LP_model_target_qualification_calls":0,"git_mutations":0}
    dump(ROOT/"SOURCE_ONLY_RESULT.json",report)
    inventory={str(p.relative_to(ROOT)):info(p) for p in sorted(ROOT.rglob("*")) if p.is_file()}
    dump(ROOT/"FILE_MANIFEST.json",{"files":inventory,"inventory_errors":[]})
    archive=ROOT.parent/(ROOT.name+".source_only.original.zip")
    with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for path in sorted(ROOT.rglob("*")):
            if path.is_file():z.write(path,str(path.relative_to(ROOT)))
    with zipfile.ZipFile(archive) as z:
        names=z.namelist()
        if len(names)!=len(set(names)) or set(names)!=set(inventory)|{"FILE_MANIFEST.json"}:
            raise ValueError("Complete static archive membership")
        for name,row in inventory.items():
            data=z.read(name)
            if {"bytes":len(data),"sha256":sha(data)}!=row:raise ValueError("Static archive byte mismatch")
        if z.read("FILE_MANIFEST.json")!=(ROOT/"FILE_MANIFEST.json").read_bytes():
            raise ValueError("Archive manifest bytes")
    receipt={"passed":error is None,"archive_path":str(archive),"archive":info(archive),
        "full_member_sha_and_eof_crc_checked":True,"members":len(inventory)+1,
        "manifest":info(ROOT/"FILE_MANIFEST.json"),"source_only":True}
    dump(ROOT/"SOURCE_ONLY_ARCHIVE_RECEIPT.json",receipt)
    print(json.dumps({"source_only":True,"passed":error is None,"python_files":len(records),
          "source_manifest":packet["source_manifest"],"executor_manifest":packet["executor_manifest"],
          "archive":receipt["archive"],"members":len(inventory)+1},sort_keys=True),flush=True)
sys.exit(0 if error is None else 1)
