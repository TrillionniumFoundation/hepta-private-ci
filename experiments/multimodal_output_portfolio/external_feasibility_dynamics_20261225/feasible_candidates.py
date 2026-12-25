"""Fixed candidate slots; identical dynamic generators share one evaluation."""
from candidates import save_model,load_model
from feasible_config import CANDIDATES,PROFILE
from recording import write_json

def retain(store,state,name,value,anchor,reference):
    if name not in {key for key,_ in CANDIDATES} or name in state["records"]:
        raise ValueError("Unknown or repeated fixed candidate slot")
    record = save_model(store.root,"models/"+name,value.parameters,anchor,
                        state["updates"],state["iterations"])
    record["learning_method"] = {"profile":PROFILE,"learning_phase":state["learning_phase"],
        "restoration_iterations":state["restoration_iterations"],"ndu_iterations":state["ndu_iterations"]}
    write_json(store.root/record["directory"]/"learning_checkpoint.json",record["learning_method"])
    state["records"][name] = record
    state["record_owners"][name] = state["segment_index"]
    store.assessment(name+"_full_tree",value,anchor,reference,full=True)

def candidate_order(records):
    candidates = [{"candidate_id":0,"name":"static_emit3","kind":"static_emit_bypass"}]
    missing,aliases,seen = [],[],{}
    for name,index in CANDIDATES:
        if name not in records:
            missing.append({"candidate_id":index,"name":name,"status":"not_created"})
            continue
        record = records[name]
        identity = record["metadata"]["parameters_sha256"]
        if identity in seen:
            aliases.append({"candidate_id":index,"name":name,"canonical_candidate_id":seen[identity],
                            "parameters_sha256":identity,"additional_model_evaluations":0})
        else:
            seen[identity] = index
            candidates.append({"candidate_id":index,"name":name,"kind":"sampled_dynamic",
                               "checkpoint":record})
    return candidates,missing,aliases
