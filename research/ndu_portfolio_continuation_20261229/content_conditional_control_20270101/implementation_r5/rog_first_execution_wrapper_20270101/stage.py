"""Create-only source/input staging. No scientific import, root or model call."""
import base64
import hashlib
import json
import os
from pathlib import Path
import sys
import traceback

NAMES = {"stage.py","run_once.py","common.py","review_result.py","collect_evidence.py",
         "public_projection.py","supervisor.py","PLAN.private.json","ORIGINAL_CONFIG.private.json"}


def pin(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def put(path,raw):
    with path.open("xb") as stream:
        if stream.write(raw)!=len(raw):
            raise OSError("short staging write")
        stream.flush(); os.fsync(stream.fileno())
    if path.read_bytes()!=raw:
        raise ValueError("staging readback")


def main():
    os.umask(0o077)
    if len(sys.argv)!=2:
        raise ValueError("one externally reviewed wrapper SHA required")
    raw = sys.stdin.buffer.read(1048577)
    if len(raw)>1048576:
        raise ValueError("bounded stage envelope")
    request = json.loads(raw)
    if request["schema"]!="hepta.content-dominance-rog-stage.v1":
        raise ValueError("new source-only stage request")
    declaration_raw = base64.b64decode(request["wrapper_freeze_base64"],validate=True)
    if pin(declaration_raw)["sha256"]!=sys.argv[1]:
        raise ValueError("external wrapper SHA")
    declaration = json.loads(declaration_raw)
    if declaration["schema"]!="hepta.content-dominance-wrapper-source.v1":
        raise ValueError("new wrapper identity")
    if set(declaration["files"])!=NAMES or set(request["files_base64"])!=NAMES:
        raise ValueError("exact wrapper namespace")
    bodies = {}
    for name in sorted(NAMES):
        body = base64.b64decode(request["files_base64"][name],validate=True)
        if len(body)>262144 or pin(body)!=declaration["files"][name]:
            raise ValueError("wrapper file pin")
        bodies[name] = body
    plan = json.loads(bodies["PLAN.private.json"])
    source = base64.b64decode(request["source_archive_base64"],validate=True)
    if len(source)>524288 or pin(source)!=plan["source_archive"]:
        raise ValueError("exact source-only compressed payload")
    root,old = Path(plan["root"]),Path(plan["original_R4_root"])
    if (not root.is_absolute() or root.parent!=old.parent or root.parent.resolve()!=root.parent
            or root.name!="content_control_r5_20270101_d21d06dd8e05_rog_288d085a_v1"
            or root.exists() or root.is_symlink()):
        raise ValueError("new dedicated R5 sibling directory only")
    root.mkdir(mode=0o700,exist_ok=False)
    try:
        for name,body in bodies.items():
            put(root/name,body)
        put(root/"WRAPPER_FREEZE.json",declaration_raw)
        put(root/"SOURCE.tar.gz",source)
        sys.path.insert(0,str(root))
        from common import (read,write,decoded,unpack,mappings,snapshots,CONFIG_SHA,
                            SPEC,SPEC_PIN,SUPERVISOR_SHA,FREEZE_SHA)
        if pin(bodies["supervisor.py"])!=dict(bytes=7348,sha256=SUPERVISOR_SHA):
            raise ValueError("unchanged reviewed original subreaper")
        config = decoded(read(root/"ORIGINAL_CONFIG.private.json",dict(bytes=3662,sha256=CONFIG_SHA)))
        frozen,expected = unpack(source,plan["source_archive"],root/"source")
        spec = decoded(read(root/"source"/SPEC,SPEC_PIN))
        original = mappings(plan,config,spec)
        observed,ok = snapshots(original)
        write(root/"STAGE_ORIGINAL_INPUTS.json",observed)
        if not ok:
            raise ValueError("one or more original 17 inputs changed before staging")
        (root/"private_inputs").mkdir(mode=0o700,exist_ok=False)
        copied = {}
        for name,(path,expected_pin) in sorted(original.items()):
            body = read(path,expected_pin)
            target = root/"private_inputs"/name
            target.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
            put(target,body)
            copied[name] = pin(target.read_bytes())
        if copied!=spec["files"]:
            raise ValueError("exact copied input namespace")
        write(root/"STAGE_INPUT_COPIES.json",copied)
        source_observed,ok = snapshots({name:(root/"source"/name,p) for name,p in expected.items()})
        if not ok:
            raise ValueError("assembled source differs after staging")
        write(root/"STAGE_SOURCES.json",source_observed)
        receipt = dict(schema="hepta.content-dominance-rog-stage-receipt.v1",passed=True,
            wrapper_freeze_sha256=sys.argv[1],scientific_freeze_sha256=FREEZE_SHA,
            source_files=len(frozen["files"]),input_files=len(original),input_copies=17,
            original_input_bytes=859559,source_archive=pin(source),scientific_runs=0,
            scientific_modules_imported=False,prior_R4_or_cloud_run_replayed=False,automatic_retry=False)
        write(root/"STAGE_RECEIPT.json",receipt)
        print(json.dumps(receipt,sort_keys=True))
    except BaseException as error:
        failure = dict(schema="hepta.content-dominance-stage-failure.v1",type=type(error).__name__,
            message=str(error)[:2048],traceback=traceback.format_exc()[-8192:],
            scientific_runs=0,automatic_retry=False,partial_directory_retained=True)
        try:
            put(root/"STAGE_FAILURE.private.json",(json.dumps(failure,sort_keys=True,indent=2)+"\n").encode())
        except BaseException:
            pass
        raise


if __name__=="__main__":
    main()
