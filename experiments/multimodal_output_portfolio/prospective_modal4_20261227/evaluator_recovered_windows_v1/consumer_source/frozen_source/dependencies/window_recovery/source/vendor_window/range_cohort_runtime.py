"""The same codec build plus exactly three separately frozen system files; no installation."""
from hashlib import sha256
import importlib.metadata
import importlib.util
import os
from pathlib import Path
import re
import sys
from fresh_io import parse,stable
NATIVE_MODULES=("av","av._bundle","numpy","numpy._core._multiarray_umath")
CODEC_BUILD_MANIFEST="7f39a700fc166bdb2a295eea2fbcfe12c042297cdb1ab6696c5395c46936c05a"

def descriptor(raw):return {"bytes":len(raw),"sha256":sha256(raw).hexdigest()}
def checked(record,cap):
    if type(record) is not dict or set(record)!={"path","bytes","sha256"}:
        raise ValueError("Exact external file descriptor")
    from native_identity import LIBC, read_frozen_libc
    raw = read_frozen_libc(record, cap) if record["path"] == LIBC["path"] else stable(Path(record["path"]), cap)
    if descriptor(raw)!={k:record[k] for k in ("bytes","sha256")}:raise ValueError("Bound original changed")
    return raw
def terminal(value):
    if type(value) is not dict:raise ValueError("Original normal status object")
    if "content" in value:
        if value.get("isError"):raise ValueError("Original normal status error")
        structured=value.get("structuredContent")
        if structured is not None:value=structured
        else:
            texts=[v["text"] for v in value["content"] if v.get("type")=="text"]
            if len(texts)!=1:raise ValueError("One original normal status JSON")
            value=parse(texts[0])
    if (value.get("state")!="succeeded" or value.get("exit_code")!=0
        or value.get("output_complete") is not True or value.get("output_durable") is not True
        or value.get("timed_out") is not False or value.get("cancelled") is not False
        or value.get("log_truncated")!={"stdout":False,"stderr":False}):
        raise ValueError("Actual complete successful normal codec build")
    return value
def verify_files(env):
    root=Path(env["sys_prefix"])
    inv=env["venv_inventory"];names=set()
    for p in root.rglob("*"):
        name=p.relative_to(root).as_posix()
        if p.is_symlink():
            if name!="lib64" or os.readlink(p)!="lib":raise ValueError("Unexpected venv symlink")
        elif p.is_file():names.add(name)
        elif not p.is_dir():raise ValueError("Special venv member")
    if inv["links"]!={"lib64":"lib"} or names!=set(inv["files"]):
        raise ValueError("Complete original codec venv inventory")
    total=0
    for name,pin in inv["files"].items():
        if name.startswith("/") or any(x in ("",".","..") for x in name.split("/")):
            raise ValueError("Canonical venv member")
        raw=stable(root/name,128*1024*1024);total+=len(raw)
        if descriptor(raw)!=pin:raise ValueError("Installed codec file changed: "+name)
    if total!=inv["total_bytes"] or total>512*1024*1024:raise ValueError("Codec inventory total")
    for record in env["actual_mapped_files"]:checked(record,128*1024*1024)
    return {"files":len(names),"bytes":total,"mapped_files":len(env["actual_mapped_files"])}
def verify_native(env,output,label):
    # New source-owned dependency domain; the original build manifest is unchanged.
    extension_raw=stable(Path(__file__).parent/"NATIVE_EXTENSION.json",65536)
    if sha256(extension_raw).hexdigest()!="38d903a857382e46a8f542111f4f471fca8a1869b62c3706d88c872860f3a672":
        raise ValueError("Exact separately admitted three-file extension")
    extension=parse(extension_raw)
    if descriptor(stable(output.root/"CODEC_ENVIRONMENT.original.json",8*1024*1024))!=extension["original_codec_environment"]:
        raise ValueError("Original codec environment words")
    extra={r["path"]:{k:r[k] for k in ("path","bytes","sha256")} for r in extension["exact_additional_system_files"]}
    known={r["path"]:r for r in env["actual_mapped_files"]}
    if len(extra)!=3 or set(extra)&set(known):raise ValueError("Three new explicit system paths only")
    for record in extra.values():checked(record,128*1024*1024)
    from codec_probe import mapped_files
    raw,records=mapped_files()
    output.put("NATIVE_MAPS_"+label+".original.txt",raw.encode())
    output.json("NATIVE_FILES_"+label+".json",records)
    prefix=Path(env["sys_prefix"]);loaded_extra=[]
    for record in records:
        path=Path(record["path"])
        if path.is_relative_to(prefix):
            name=path.relative_to(prefix).as_posix()
            if env["native_inventory"].get(name)!={k:record[k] for k in ("bytes","sha256")}:
                raise ValueError("Unbound actual codec native file")
        elif known.get(record["path"])!=record:
            if extra.get(record["path"])!=record:raise ValueError("Unbound actual extended system file")
            loaded_extra.append(record)
    return {"actual_loaded_files":len(records),"all_bound_to_original_or_explicit_three":True,
            "actually_loaded_extension":loaded_extra,"original_build_manifest_not_rewritten":True}

