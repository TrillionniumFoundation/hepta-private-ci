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

START = time.monotonic()
EXPECTED_SHA = "7ffbfe6eb47d1591fb0d8ab2a0ea98636afa3dd938635241cdb79cd538b6f503"
ROOT = Path("/home/qian-qi/work/ndu-natural400-all-nine-qualification-29c21622-20261226-v1")
def rec(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def put(path,raw):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        offset=0
        while offset<len(raw):
            count=os.write(fd,raw[offset:])
            if type(count) is not int or count<=0: raise OSError("Incomplete static write")
            offset+=count
        os.fsync(fd)
    finally: os.close(fd)
    if path.read_bytes()!=raw: raise OSError("Static file readback differs")
def jsonput(path,value):
    put(path,(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode())
raw=sys.stdin.buffer.read(1048577)
if len(raw)>1048576 or rec(raw)["sha256"]!=EXPECTED_SHA: raise ValueError("Complete expected source packet required")
packet=json.loads(raw)
if packet["rog_root"]!=str(ROOT) or packet["status"]!="source_only_not_executed": raise ValueError("Frozen static preparation root")
os.umask(0o077)
ROOT.mkdir(exist_ok=False)
preparation=ROOT/"preparation"
preparation.mkdir()
put(preparation/"SOURCE_PACKET.json",raw)
report={"status":"STARTED","normal_h_job":os.environ.get("HEPTA_RUNTIME_JOB_ID"),
        "root":str(ROOT),"packet":rec(raw),"source_manifest":packet["source_manifest"],
        "executor_manifest":packet["executor_manifest"],"source_files":[],"executor_files":[],
        "python_ast_compile":[],"json_parse":[],"imports_of_candidate":0,
        "qualifier_or_selector_calls":0,"model_calls":0,"bank_reads":0}
exit_code=1
try:
    for directory,key,mf_name,sha_key in (
        ("source","source_files","SOURCE_MANIFEST.json","source_manifest"),
        ("execution","executor_files","EXECUTOR_MANIFEST.json","executor_manifest")):
        target=ROOT/directory
        target.mkdir()
        texts=packet[key]
        if rec(texts[mf_name].encode())["sha256"]!=packet[sha_key]: raise ValueError("Static manifest identity")
        mf=json.loads(texts[mf_name])
        if set(texts)!=set(mf["files"])|{mf_name}: raise ValueError("Static complete manifest membership")
        for name,text in texts.items():
            if type(name) is not str or re.fullmatch(r"[A-Za-z0-9_]+\.[A-Za-z0-9_]+",name) is None:
                raise ValueError("Static flat member name")
            value=text.encode()
            if name!=mf_name and rec(value)!=mf["files"][name]: raise ValueError("Static member identity")
            path=target/name
            put(path,value)
            report[key].append({"path":str(path),**rec(value)})
            if name.endswith(".py"):
                tree=ast.parse(text,filename=str(path))
                compile(tree,str(path),"exec",dont_inherit=True)
                report["python_ast_compile"].append(str(path))
            if name.endswith(".json"):
                json.loads(text)
                report["json_parse"].append(str(path))
        if {p.name for p in target.iterdir()}!=set(texts): raise ValueError("Static exact directory membership")
    if len(report["python_ast_compile"])!=11: raise ValueError("Fixed11 source AST count")
    report["status"]="PASSED_STATIC_ONLY"
    report["wall_seconds"]=time.monotonic()-START
    jsonput(preparation/"STATIC_PREPARATION.json",report)
    archive=preparation/"SOURCE_STATIC_ORIGINALS.zip"
    members=[*sorted((ROOT/"source").iterdir()),*sorted((ROOT/"execution").iterdir()),
             preparation/"SOURCE_PACKET.json",preparation/"STATIC_PREPARATION.json"]
    with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_STORED) as z:
        for path in members: z.write(path,str(path.relative_to(ROOT)))
    with zipfile.ZipFile(archive) as z:
        expected={str(p.relative_to(ROOT)):rec(p.read_bytes()) for p in members}
        if len(z.namelist())!=len(expected) or set(z.namelist())!=set(expected): raise ValueError("Static archive membership")
        for name,value in expected.items():
            if rec(z.read(name))!=value: raise ValueError("Static archive SHA/CRC mismatch")
    result={"status":"PASSED_STATIC_ONLY","report":rec((preparation/"STATIC_PREPARATION.json").read_bytes()),
            "archive":rec(archive.read_bytes()),"root":str(ROOT),"source_members":8,
            "executor_members":10,"python_ast_compile":11,"numerical_or_fixture_execution":False}
    jsonput(preparation/"STATIC_RESULT.json",result)
    print(json.dumps(result,sort_keys=True),flush=True)
    exit_code=0
except BaseException as error:
    failure={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc(),
             "completed_prefix":report,"scientific_execution":False}
    try: jsonput(preparation/"STATIC_FAILURE.json",failure)
    except BaseException: traceback.print_exc()
    traceback.print_exc()
sys.exit(exit_code)
