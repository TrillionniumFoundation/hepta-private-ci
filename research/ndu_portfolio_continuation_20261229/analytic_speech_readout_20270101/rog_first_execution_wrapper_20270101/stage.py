"""Create one new speech-run directory; never import or launch scientific code."""
import base64
import hashlib
import json
import os
from pathlib import Path
import sys
import traceback

NAMES = {"stage.py","run_once.py","runner_common.py","collect_evidence.py","review_result.py",
         "supervisor.py","PLAN.private.json","PRIVATE_INPUT_MANIFEST.json"}


def pin(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def put(path, raw):
    with path.open("xb") as f:
        if f.write(raw) != len(raw):
            raise OSError("short staging write")
        f.flush(); os.fsync(f.fileno())
    if path.read_bytes() != raw:
        raise ValueError("staged file readback")


def main():
    os.umask(0o077)
    if len(sys.argv) != 2:
        raise ValueError("one external wrapper-freeze SHA required")
    raw = sys.stdin.buffer.read(1048577)
    if len(raw) > 1048576:
        raise ValueError("bounded source-only stage envelope")
    request = json.loads(raw)
    if request.get("schema") != "hepta.analytic-readout-rog-stage.v1":
        raise ValueError("new stage schema")
    declaration_raw = base64.b64decode(request["wrapper_freeze_base64"],validate=True)
    if pin(declaration_raw)["sha256"] != sys.argv[1]:
        raise ValueError("external wrapper-freeze identity")
    declaration = json.loads(declaration_raw)
    if (declaration.get("schema") != "hepta.analytic-readout-wrapper-source.v1"
            or set(declaration["files"]) != NAMES or set(request["files_base64"]) != NAMES):
        raise ValueError("exact wrapper file namespace")
    bodies = {}
    for name in sorted(NAMES):
        body = base64.b64decode(request["files_base64"][name],validate=True)
        if len(body) > 262144 or pin(body) != declaration["files"][name]:
            raise ValueError("wrapper member identity")
        bodies[name] = body
    plan = json.loads(bodies["PLAN.private.json"])
    root = Path(plan["root"])
    archive = Path(plan["source_archive"]["path"])
    if (not root.is_absolute() or root.parent != archive.parent.parent
            or root.name != "analytic_readout9915839_20270101_rog_288d085a_v1"
            or root.parent.resolve() != root.parent or root.exists() or root.is_symlink()):
        raise ValueError("fresh dedicated sibling run directory only")
    root.mkdir(mode=0o700,exist_ok=False)
    try:
        for name,body in bodies.items():
            put(root/name,body)
        put(root/"WRAPPER_FREEZE.json",declaration_raw)
        sys.path.insert(0,str(root))
        from runner_common import (regular,identity,decode,document,mappings,snapshots,
                                   unpack_sources,SUPERVISOR_SHA)
        if identity(bodies["supervisor.py"]) != {"bytes":7348,"sha256":SUPERVISOR_SHA}:
            raise ValueError("unchanged reviewed dedicated subreaper")
        manifest = decode(regular(root/"PRIVATE_INPUT_MANIFEST.json",plan["private_manifest"]))
        original,original_archive = mappings(plan,manifest)
        before,ok = snapshots(original)
        document(root/"STAGE_ORIGINAL_INPUTS.json",before)
        if not ok:
            raise ValueError("original 14 input identities changed before staging")
        tar = regular(*original_archive)
        frozen,expected = unpack_sources(tar,root/"payload")
        observed,ok = snapshots({name:(root/"payload"/name,p) for name,p in expected.items()})
        if not ok:
            raise ValueError("staged 36 scientific source identities")
        document(root/"STAGE_SOURCES.json",observed)
        receipt = dict(schema="hepta.analytic-readout-rog-stage-receipt.v1",passed=True,
            wrapper_freeze_sha256=sys.argv[1],source_freeze_sha256=plan["source_freeze"]["sha256"],
            source_archive=identity(tar),source_files=len(frozen["files"]),input_files=len(original),
            input_files_copied=0,scientific_runs=0,scientific_modules_imported=False,
            prior_cloud_request_replayed=False,automatic_scientific_retry=False)
        document(root/"STAGE_RECEIPT.json",receipt)
        print(json.dumps(receipt,sort_keys=True))
    except BaseException as exc:
        failure = dict(schema="hepta.analytic-readout-stage-failure.v1",
            error_type=type(exc).__name__,error=str(exc)[:2048],traceback=traceback.format_exc()[-8192:],
            scientific_runs=0,automatic_retry=False,partial_directory_retained=True)
        try:
            put(root/"STAGE_FAILURE.private.json",(json.dumps(failure,sort_keys=True,indent=2)+"\n").encode())
        except BaseException:
            pass
        raise


if __name__ == "__main__":
    main()
