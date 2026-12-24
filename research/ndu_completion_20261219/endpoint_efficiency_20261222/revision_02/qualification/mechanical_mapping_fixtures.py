"""Eight synthetic mapper boundaries; no original source/model/NPZ is opened by these functions."""
import copy
from assemble_strict_endpoint import (mechanical_contract,consumer_constants,MECHANICAL_FREEZE)

CASES=("mechanical_maps_separate","strict_audit_cannot_shadow_legacy",
       "mechanical_parent_commit_rejected","mechanical_parent_freeze_rejected",
       "mechanical_consumer_changed_rejected","mechanical_missing_legacy_target_rejected",
       "mechanical_local_bytes_mismatch_rejected","strict_origin_bytes_mismatch_rejected")
RAISE=set(CASES[1:])

def action(kind,legacy_template,audit_template):
    legacy=copy.deepcopy(legacy_template);audit=copy.deepcopy(audit_template)
    local={};origins={}
    for mapping,key in ((legacy,"path"),(audit,"origin")):
        for name,row in mapping["files"].items():
            local[name]={k:row[k] for k in ("bytes","sha256")}
            origins[row[key]]={k:row[k] for k in ("bytes","sha256")}
    raw=("PARENT="+repr(legacy["parent_commit"])+"\nPARENT_FREEZE="+repr(MECHANICAL_FREEZE)
         +"\nPARENT_SHA="+repr(legacy["parent_freeze_sha256"])+"\n").encode()
    consumer=consumer_constants(raw)
    if kind=="strict_audit_cannot_shadow_legacy":
        legacy=copy.deepcopy(audit)
    elif kind=="mechanical_parent_commit_rejected":
        legacy["parent_commit"]="0"*40
    elif kind=="mechanical_parent_freeze_rejected":
        legacy["parent_freeze_sha256"]="0"*64
    elif kind=="mechanical_consumer_changed_rejected":
        consumer["PARENT"]="0"*40
    elif kind=="mechanical_missing_legacy_target_rejected":
        del legacy["files"][sorted(legacy["files"])[0]]
    elif kind=="mechanical_local_bytes_mismatch_rejected":
        local[sorted(legacy["files"])[0]]["sha256"]="0"*64
    elif kind=="strict_origin_bytes_mismatch_rejected":
        origin=audit["files"][sorted(audit["files"])[0]]["origin"]
        origins[origin]["sha256"]="0"*64
    elif kind!="mechanical_maps_separate":
        raise ValueError("unknown_mapper_fixture")
    result=mechanical_contract(consumer,legacy,audit,local,origins)
    return (result["legacy_count"]==24 and result["strict_audit_count"]==8
            and result["inherited_upstream_validator_unchanged"] is True)
