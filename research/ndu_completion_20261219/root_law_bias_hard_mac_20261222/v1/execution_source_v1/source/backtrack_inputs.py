"""Admit the published complete S2 result and its 27 fixed training-domain documents."""
import hashlib
import json
from pathlib import Path
import stat
from backtrack_math import SEEDS,admit,candidate,match_saved,need


def read(path,pin=None,limit=1<<24):
    path=Path(path)
    need(path.is_absolute() and path.resolve(strict=True)==path,"canonical_direction_document")
    before=path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size<=limit,
         "bounded_direction_file")
    raw=path.read_bytes()
    after=path.lstat()
    need((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==
         (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),"stable_direction_file")
    observed=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    need(pin is None or observed==pin,"whole_frozen_direction_identity")
    def pairs(items):
        result={}
        for key,value in items:
            need(type(key) is str and key not in result,"unique_direction_JSON_key")
            result[key]=value
        return result
    def bad(value):
        raise ValueError("nonfinite_direction_JSON:"+value)
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad),observed


def load_tables(root,checkpoint):
    root=Path(root)
    index,index_pin=read(root/"fixed_directions/INDEX.json",limit=65536)
    need(index["schema"]=="hepta.root-law-bias.hard-mac-direction-index.v1"
         and index["no_new_model_or_LP_execution"] is True,"fixed_hard_MAC_direction_index")
    expected={"fixed_directions/CERTIFICATE_"+str(seed)+".json" for seed in SEEDS}
    expected|={"fixed_directions/CANDIDATE_"+str(seed)+"_"+str(k)+".json" for seed in SEEDS for k in range(8)}
    expected|={"fixed_directions/PUBLICATION.json","fixed_directions/PARENT_RESULT.json"}
    need(set(index["files"])==expected,"closed_27_direction_documents_and_two_actual_receipts")
    receipt,_=read(root/"fixed_directions/PUBLICATION.json",index["files"]["fixed_directions/PUBLICATION.json"])
    parent,_=read(root/"fixed_directions/PARENT_RESULT.json",index["files"]["fixed_directions/PARENT_RESULT.json"])
    need(receipt["schema"]=="hepta.hard-mac.direction-publication-receipt.v1"
         and receipt["complete_direction_preparation"] is True
         and receipt["source_and_runtime_unchanged"] is True
         and all(type(receipt[k]) is int and receipt[k]==0 for k in
             ("child_exit_code","parent_exit_code","actual_H_exit_code","actual_ref_exit_code"))
         and receipt["kernel_final_waitid"]=="ECHILD"
         and all(receipt[k] is True for k in ("output_complete","output_durable",
             "terminal_publication_confirmed","stdout_eof","stderr_eof","all_content_and_blob_equal"))
         and receipt["publication"]==receipt["actual_ref_commit"]
         and len(receipt["publication"])==40
         and all(c in "0123456789abcdef" for c in receipt["publication"])
         and receipt["parent_result"]==index["files"]["fixed_directions/PARENT_RESULT.json"],
         "actual_completed_S2_and_normal_ref")
    need(parent["schema"]=="hepta.hard-mac.preparation-parent.v1" and parent["phase"]=="directions"
         and parent["passed"] is True and parent["first_error"] is None
         and parent["child_exit_code"]==0 and parent["timed_out"] is False
         and parent["source_and_runtime_unchanged"] is True and parent["before"]==parent["after"]
         and parent["adopted"]["complete"] is True and parent["adopted"]["final_waitid"]=="ECHILD"
         and parent["verification"]["checked_seeds"]==list(SEEDS)
         and parent["verification"]["checked_slots"]==24
         and parent["verification"]["exact_primal_dual_certificates"]==3
         and parent["verification"]["new_LP_solves"]==0
         and parent["verification"]["IO"]["complete_saved_IO"] is True,
         "full_saved_S2_parent_proof")
    need(receipt["source_publication"]==parent["before"]["source"]["publication"]
         and receipt["source_freeze_sha256"]==
             parent["before"]["source"]["files"]["SOURCE_FREEZE.json"]["sha256"],
         "same_S2_runtime_source_provenance")
    files={};tables={}
    for seed in SEEDS:
        checkpoint()
        name="fixed_directions/CERTIFICATE_"+str(seed)+".json"
        saved,pin=read(root/name,index["files"][name])
        need(pin==receipt["files"][Path(name).name],"published_direction_certificate")
        files[name]=pin
        admitted=admit(saved)
        need(admitted["seed"]==seed,"direction_seed_identity")
        tables[seed]=[]
        for k in range(8):
            checkpoint()
            name="fixed_directions/CANDIDATE_"+str(seed)+"_"+str(k)+".json"
            saved,pin=read(root/name,index["files"][name])
            need(pin==receipt["files"][Path(name).name],"published_stored_direction_slot")
            proposed=candidate(admitted,k)
            match_saved(proposed,saved)
            tables[seed].append(proposed);files[name]=pin
    need(set(receipt["files"])=={Path(name).name for name in files},"exact_S2_published_scientific_inventory")
    for name,pin in index["files"].items():
        checkpoint();read(root/name,pin)
    return tables,dict(files=files,index=index_pin,
        direction_publication=receipt["publication"],parent_result=receipt["parent_result"],
        LP_profile="weak_quality_pixel_cost",old_cost_increasing_reference_mixing=False,
        reused_reverse_API_calls=4608,new_reverse_API_calls=0,actual_endpoint_evaluations_here=0,
        no_USPS_result_selection=True)
