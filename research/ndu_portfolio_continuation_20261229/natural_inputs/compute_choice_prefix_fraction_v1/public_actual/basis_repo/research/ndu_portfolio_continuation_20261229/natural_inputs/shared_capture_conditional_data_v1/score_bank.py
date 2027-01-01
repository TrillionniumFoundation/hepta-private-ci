"""Separate terminal evaluator; no Torch, model, policy or numerical root imports."""
import argparse
import json
import os
from pathlib import Path
import signal
import sys
import time
import traceback

NATURAL=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(NATURAL))
from shared_capture_conditional_data_v1 import bank_contract as contract
from shared_capture_conditional_data_v1.bank_io import (canonical,decoded,identity,read_exact,
    sha,verify_after,verify_freeze,write_json)
from shared_capture_conditional_data_v1.return_contract import validate_training_bank
from shared_capture_conditional_data_v1.terminal_inputs import TerminalInputs
from shared_capture_conditional_data_v1.score_core import score_capture

def arguments():
    p=argparse.ArgumentParser()
    for name in ("repo","source-freeze","freeze-sha256","collection","collection-seal-sha256","collector-receipt-sha256",
                 "terminal-inputs","terminal-manifest-sha256","output"):
        p.add_argument("--"+name,required=True)
    return p.parse_args()

