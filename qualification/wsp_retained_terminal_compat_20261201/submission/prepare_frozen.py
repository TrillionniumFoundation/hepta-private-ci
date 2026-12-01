"""Byte-only preparation of one private compatibility request; never dispatches.

Original closed-cache and existing ELF bytes are authenticated, not executed or
decoded as numerical arrays. This separate preparation creates an executable
source envelope for final review; it does not authorize provider submission.
"""
import ast
import base64
import difflib
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import time
import zipfile

SOURCE_COMMIT="3ae4d10354fd817e9ce3dfb9df8427e41dc9716e"
PROTOCOL_PIN={"bytes":33289,"sha256":"2f420b603e798761b484f9883180b02e20584d44f2839939de9699a3e1343b7a"}
CLOUD_PIN={"bytes":1572703,"sha256":"842e4248ec384ca77c8132de84448ecff4b35c6ffbba9acc6a3eda5ca6cf3137"}
CLOUD_PREFIX="numeric235_original/fresh5_numeric235_v1/"
REQUEST_ID="wsp-fresh5-legacy-terminal235-retained32-4cbd-v1"
WORK_ROOT="/tmp/hepta_fresh5_legacy_terminal235_4cbd_v1"
EXPORT_NAME="fresh5_legacy_terminal235_v1"
ACCOUNT_SHA="0b1b3c0650b81f33cc0ddcb0ea7f232e0e2004ee87ce49672b94b0ee138f8c70"
DEPENDENCIES={'kaggle_jobs.py': {'bytes': 66760, 'sha256': '5d509f9dff6498aadae56527752f70aeede62388f67b5e43605ede88c5fb85ef'}, 'kaggle_transport.py': {'bytes': 23691, 'sha256': '99e44c8054eab22534399de3eef9088fcbb98406f64726ab99241d6b5054566c'}, 'kaggle_create_only.py': {'bytes': 20433, 'sha256': 'f13ec37599606245c8563b1e538f4575ea6299e1d5e081fd7092d59d339434e0'}}


