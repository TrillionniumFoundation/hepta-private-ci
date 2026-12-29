"""Pre-import identity gate and one explicitly requested prospective phase."""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import re
import time
import traceback

HERE=Path(__file__).resolve().parent


def admitted_source(expected):
    raw=(HERE/"SOURCE_MANIFEST.json").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("The expected complete study manifest differs before scientific import")
    manifest=json.loads(raw)
    for name,row in manifest["files"].items():
        path=HERE/name
        if (Path(name).is_absolute() or ".." in Path(name).parts or path.is_symlink()
                or not path.resolve().is_relative_to(HERE)):
            raise ValueError("Unsafe own-source member")
        data=path.read_bytes()
        if {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}!=row:
            raise ValueError("Study source changed before import: "+name)
    return expected


def main(args):
    source=admitted_source(args.source_manifest_sha256)
    if not re.fullmatch("[0-9a-f]{40}",args.source_commit):
        raise ValueError("The complete immutable source commit must be recorded")
    names=("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS")
    if any(os.environ.get(name)!="1" for name in names):
        raise ValueError("All four numerical thread limits must be one")
    if os.environ.get("PYTHONDONTWRITEBYTECODE")!="1":
        raise ValueError("Scientific source must not be modified by bytecode caches")
    from frozen_reference import load,unchanged
    reference=load(args.reference)
    from anchor import load_anchor
    from recording import Store,write_json,identity,verify_manifest
    anchor=load_anchor(args.anchor,reference)
    store=Store(args.output)
    started=time.perf_counter()
    receipt={"schema":"hepta.frozen-emit.phase-receipt.v1","status":"running","mode":args.mode,
             "source_manifest_sha256":source,"complete_source_commit":args.source_commit,
             "reference_manifest_sha256":reference.source_id,"anchor_npz_sha256":anchor.input_npz_sha256,
             "anchor_parameter_id":anchor.parameter_id,
             "environment":{"python":platform.python_version(),"numpy":importlib.metadata.version("numpy")},
             "thread_limits":{name:os.environ[name] for name in names}}
    store.journal("before_phase",mode=args.mode,source_manifest_sha256=source)
    try:
        if args.mode=="qualification":
            from qualification import run
            result=run(store,anchor,reference)
        else:
            if not args.qualification or not args.qualification_sha256:
                raise ValueError("A complete first qualification is required")
            verify_manifest(args.qualification,args.qualification_sha256)
            qr=json.loads((args.qualification/"PHASE_RECEIPT.json").read_bytes())
            q=json.loads((args.qualification/"QUALIFICATION.json").read_bytes())
            if (qr["status"]!="passed" or qr["mode"]!="qualification"
                    or qr["source_manifest_sha256"]!=source or q["status"]!="passed"
                    or q["anchor_parameter_id"]!=anchor.parameter_id):
                raise ValueError("The original qualification belongs to another source or anchor")
            qualification_identity={"phase_manifest_sha256":args.qualification_sha256,
                                    "qualification":identity(args.qualification/"QUALIFICATION.json")}
            if args.mode=="train":
                from training import run
                result=run(store,anchor,reference,qualification_identity)
            elif args.mode=="selection":
                if not args.training or not args.training_sha256:
                    raise ValueError("Frozen training originals are required")
                from selection import select
                result=select(store,anchor,reference,args.training,args.training_sha256,source)
            else:
                if not all((args.training,args.training_sha256,args.selection,args.selection_sha256)):
                    raise ValueError("Both complete preceding phase seals are required")
                from selection import evaluate
                result=evaluate(store,anchor,reference,args.training,args.training_sha256,
                                args.selection,args.selection_sha256,source)
        if admitted_source(source)!=source or unchanged(reference)!=reference.source_id:
            raise ValueError("Scientific source changed during execution")
        anchor.check()
        receipt.update(status="passed",result_status=result["status"])
    except Exception as error:
        receipt.update(status="failed",error=repr(error),traceback=traceback.format_exc())
        store.failure("phase_failure",error)
    finally:
        receipt["wall_seconds"]=time.perf_counter()-started
        receipt["outer_failure_originals_required"]=True
        write_json(store.root/"PHASE_RECEIPT.json",receipt)
        manifest=store.manifest()
    print(json.dumps({"status":receipt["status"],"mode":args.mode,
                      "phase_manifest":manifest,"wall_seconds":receipt["wall_seconds"]}))
    if receipt["status"]!="passed":
        raise SystemExit(1)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--mode",choices=("qualification","train","selection","evaluation"),required=True)
    parser.add_argument("--source-manifest-sha256",required=True)
    parser.add_argument("--source-commit",required=True)
    parser.add_argument("--reference",type=Path,required=True)
    parser.add_argument("--anchor",type=Path,required=True)
    parser.add_argument("--qualification",type=Path)
    parser.add_argument("--qualification-sha256")
    parser.add_argument("--training",type=Path)
    parser.add_argument("--training-sha256")
    parser.add_argument("--selection",type=Path)
    parser.add_argument("--selection-sha256")
    parser.add_argument("--output",type=Path,required=True)
    main(parser.parse_args())