def environment(binding,plan_raw,output):
    expected=binding["environment"];plan=parse(plan_raw);plan_sha=sha256(plan_raw).hexdigest()
    if plan.get("schema")!="natural400.minimal-codec-install-plan.v1":
        raise ValueError("Independent minimal codec plan")
    status=terminal(expected["normal_status_original"])
    originals={}
    for key in ("environment","build_result","archive_receipt","build_binding"):
        raw=checked(expected[key],8*1024*1024)
        output.put("CODEC_"+key.upper()+".original.json",raw)
        originals[key]=parse(raw)
    env=originals["environment"];built=originals["build_result"];archive=originals["archive_receipt"]
    bind=originals["build_binding"]
    if (expected["normal_job_id"]!=status["job_id"]
        or expected["install_plan_sha256"]!=plan_sha
        or env.get("schema")!="natural400.minimal-codec-environment.v1"
        or env.get("complete") is not True or env.get("install_plan_sha256")!=plan_sha
        or env.get("source_manifest_sha256")!=CODEC_BUILD_MANIFEST
        or env.get("packages")!=plan["packages"] or env.get("media_opens")!=0
        or built.get("schema")!="natural400.minimal-codec-build-result.v1"
        or built.get("passed") is not True or built.get("error") is not None
        or built.get("environment_file")!={k:expected["environment"][k] for k in ("bytes","sha256")}
        or bind.get("schema")!="natural400.minimal-codec-environment-binding.v1"
        or bind.get("environment")!=expected["environment"]
        or bind.get("install_plan_sha256")!=plan_sha
        or bind.get("source_manifest_sha256")!=env.get("source_manifest_sha256")
        or built.get("source_manifest_sha256")!=env.get("source_manifest_sha256")
        or built.get("source_commit")!=bind.get("source_commit")
        or archive.get("all_member_SHA_CRC_EOF") is not True):
        raise ValueError("Actual minimal codec build/normal/publication identity")
    if (sys.version_info[:3]!=(3,12,3) or sys.implementation.name!="cpython"
        or sys.executable!=env["invoked_python"] or str(Path(sys.executable).resolve())!=env["resolved_python"]
        or sys.prefix!=env["sys_prefix"] or sys.base_prefix!=env["sys_base_prefix"]):
        raise ValueError("Exact actual codec interpreter/prefix")
    if {k:env["python"][k] for k in ("bytes","sha256")}!={k:plan["base_python"][k] for k in ("bytes","sha256")}:
        raise ValueError("Original copied Python binary identity")
    checked(env["python"],32*1024*1024)
    for name in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        if os.environ.get(name)!="1":raise ValueError("Four fixed single-thread settings")
    normalize=lambda name:re.sub(r"[-_.]+","-",name).lower()
    packages={}
    for dist in importlib.metadata.distributions():
        name=normalize(dist.metadata["Name"])
        if name in packages:raise ValueError("Duplicate installed distribution")
        packages[name]=dist.version
    if packages!=plan["packages"]:raise ValueError("Exactly the three-package codec environment")
    inventory=verify_files(env)
    records=env["module_files"]
    if set(records)!=set(NATIVE_MODULES):raise ValueError("Four actual source/native module identities")
    for record in records.values():checked(record,128*1024*1024)
    import av
    import numpy as np
    if av.__version__!="19.1.0" or np.__version__!="2.4.6":raise ValueError("Original codec numeric versions")
    for module in NATIVE_MODULES:
        spec=importlib.util.find_spec(module)
        if spec is None or not spec.origin or str(Path(spec.origin).resolve())!=records[module]["path"]:
            raise ValueError("Imported codec origin: "+module)
    if "torch" in sys.modules or "transformers" in sys.modules:raise ValueError("No encoder/model import")
    result={"normal_job_id":status["job_id"],"install_plan_sha256":plan_sha,
        "source_manifest_sha256":env["source_manifest_sha256"],"codec_environment":env,
        "verified_inventory":inventory,"packages":packages,
        "av_library_versions":{k:list(v) for k,v in av.library_versions.items()},
        "new_installations":0,"model_imports":0,"not_full39_encoder_environment":True}
    if result["av_library_versions"]!=env["av_library_versions"]:raise ValueError("Same linked libav versions")
    result["native_before"]=verify_native(env,output,"BEFORE")
    output.json("ACTUAL_ENVIRONMENT.json",result)
    return av,np,result
def input_binding(raw,pin):
    if type(raw) is not bytes or sha256(raw).hexdigest()!=pin:raise ValueError("Root actual input binding")
    value=parse(raw)
    if (value.get("schema")!="natural400.single-range-window-input.v1"
        or value.get("fixed_episode")!="P25_05" or value.get("fixed_selection_index")!=0
        or value.get("private_window_rule")!="earliest_legal_action_centered_one_second_v2"
        or value.get("media_GET_authorized_for_this_source") is not True):
        raise ValueError("Explicit source-specific one-window authorization")
    if set(value["annotations"])!={"train","validation"}:raise ValueError("Two original private annotations")
    from fresh_private_window import PINS
    for split,record in value["annotations"].items():
        if (record["bytes"],record["sha256"])!=PINS[split]:raise ValueError("Original annotation identity")
    return value