def pin(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def require(ok,message):
    if not ok:raise ValueError(message)
def encoded(value):return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def checked(raw,expected):
    require(pin(raw)==expected,"whole original/source bytes differ")
    return raw
def create(path,raw):
    path=Path(path);path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with path.open("xb") as stream:
        require(stream.write(raw)==len(raw),"short private prepared write")
        stream.flush();os.fsync(stream.fileno())
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    require(path.read_bytes()==raw,"private prepared byte readback")

def main():
    started_cpu,started_wall=time.process_time(),time.monotonic();os.umask(0o077)
    source_root,cloud_path,elf_path,configured_account,output_root=sys.argv[1:]
    source_root,output_root=Path(source_root),Path(output_root)
    require(not output_root.exists(),"fresh preparation directory only")
    draft_raw=checked((source_root/"source/PROTOCOL.json").read_bytes(),PROTOCOL_PIN)
    p=json.loads(draft_raw)
    require(p["status"]=="DRAFT_SOURCE_REVIEW_ONLY_NOT_EXECUTABLE","original accepted DRAFT")
    source_files={}
    for name,expected in p["source_files"].items():
        body=checked((source_root/"source"/name).read_bytes(),expected)
        ast.parse(body);source_files["source/"+name]=body
    require(len(source_files)==25,"exact accepted25 scientific sources")
    cloud_raw=checked(Path(cloud_path).read_bytes(),CLOUD_PIN)
    with zipfile.ZipFile(io.BytesIO(cloud_raw)) as z:
        require(len(z.namelist())==157 and z.testzip() is None,"existing157-member original cloud pack")
        cache={name:checked(z.read(CLOUD_PREFIX+name),expected)
               for name,expected in p["cache_prefix"]["files"].items()}
    with zipfile.ZipFile(io.BytesIO(cache["SOURCE_BUNDLE.original.zip"])) as z:
        require(len(z.namelist())==26 and z.testzip() is None,"original26 source bundle")
        binding_raw=z.read("DATASET_BINDING.private.json")
        old_protocol=checked(z.read("source/PROTOCOL.json"),p["cache_prefix"]["protocol"])
        require(json.loads(old_protocol)["whole_inputs"]==p["whole_inputs"],"same6 complete input identities")
    binding=json.loads(binding_raw)
    require(binding["private"] is True and binding["observed_version"]==1
            and binding["provider_version_parameter_locked"] is False
            and binding["authority"]=="external_authenticated_whole_readback","old private Dataset provenance")
    require(binding["files"]=={p["input_member_names"][n]:q for n,q in p["whole_inputs"].items()},"same6 original content pins")
    require(binding["state"]["sha256"]=="73b8a65becf35a8857987d6c25d7cca67f9a6d3164e59064e009726f18584651"
            and binding["get"]["sha256"]=="87c2a2886d98de502ad797a94a5830436c61cb9e70f326a8b277ee27c79f9945","same closed Dataset readback")
    native=checked(Path(elf_path).read_bytes(),p["native_terminal"]["elf"])
    require(native[:6]==b"\x7fELF\x02\x01" and int.from_bytes(native[18:20],"little")==62,"original existing ELF")
    inputs={n:WORK_ROOT+"/input/"+p["input_member_names"][n] for n in p["whole_inputs"]}
    inputs_raw=encoded(inputs)
    p["status"]="FROZEN_FOR_ONE_LEGACY_TERMINAL_COMPAT_QUALIFICATION"
    p["input_manifest"]=pin(inputs_raw)
    p["provider_resource_identity_private"]=pin(binding_raw)
    p["actual_invocation"]={"kind":"one notebook process directly calls the external observer",
        "external_script":"external_wait.py","request":WORK_ROOT+"/OWNER_REQUEST.json",
        "external_output":WORK_ROOT+"/external","whole_clock_includes_bootstrap_and_export":True,
        "provider_dataset_version_parameter_locked":False}
    p["cache_prefix"]["cache_delivery"]={"kind":"same4 original files in private inline bundle",
        "relative_files":{n:"cache/"+n for n in cache},"new_array_decodes_by_preparation":0}
    p["native_terminal"]["whole_ELF_delivery"]={"kind":"same original ELF in private inline bundle",
        "relative_file":"native/hepta-renewal-exp235-terminal","stage_mode":"0700",
        "new_ELF_execution_by_preparation":0}
    scientific_raw=encoded(p)
    request={"schema":"hepta-fresh5-legacy-terminal-compat-owner-request-v1",
        "study_identity":p["study_identity"],"source_root":WORK_ROOT+"/source",
        "protocol_sha256":pin(scientific_raw)["sha256"],"inputs":WORK_ROOT+"/INPUT_MANIFEST.json",
        "output":WORK_ROOT+"/owner","cache_root":WORK_ROOT+"/cache",
        "native_executable":WORK_ROOT+"/native/hepta-renewal-exp235-terminal"}
    request_raw=encoded(request)
    members=dict(source_files)
    members.update({"source/PROTOCOL.json":scientific_raw,"INPUT_MANIFEST.json":inputs_raw,
        "OWNER_REQUEST.json":request_raw,"DATASET_BINDING.private.json":binding_raw,
        "native/hepta-renewal-exp235-terminal":native})
    members.update({"cache/"+name:raw for name,raw in cache.items()})
    require(len(members)==34,"complete source/config/cache/ELF members")
    bundle={"schema":"hepta-fresh5-legacy-terminal235-inline-source-v1",
        "status":"FROZEN_FOR_ONE_LEGACY_TERMINAL_COMPAT_QUALIFICATION",
        "request_id":REQUEST_ID,"study_identity":p["study_identity"],
        "files":{n:pin(b) for n,b in sorted(members.items())},"dataset_binding":pin(binding_raw),
        "owner_request":pin(request_raw),"resources":{"whole_cpu_seconds":320,"whole_wall_seconds":390,
        "bootstrap_inherited_cpu":[480,485],"address_space_bytes":2147483648,
        "file_size_bytes":67108864,"export_bytes_max":75497472}}
    members["BUNDLE.json"]=encoded(bundle)
    require(sum(map(len,members.values()))<=1<<20,"inline uncompressed1MiB limit")
    packed=io.BytesIO()
    with zipfile.ZipFile(packed,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for name,body in sorted(members.items()):
            info=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0));info.create_system=3
            info.external_attr=0o100600<<16;info.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(info,body,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    bundle_raw=packed.getvalue();require(len(bundle_raw)<=1<<20,"inline compressed1MiB limit")
    with zipfile.ZipFile(io.BytesIO(bundle_raw)) as z:
        require(len(z.namelist())==35 and set(z.namelist())==set(members) and z.testzip() is None,"whole35 member bundle")
        require(all(z.read(n)==body for n,body in members.items()),"all35 exact member bytes")
    loader=(source_root/"submission/notebook_loader.py").read_bytes();ast.parse(loader)
    payload=loader+b'\n\nif __name__ == "__main__":\n    raise SystemExit(main('+json.dumps(base64.b64encode(bundle_raw).decode()).encode()+b", "+json.dumps(pin(bundle_raw),sort_keys=True).encode()+b"))\n"
    require(len(payload)<2<<20,"adapter private inline2MiB limit");ast.parse(payload)
    account_sources={}
    for name in ("account_run.py","kaggle_jobs.py","kaggle_transport.py","kaggle_create_only.py"):
        body=(source_root/"submission"/name).read_bytes();ast.parse(body)
        if name in DEPENDENCIES:checked(body,DEPENDENCIES[name])
        account_sources[name]=body
    entry={"schema":"hepta-fresh5-legacy-terminal235-kaggle-entry-v1",
        "status":"FROZEN_FOR_ONE_PRIVATE_LEGACY_TERMINAL_KAGGLE_REQUEST",
        "request_id":REQUEST_ID,"configured_account":configured_account,"original_account_sha256":ACCOUNT_SHA,
        "source_files":{n:pin(b) for n,b in account_sources.items()},"dataset_binding":pin(binding_raw),
        "dataset_readback_pin":binding["state"],"payload":pin(payload),"inline_source_cache_bundle":pin(bundle_raw),
        "remote":{"accelerator":"cpu","internet":False,"kernel_type":"script","timeout_seconds":600,
            "dataset_sources":[binding["canonical_ref"]],"kernel_sources":[],"model_sources":[],
            "competition_sources":[],"is_private":True},"http_timeout_seconds":45,
        "artifact_byte_limit":75497472,"artifact_manifest":EXPORT_NAME+"/EXECUTION_MANIFEST.json",
        "provider_timeout_requested_not_observed_hard_limit":True,"no_automatic_retry_or_replacement":True,
        "ERROR_collection":"Separately bound read-only ERROR diagnostic only; normal artifacts still require COMPLETE.",
        "scientific_calls_before_dispatch_GO":0}
    entry_raw=encoded(entry)
    stage=dict(account_sources);stage.update({"PROTOCOL.json":entry_raw,"payload.py":payload,"DATASET_BINDING.private.json":binding_raw})
    output_root.mkdir(mode=0o700,exist_ok=False)
    for name,body in stage.items():create(output_root/"account_entry"/name,body)
    for name,body in members.items():create(output_root/"bundle_members"/name,body)
    create(output_root/"SOURCE_BUNDLE.private.zip",bundle_raw)
    create(output_root/"PROTOCOL_DRAFT.original.json",draft_raw)
    delta="".join(difflib.unified_diff(draft_raw.decode().splitlines(True),scientific_raw.decode().splitlines(True),fromfile="accepted-DRAFT",tofile="private-frozen"))
    create(output_root/"METADATA_FREEZE.private.diff",delta.encode())
    record={"schema":"hepta-legacy-terminal235-preparation-v1","status":"PREPARED_WAITING_FINAL_DISPATCH_REVIEW",
        "scientific_source_commit":SOURCE_COMMIT,"all25_scientific_source_bytes_unchanged":True,
        "original_DRAFT":pin(draft_raw),"frozen_scientific_protocol":pin(scientific_raw),
        "owner_request":pin(request_raw),"input_manifest":pin(inputs_raw),"dataset_binding":pin(binding_raw),
        "whole_inputs":p["whole_inputs"],"cache_files":p["cache_prefix"]["files"],
        "native_ELF":p["native_terminal"]["elf"],"source_bundle":pin(bundle_raw),
        "bundle_members":35,"uncompressed_bytes":sum(map(len,members.values())),
        "payload":pin(payload),"loader":pin(loader),"private_entry_protocol":pin(entry_raw),
        "stage_files":{n:pin(b) for n,b in stage.items()},"stage_total_bytes":sum(map(len,stage.values())),
        "all_private_local_writes_readback_equal":True,"new_numeric_calls":0,"new_controls":0,
        "private_array_decodes":0,"provider_calls":0,"entropy":0,
        "preparation_cpu_seconds":time.process_time()-started_cpu,
        "preparation_wall_seconds":time.monotonic()-started_wall}
    create(output_root/"PREPARATION.safe.json",encoded(record));print(json.dumps(record,sort_keys=True))

if __name__=="__main__":main()
