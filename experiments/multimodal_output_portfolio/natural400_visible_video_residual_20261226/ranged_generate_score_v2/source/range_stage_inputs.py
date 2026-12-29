"""Actual environment and original owner gates; explicit recovered-encoder adapter."""
from hashlib import sha1,sha256
import importlib.metadata
from pathlib import Path
import platform
import sys
from fresh_io import parse,stable,relative
from range_stage_common import (need,pin,identity,path_root,member_map,Reader,ORDER,SELECTED_SHA,
                                OWNER,PYTHON,PYTHON_SHA,COMMIT,SHA)

def environment(source,output):
    raw=source["RUNTIME_LOCK.original.json"]
    need(identity(raw)["sha256"]=="d42873ef856eb4d4d3f338895f590e834944a0db43547caa62407efc1078f623",
         "Original complete 39-package lock")
    lock=parse(raw)
    need(platform.system()=="Linux" and platform.python_version()==lock["python"]=="3.12.3"
         and sys.executable==PYTHON and identity(stable(Path(sys.executable).resolve(),16*1024**2))["sha256"]==PYTHON_SHA,
         "Actual restored desktop interpreter, independently bound")
    packages={}
    for d in importlib.metadata.distributions():
        name=d.metadata.get("Name")
        if name:
            key=name.lower().replace("_","-").replace(".","-")
            need(key not in packages,"Unique installed package name")
            packages[key]=d.version
    need(packages==lock["packages"] and len(packages)==39,"All and only original fixed versions")
    tfroot=Path(importlib.metadata.distribution("transformers").locate_file("transformers"))
    sources={}
    for name,record in lock["transformers_sources"].items():
        data=stable(relative(tfroot,name),262144)
        output.put("environment/transformers/"+name,data)
        got={**identity(data),"git":sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()}
        need(got==record,"Actual original transformer source identity")
        sources[name]=got
    need(len(sources)==10,"All ten original transformer implementation files")
    value={"python":platform.python_version(),"executable":sys.executable,"executable_sha256":PYTHON_SHA,
           "packages":packages,"transformers_sources":sources,"new_model_imports":0,
           "foundation_forwards":0,"scope":"Generation uses NumPy and the frozen hard codecs; no new model loading."}
    output.json("CURRENT_ENVIRONMENT.json",value)
    return value

def encoder(entry,source,reader,output):
    from range_recovered_encoder import encoder as recovered_encoder
    return recovered_encoder(entry,source,reader,output)

def owner(entry,reader,output):
    need(type(entry) is dict and set(entry)=={"root","manifest","root_capture_authority"},
         "Original accepted-owner export binding")
    root=path_root(entry["root"])
    descriptor=entry["manifest"]
    need(type(descriptor) is dict and set(descriptor)=={"name","bytes","sha256"}
         and descriptor["name"]=="OWNER_EXPORT_MANIFEST.json","Canonical accepted-owner manifest")
    raw=reader.read(root,descriptor["name"],{k:descriptor[k] for k in ("bytes","sha256")},"OWNER_EXPORT_MANIFEST.original.json")
    value=parse(raw)
    authority=entry["root_capture_authority"]
    need(type(authority) is dict and set(authority)=={"owner_identity","result_commit","capture_name",
         "original_frame_sha256","all_original_parameters_verified"}
         and authority["owner_identity"]==OWNER
         and authority["result_commit"]=="e7106124bdf9aa75a50d07619d4819e454976270"
         and authority["capture_name"]=="snapshot_001114_selected_complete_owner_after_cohort_gate"
         and SHA.fullmatch(authority["original_frame_sha256"])
         and authority["all_original_parameters_verified"] is True,"Authenticated original accepted owner")
    need(value.get("schema")=="natural400.frozen-accepted-owner-export.v1"
         and value.get("owner_identity")==OWNER and value.get("original_F64_values_preserved") is True
         and value.get("initializer_or_model_replayed") is False
         and all(value["origin"][k]==authority[k] for k in ("result_commit","capture_name","original_frame_sha256"))
         and len(value["parameters"])==17,"Original full accepted owner, never reconstructed from edit codes")
    output.put("owner/OWNER_EXPORT_MANIFEST.json",raw)
    seen=set()
    for record in value["parameters"]:
        name=record["parameter_id"]
        need(type(name) is str and name not in seen and record["file"]["name"]=="parameters/"+name+".npy",
             "Canonical unique original parameter file")
        seen.add(name)
        item=record["file"]
        data=reader.read(root,item["name"],{k:item[k] for k in ("bytes","sha256")},"owner_"+name+".npy",8*1024**2)
        output.put("owner/"+item["name"],data)
    output.json("OWNER_INPUT_ADMISSION.json",{"manifest":identity(raw),"authority":authority,
                                            "parameter_blocks":17,"new_initializer_calls":0})
    return raw