def main():
    a=arguments();started=time.monotonic();out=Path(a.output);stage="source"
    if out.exists():raise ValueError("new independent terminal scoring output")
    os.umask(0o077);out.mkdir(mode=0o700,parents=True)
    report=dict(schema="hepta.shared-conditional-terminal-scoring.v1",passed=False,
        observed={},scored=[],model_calls=0,native_calls=0,training_updates=0)
    terminal=None;primary=None;partial=None
    signal.signal(signal.SIGALRM,lambda signum,frame:(_ for _ in ()).throw(
        TimeoutError("fixed standard-library terminal scoring deadline")))
    signal.alarm(60)
    try:
        repo=Path(a.repo).resolve(strict=True)
        if Path(__file__).resolve().parents[4]!=repo:raise ValueError("fixed repository layout")
        freeze,sources=verify_freeze(repo,a.source_freeze,a.freeze_sha256)
        write_json(out/"SOURCE_BEFORE.json",sources)
        root=Path(a.collection).resolve(strict=True)
        raw=read_exact(root/"COLLECTION_SEAL.json",observed=report["observed"])
        if sha(raw)!=a.collection_seal_sha256:raise ValueError("externally fixed actual collection seal")
        seal=decoded(raw)
        if (seal["schema"]!="hepta.shared-conditional-collection.v1" or seal["passed"] is not True
                or seal["complete"] is not True or seal["source_freeze"]!=freeze
                or seal["dataset_manifest"]!=contract.BANK_MANIFEST
                or seal["source_unchanged"] is not True or seal["inputs_unchanged"] is not True
                or seal["policy_inputs_include_no_future_values"] is not True
                or seal["physical"]!=dict(zip(contract.AXES[:3],contract.TOTAL_COST[:3]))
                or seal["logical_output_bytes"]!=contract.TOTAL_COST[3] or seal["owner_operations"]!=680
                or seal["native_calls"]!=0 or seal["training_updates"]!=0
                or type(seal["completed"]) is not list or len(seal["completed"])!=34
                or not contract.hex64(seal["model_family_generation"])):
            raise ValueError("only one complete frozen collection can be scored")
        receipt_raw=read_exact(root/"COLLECTOR_RECEIPT.json",observed=report["observed"])
        if sha(receipt_raw)!=a.collector_receipt_sha256:raise ValueError("external completed collector receipt pin")
        receipt=decoded(receipt_raw)
        if (receipt.get("passed") is not True or receipt.get("complete") is not True
                or receipt.get("source_freeze")!=freeze or receipt.get("completed")!=seal["completed"]
                or receipt.get("policy_manifest")!=seal["policy_manifest"]):
            raise ValueError("complete finalized collection receipt")
        terminal=TerminalInputs(a.terminal_inputs,a.terminal_manifest_sha256,a.freeze_sha256,
            seal["policy_manifest"]["sha256"])
        partial=os.fdopen(os.open(out/"SCORED_PARTIAL.jsonl",os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"wb")
        for index,(summary,expected) in enumerate(zip(seal["completed"],contract.requests())):
            stage="capture_"+str(index)
            if (summary["request_id"]!=expected["request_id"] or
                    summary["directory"]!=str(index).zfill(2)+"-"+expected["capture_id"]
                    or summary["model_family_generation"]!=seal["model_family_generation"]
                    or summary["physical"]!=dict(zip(contract.AXES[:3],contract.FULL_COST[:3]))
                    or summary["owner_operations"]!=20):
                raise ValueError("exact capture order and actual complete trace counts")
            scored=score_capture(root,summary,terminal,seal["model_family_generation"],report["observed"])
            raw=canonical(scored)+b"\n"
            if len(raw)>16384:raise ValueError("bounded single scored row")
            partial.write(raw);partial.flush();os.fsync(partial.fileno())
            report["scored"].append(scored)
        partial.close();partial=None;stage="separated_banks"
        rows=report["scored"]
        bank=dict(schema="hepta.shared-capture-training-bank.v1",
            dataset_manifest_sha256=contract.BANK_MANIFEST["sha256"],
            collector_source_freeze_sha256=a.freeze_sha256,scorer_source_freeze_sha256=a.freeze_sha256,
            contract_source_sha256=sha(Path(__file__).with_name("return_contract.py").read_bytes()),
            model_family_generation=seal["model_family_generation"],rows=rows[:21])
        validate_training_bank(bank,contract.BANK_MANIFEST["sha256"],seal["model_family_generation"],
            tuple(contract.BANK["splits"]["train"]))
        if ([r["split"] for r in rows]!=["train"]*21+["validation"]*7+["test"]*6
                or [r["capture_id"] for r in rows]!=[r["capture_id"] for r in contract.requests()]):
            raise ValueError("original capture split and heldout isolation")
        outputs={"train_bank.json":write_json(out/"train_bank.json",bank)}
        for split,selected in (("validation",rows[21:28]),("test",rows[28:])):
            outputs[split+"_evaluation.json"]=write_json(out/(split+"_evaluation.json"),dict(
                schema="hepta.shared-capture-terminal-evaluation.v1",split=split,rows=selected,
                dataset_manifest_sha256=contract.BANK_MANIFEST["sha256"],
                model_family_generation=seal["model_family_generation"],
                forbidden_as_policy_training_bank=True,heldout_kind="development_heldout"))
        source_after=verify_after(sources)
        if identity(read_exact(a.source_freeze))!=freeze:raise ValueError("source freeze changed")
        collection_after=verify_after(report["observed"]);terminal_after=terminal.verify_unchanged()
        if "torch" in sys.modules or "numpy" in sys.modules:raise ValueError("terminal scorer imported a numerical runtime")
        write_json(out/"SOURCE_AFTER.json",source_after)
        write_json(out/"COLLECTION_AFTER.json",collection_after)
        write_json(out/"TERMINAL_INPUT_AFTER.json",terminal_after)
        write_json(out/"TERMINAL_READ_LOG.json",dict(reads=terminal.read_log,collector_received_these_values=False))
        report.update(passed=True,source_freeze=freeze,collection_seal=identity(read_exact(root/"COLLECTION_SEAL.json")),
            terminal_manifest=terminal.manifest_identity,outputs=outputs,captures=34,train_rows=21,
            validation_rows=7,test_rows=6,fixed_window=0,actual_prefix_path_count=34,
            independent_sampling_unit="capture",overlapping_windows_used=False,
            semantic_alignment_claim=False,conditional_law_identified=False,
            image_target_is_known_past=True,future_video_errors_jointly_paired_by_capture=True,
            terminal_values_never_returned_to_collection_process=True,all_sources_and_inputs_unchanged=True)
        write_json(out/"SCORING_SEAL.json",report)
        return 0
    except BaseException as error:
        primary=error
        report.update(stage=stage,error_type=type(error).__name__,error=str(error)[:1024],
            traceback=traceback.format_exc(limit=8)[-4096:])
        try:write_json(out/"FAILED.json",report)
        except BaseException as save_error:print("failure evidence write: "+type(save_error).__name__,file=sys.stderr)
        traceback.print_exc();return 1
    finally:
        signal.alarm(0)
        if partial is not None:partial.close()
        report["elapsed_seconds"]=time.monotonic()-started
        try:write_json(out/"SCORER_RECEIPT.json",report)
        except BaseException:
            if primary is None:raise

if __name__=="__main__":raise SystemExit(main())
