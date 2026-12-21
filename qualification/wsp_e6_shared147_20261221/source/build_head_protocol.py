"""Deterministically bind one conditional readout to the accepted unique solve."""
import copy
import json
import sys
from pathlib import Path
import durable

SLOTS={"solver_protocol":"SOLVER_PROTOCOL.json","solver_claim":"SOLVER_CLAIM.json",
       "solver_parent_receipt":"SOLVER_PARENT_RECEIPT.json","accepted_solver_result":"SOLVER_RESULT.json",
       "candidate":"QUARANTINED_CANDIDATE_MODEL.json.gz"}


def derive(raw):
    durable.checks_enabled()
    assert set(raw)==set(SLOTS)
    root=json.loads(raw["solver_protocol"]);claim=json.loads(raw["solver_claim"])
    parent=json.loads(raw["solver_parent_receipt"]);result=json.loads(raw["accepted_solver_result"])
    protocol_sha=durable.pin(raw["solver_protocol"])["sha256"]
    assert root["review_complete"] and root["stage"]=="shared147_solver" and not root["automatic_retry"]
    assert root["maximum_solver_calls"]==root["maximum_candidates"]==1
    key=root["scientific_key"]
    assert claim["key"]==parent["key"]==result["scientific_key"]==key
    assert claim["protocol_sha256"]==parent["protocol_sha256"]==protocol_sha
    assert claim["source_pins"]==root["source_pins"] and claim["max_solver_calls"]==claim["max_candidates"]==1
    assert not claim["automatic_retry"] and parent["no_retry_permitted"]
    assert parent["exit_code"]==0 and parent["child_reaped"] and parent["child_state"]=="exited_and_reaped"
    assert not parent["timed_out"] and parent["failure"] is None and not parent["cleanup_errors"]
    assert parent["result_present"] and "parent_receipt_persistence_error" not in parent
    artifacts={p["name"]:p for p in parent["artifacts"]}
    assert len(artifacts)==len(parent["artifacts"])
    for role,name in (("solver_claim","CLAIM.json"),("accepted_solver_result","RESULT_PUBLIC.json"),
                      ("candidate","QUARANTINED_CANDIDATE_MODEL.json.gz")):
        assert durable.pin(raw[role])=={k:artifacts[name][k] for k in ("bytes","sha256")}
    assert result["scientific_completed"] and result["exit_code"]==0
    assert result["status"]=="READY_FOR_ORIGINAL_ENVIRONMENT_HEAD_CHECK"
    assert result["original46686_pass"] and result["original_outer_box_pass"] and result["full_target_exact_pass"]
    assert result["counts"]["solver_calls_started"]==result["counts"]["solver_calls_completed"]==1
    assert result["counts"]["candidate_checkpoints_created"]==result["counts"]["candidate_parameter_vectors_completed"]==1
    assert result["new_weight_candidates"]==1
    assert durable.pin(raw["candidate"])=={k:result["candidate"][k] for k in ("bytes","sha256")}
    completed={p["name"]:p for p in result["completed_artifacts"]}
    assert {k:completed["QUARANTINED_CANDIDATE_MODEL.json.gz"][k] for k in ("bytes","sha256")}==durable.pin(raw["candidate"])
    protocol=copy.deepcopy(root["conditional_readout"])
    assert protocol["stage"]=="saved_head_validation" and protocol["maximum_solver_calls"]==protocol["maximum_candidates"]==0
    staging=protocol["staging_root"]
    assert protocol["output"]==staging+"/execution_v1"
    protocol.update(schema="wsp.e6.shared147.original-head.derived.v1",review_complete=True,automatic_retry=False,
                    solver_key=key,solver_protocol_sha256=protocol_sha,source_pins=root["source_pins"])
    for role,name in SLOTS.items():protocol[role]=dict(path=staging+"/inputs/"+name,**durable.pin(raw[role]))
    protocol["e6_model"]=dict(path=staging+"/inputs/E6_MODEL.json.gz",**{k:root["e6_model"][k] for k in ("bytes","sha256")})
    return protocol


def main(protocol_path,preparation):
    durable.checks_enabled()
    root_raw=protocol_path.read_bytes();root=json.loads(root_raw)
    source=Path(__file__).resolve().parent
    assert set(p.name for p in source.glob("*.py"))==set(root["source_pins"])
    source_bytes={}
    for name,pin in root["source_pins"].items():source_bytes[name]=durable.checked(dict(pin,path=str(source/name)))
    executed=Path(root["output"])
    raw={"solver_protocol":root_raw,"solver_claim":(executed/"CLAIM.json").read_bytes(),
         "solver_parent_receipt":(executed/"PARENT_RECEIPT.json").read_bytes(),
         "accepted_solver_result":(executed/"RESULT_PUBLIC.json").read_bytes(),
         "candidate":(executed/"QUARANTINED_CANDIDATE_MODEL.json.gz").read_bytes()}
    protocol=derive(raw)
    original=durable.checked(root["e6_model"])
    preparation.mkdir();durable.sync_dir(preparation.parent)
    (preparation/"source").mkdir();(preparation/"inputs").mkdir();durable.sync_dir(preparation)
    manifest=[]
    for name,data in source_bytes.items():
        manifest.append(dict(name="source/"+name,**durable.write_bytes(preparation/"source"/name,data)))
    for role,name in SLOTS.items():
        manifest.append(dict(name="inputs/"+name,**durable.write_bytes(preparation/"inputs"/name,raw[role])))
    manifest.append(dict(name="inputs/E6_MODEL.json.gz",**durable.write_bytes(preparation/"inputs/E6_MODEL.json.gz",original)))
    manifest.append(dict(name="HEAD_PROTOCOL_FROZEN.json",**durable.save(preparation/"HEAD_PROTOCOL_FROZEN.json",protocol)))
    receipt=dict(status="DETERMINISTIC_CONDITIONAL_READOUT_PREPARATION_COMPLETE",solver_protocol=durable.pin(root_raw),
                 solver_result=durable.pin(raw["accepted_solver_result"]),candidate=durable.pin(raw["candidate"]),
                 head_protocol=manifest[-1],files=manifest,new_solver_calls=0,new_head_calls=0,new_weight_candidates=0)
    durable.save(preparation/"BUILD_RECEIPT.json",receipt)
    print(json.dumps(receipt,sort_keys=True))


if __name__=="__main__":
    durable.checks_enabled()
    main(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
