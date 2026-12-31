#!/usr/bin/env python3
"""Create a private, numerical-only export of two exact historical phone episodes."""
from pathlib import Path
import argparse, hashlib, json, sys, traceback
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from historical_sources import load_corpus
from phone_stem_contracts import edit_admission, FEATURE_ABI, OUTPUT_ABI

def emit(path,value):
    with path.open("x",encoding="utf-8") as f:
        f.write(json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n")
def pin(path):
    raw=path.read_bytes()
    return {"path":str(path),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def export(root,manifest,out):
    out=Path(out)
    out.mkdir(mode=0o700)
    try:
        corpus=load_corpus(root,manifest)
        rows=[];episodes=[]
        for identity in corpus.episodes():
            ledger=corpus.ledger(identity,historical_only=True)
            events=[ledger.encode(e) for e in corpus.events(identity)]
            rows.extend(events)
            episodes.append({"episode_id":identity,
                "complete_success":identity in corpus.successful_episodes(),"events":events})
        success=list(corpus.successful_episodes())
        other=[x for x in corpus.episodes() if x not in success]
        admission=edit_admission(corpus,train=success,protect=other,holdout=[],
            target_source="unprovided",feature71_materialized=False)
        emit(out/"EPISODES.json",{"schema":"hepta.phone-stem.private-historical-episodes.v1",
            "feature_abi":FEATURE_ABI,"output_abi":OUTPUT_ABI,"episodes":episodes,
            "raw_UI_text_or_owner_literals_exported":False,"kernel_forward_calls":0,
            "numeric_state_commit_implemented":False,"business_authority":False})
        emit(out/"SOURCE-PINS.private.json",{"schema":"hepta.phone-stem.original-byte-closure.v1",
            "corpus_manifest":pin(Path(manifest)),"files":corpus.source_pins,
            "original_source_files_modified":False})
        emit(out/"EDIT-ADMISSION.json",admission)
        result={"schema":"hepta.phone-stem.typed-export-result.v1","pass":True,
            "scope":"HOST-only historical input/receipt codec; no kernel execution, training, App integration or authority",
            "episodes":len(episodes),"complete_successful_episodes":len(success),
            "candidate_batches":sum(e["kind"]=="candidate_batch" for e in rows),
            "candidate_rows":sum(len(e.get("candidate_rows",())) for e in rows),
            "verified_positive_receipts":sum(e.get("receipt_input")==1 for e in rows),
            "verified_negative_receipts":sum(e.get("receipt_input")==-1 for e in rows),
            "retired_unclaimed":sum(e["kind"]=="retired" for e in rows),
            "unknown_terminal":sum(e["kind"]=="unknown" for e in rows),
            "environment_label_annotations":sum(len(e.get("supervision",())) for e in rows),
            "source_file_closure_count":len(corpus.source_pins),
            "all_candidate_x0_zero":all(r["features32"][0]==0 for e in rows for r in e.get("candidate_rows",())),
            "all_raw_UI_and_owner_literals_left_private":True,
            "independent_successful_holdout":0,"edit_admission":admission,
            "phone_calls":0,"kernel_forward_calls":0,"weights_edited":False,
            "model_or_task_activated":False,"business_semantic_model_qualified":False,
            "outputs":[pin(out/n) for n in ("EPISODES.json","SOURCE-PINS.private.json","EDIT-ADMISSION.json")]}
        emit(out/"RESULT.json",result)
        return result
    except Exception as error:
        emit(out/"FAILURE.json",{"pass":False,"error":str(error),
            "traceback":traceback.format_exc(),"phone_calls":0,"production_modified":False})
        raise
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--root",required=True);p.add_argument("--manifest",required=True);p.add_argument("--out",required=True)
    a=p.parse_args()
    r=export(a.root,a.manifest,a.out)
    print(json.dumps({"pass":r["pass"],"result":pin(Path(a.out)/"RESULT.json"),
        "candidate_rows":r["candidate_rows"],"positive_receipts":r["verified_positive_receipts"],
        "negative_receipts":r["verified_negative_receipts"],"edit_admitted":r["edit_admission"]["admitted"]},ensure_ascii=False))
