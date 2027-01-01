"""SOURCE_ONLY candidate: fixed source bytes to separate policy and terminal banks."""
import argparse
import json
import os
from pathlib import Path
import sys
import time
import traceback

from shared_capture_joint_v1.prepare_capture_inputs import typed_digest
from shared_capture_joint_v1.capture_contract import validate_manifest as original_manifest
from . import bank_contract as contract
from .bank_io import (canonical,decoded,digest,identity,read_exact,sha,uint8_frames,
    verify_after,verify_freeze,write_bytes,write_json)
from .return_contract import FEATURE_SPEC,SCORE_SPEC,features_from_past

def prepare(args):
    started=time.monotonic();out=Path(args.output)
    if out.exists():raise ValueError("new independent private preparation directory")
    os.umask(0o077);out.mkdir(mode=0o700,parents=True)
    policy=out/"policy";scorer=out/"scorer";assets=policy/"model_assets"
    for path in (policy,scorer,assets):path.mkdir(mode=0o700)
    report=dict(schema="hepta.shared-conditional-preparation.v1",passed=False,stage="source",
        source_before={},input_before={},written={},request_rows=[],new_model_calls=0,
        new_native_calls=0,new_training=0,downloads=0,policy_future_payloads=0)
    primary=None
    try:
        freeze_pin,report["source_before"]=verify_freeze(args.repo,args.source_freeze,args.freeze_sha256)
        report["source_freeze"]=freeze_pin
        observed=report["input_before"]
        original_root=Path(args.bank);model_root=Path(args.model_inputs)
        raw=read_exact(original_root/"DATA_MANIFEST.json",contract.BANK_MANIFEST,observed=observed)
        original=decoded(raw)
        if (original["splits"]!=contract.BANK["splits"] or
                set(original["files"])!=set(contract.BANK["files"])):
            raise ValueError("all original fixed development captures")
        for name,row in contract.BANK["files"].items():
            if original["files"][name]!=row:raise ValueError("unchanged complete original bank metadata")
        raw_models=read_exact(model_root/"INPUT_MANIFEST.json",contract.MODEL_INPUT_MANIFEST,observed=observed)
        model_manifest=original_manifest(decoded(raw_models))
        asset_files={}
        for name in contract.MODEL_ASSET_NAMES:
            pin=contract.MODEL_INPUT_MANIFEST if name=="INPUT_MANIFEST.json" else model_manifest["files"][name]
            data=read_exact(model_root/name,pin,observed=observed)
            asset_files[name]=write_bytes(assets/name,data)
            report["written"]["policy/model_assets/"+name]=asset_files[name]
        if any((assets/name).exists() for name in ("image.derived.u8","video.context.u8")):
            raise ValueError("historical bear raw inputs are not model assets")
        policy_files={};scorer_files={};request_rows=[]
        for split in contract.SPLITS:
            report["stage"]="source_"+split
            pin=contract.BANK["files"][split+".npz"]
            blob=read_exact(original_root/(split+".npz"),
                {key:pin[key] for key in ("bytes","sha256")},observed=observed)
            full=uint8_frames(blob,pin["captures"],pin["raw_tensor_sha256"])
            past_rows=[];future_rows=[];image_rows=[]
            for index,capture in enumerate(contract.BANK["splits"][split]):
                begin=index*24*3072
                past=full[begin:begin+4*3072]
                future=full[begin+4*3072:begin+8*3072]
                image=contract.derive_image(past)
                row=dict(request_id="davis:"+split+":"+capture+":w0000",split=split,
                    capture_id=capture,capture_index=index,window_start=0,
                    past_sha256=sha(past),future_sha256=sha(future),image_sha256=sha(image),
                    past_frame_sha256=[sha(past[t*3072:(t+1)*3072]) for t in range(4)],
                    future_frame_sha256=[sha(future[t*3072:(t+1)*3072]) for t in range(4)],
                    input_tensor_digests={kind:typed_digest(image if kind=="image" else past,kind)
                        for kind in contract.KINDS},features=features_from_past(past))
                request_rows.append(row);report["request_rows"].append(row)
                past_rows.append(past);future_rows.append(future);image_rows.append(image)
            for name,data in (("PAST."+split+".u8",b"".join(past_rows)),
                              ("IMAGE."+split+".u8",b"".join(image_rows))):
                policy_files[name]=write_bytes(policy/name,data)
                report["written"]["policy/"+name]=policy_files[name]
            for name,data in (("FUTURE."+split+".u8",b"".join(future_rows)),
                              ("IMAGE."+split+".u8",b"".join(image_rows))):
                scorer_files[name]=write_bytes(scorer/name,data)
                report["written"]["scorer/"+name]=scorer_files[name]
        declared=[{key:row[key] for key in ("request_id","split","capture_id","capture_index","window_start")}
            for row in request_rows]
        if declared!=list(contract.requests()):raise ValueError("fixed request order changed")
        common=dict(source_declaration=contract.source_declaration(),
            source_digest=digest(contract.source_declaration()),source_freeze_sha256=freeze_pin["sha256"],
            dataset_manifest=contract.BANK_MANIFEST,feature_schema_digest=digest(FEATURE_SPEC),
            score_rule_digest=digest(SCORE_SPEC),requests=request_rows,is_private=True,
            selection_fixed_before_execution=True,development_heldout=True,new_semantic_alignment=False)
        pm=dict(common,schema="hepta.shared-conditional-policy-inputs.v1",files=policy_files,
            requests=[{k:v for k,v in row.items() if k not in ("future_sha256","future_frame_sha256")}
                for row in request_rows],
            model_assets=asset_files,model_asset_manifest=contract.MODEL_INPUT_MANIFEST,
            current_raw_views_are_separate_from_model_asset_provenance=True,future_values_allowed=False)
        sm=dict(common,schema="hepta.shared-conditional-terminal-inputs.v1",files=scorer_files,
            policy_manifest_sha256=None,may_read_future_only_after_complete_collection_seal=True)
        policy_pin=write_json(policy/"POLICY_MANIFEST.json",pm)
        sm["policy_manifest_sha256"]=policy_pin["sha256"]
        scorer_pin=write_json(scorer/"SCORER_MANIFEST.json",sm)
        report["written"]["policy/POLICY_MANIFEST.json"]=policy_pin
        report["written"]["scorer/SCORER_MANIFEST.json"]=scorer_pin
        report["stage"]="readback"
        for name,pin in report["written"].items():read_exact(out/name,pin)
        report["input_after"]=verify_after(observed)
        report["source_after"]=verify_after(report["source_before"])
        if identity(read_exact(args.source_freeze))!=freeze_pin:raise ValueError("source freeze changed")
        if "torch" in sys.modules or "numpy" in sys.modules:
            raise ValueError("pure-stdlib preparation imported a numerical runtime")
        policy_count=len(policy_files)+len(asset_files)+1
        policy_bytes=sum(x["bytes"] for x in (*policy_files.values(),*asset_files.values()))+policy_pin["bytes"]
        if policy_count!=16 or policy_bytes>8*1024*1024:
            raise ValueError("fixed policy input count and aggregate cap")
        report.update(passed=True,stage="complete",policy_manifest=policy_pin,scorer_manifest=scorer_pin,
            captures=34,policy_files=policy_count,policy_bytes=policy_bytes,
            output_files=len(report["written"]),written_bytes=sum(r["bytes"] for r in report["written"].values()),
            exact_future_bytes_in_scorer=34*12288,overlapping_windows_used=False,
            prepared_typed_digest_has_not_been_checked_by_Torch=True)
    except BaseException as error:
        primary=error
        report.update(error_type=type(error).__name__,error=str(error)[:1024],
            traceback=traceback.format_exc(limit=8)[-4096:])
        raise
    finally:
        report["elapsed_seconds"]=time.monotonic()-started
        try:write_json(out/"PREPARE_RECEIPT.json",report)
        except BaseException:
            if primary is None:raise
    print(json.dumps(dict(passed=True,policy_manifest=report["policy_manifest"],
        scorer_manifest=report["scorer_manifest"],captures=34),sort_keys=True))

def main():
    parser=argparse.ArgumentParser()
    for name in ("repo","source-freeze","freeze-sha256","bank","model-inputs","output"):
        parser.add_argument("--"+name,required=True)
    prepare(parser.parse_args())

if __name__=="__main__":main()
