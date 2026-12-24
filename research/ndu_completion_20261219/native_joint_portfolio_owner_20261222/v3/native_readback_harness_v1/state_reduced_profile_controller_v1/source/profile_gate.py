"""Persist actual private profile provenance before any physical Cargo command."""
import hashlib
import json
import os
from pathlib import Path
from control_common import BASE,ROOT,PROFILE_SHA,need,identity
import profile_sources

def cargo_argv(config):
    return [config["cargo"]["path"],"build","--locked","--offline","--manifest-path",
            str(ROOT/"harness/prepared_v1/state_id/Cargo.toml"),"--bin",
            "hepta-native-state-id-readback-reference","-j","2"]

def private_json(path,value):
    data=(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    need(len(data)<=2097152,"PRIVATE_PROFILE_BYTE_CAP")
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"wb") as handle:
        handle.write(data);handle.flush();os.fsync(handle.fileno())
    return dict(path=str(path),bytes=len(data),sha256=hashlib.sha256(data).hexdigest())

def capture_profile(label,logdir,config,helpers,guard,bp):
    need(Path(profile_sources.__file__).resolve()==BASE/"source/profile_sources.py","PROFILE_MODULE")
    overrides=helpers.environment(config,ROOT,"state_id")
    parent=dict(os.environ)
    snapshot=profile_sources.capture(parent,overrides,ROOT/"harness/prepared_v1",
        ROOT/"harness/prepared_v1/state_id/Cargo.toml",ROOT/"cargo_home",
        cargo_argv(config),guard.start+guard.wall)
    snapshot["profile_manifest_sha256"]=PROFILE_SHA
    snapshot["capture_label"]=label
    private=private_json(logdir/(label+".private.json"),snapshot)
    public=profile_sources.public_projection(snapshot)
    public.update(profile_manifest_sha256=PROFILE_SHA,private_snapshot=private)
    projection=bp.write_json(logdir/(label+".public.json"),public)
    guard.check()
    return snapshot,dict(private=private,public=projection)

def environment_unchanged(snapshot):
    need(profile_sources.selected(dict(os.environ))==snapshot["parent_profile_environment"],
         "PARENT_PROFILE_ENVIRONMENT_CHANGED")

def compare_profiles(before,after):
    need(before["admitted"] is True and after["admitted"] is True,"PROFILE_SOURCE_ADMISSION")
    for name in ("parent_profile_environment","effective_profile_environment","environment_origins",
                 "effective_overrides","cwd","manifest","cargo_home","argv","config_candidates"):
        need(before[name]==after[name],"PROFILE_SOURCE_CHANGED:"+name)
    environment_unchanged(after)

def verify_saved_profiles(result):
    need(result["profile_manifest_sha256"]==PROFILE_SHA
         and result["evidence"]["profile_sources_unchanged"] is True,"PROFILE_BINDING")
    values=[]
    for name in ("profile_before","profile_after"):
        pin=result["evidence"][name]["private"]
        path=Path(pin["path"])
        actual=identity(path)
        need(actual==pin and path.parent==ROOT/"stages"/result["phase"],"PRIVATE_PROFILE_PIN")
        with path.open("rb") as stream:data=stream.read(2097153)
        need(len(data)<=2097152,"PRIVATE_PROFILE_BYTE_CAP")
        value=json.loads(data)
        need(value["admitted"] is True and value["profile_manifest_sha256"]==PROFILE_SHA,"SAVED_PROFILE_ADMITTED")
        values.append(value)
    for name in ("parent_profile_environment","effective_profile_environment","environment_origins",
                 "effective_overrides","cwd","manifest","cargo_home","argv","config_candidates"):
        need(values[0][name]==values[1][name],"SAVED_PROFILE_CHANGED:"+name)
