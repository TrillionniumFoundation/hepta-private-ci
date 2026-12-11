"""Read-only binding/availability audit; never imports or runs a model producer."""
import time
ENTRY = time.monotonic()
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def need(value, why):
    if not value:
        raise ValueError(why)

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode()

def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()

def pin(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def unwrap(raw):
    value = json.loads(raw)
    if value.get("status") == "fulfilled":
        value = value["value"]
    need(not value.get("isError"), "successful metadata receipt")
    return json.loads(next(x["text"] for x in value["content"] if x["type"] == "text"))

def main():
    pp = ROOT / "READ_ONLY_BINDINGS.json"
    protocol = json.loads(pp.read_bytes())
    need(protocol["scope"] == "AUTHORIZED_READ_ONLY_SOURCE_AND_METADATA_NO_MODEL_EXECUTION", "scope")
    for name, spec in protocol["files"].items():
        need(pin(ROOT/name) == spec, "complete retained input:"+name)
    job = json.loads((ROOT/"current_job.private.json").read_bytes())
    source = json.loads((ROOT/"closed_action_source.private.json").read_bytes())
    candidate = json.loads((ROOT/"bound_inputs/current_candidate.private.json").read_bytes())
    cache = json.loads((ROOT/"bound_inputs/CACHE_BINDINGS_PRIVATE.json").read_bytes())
    sid, cid = source["source_id"], candidate["candidate_id"]
    need(sid == digest({k:v for k,v in source.items() if k != "source_id"}), "canonical source id")
    need(cid == digest({k:v for k,v in candidate.items() if k != "candidate_id"}), "canonical candidate id")
    need(sid == job["closed_action_source_id"] == candidate["closed_action_source_id"] ==
         candidate["action_phase"]["source_id"], "actual job/candidate/phase source identity")
    need(pin(ROOT/"closed_action_source.private.json")["sha256"] ==
         job["closed_action_source_sha256"] == candidate["closed_action_source_sha256"], "complete source byte authority")
    need(source["parent_id"] == job["parent_id"] == candidate["parent_id"], "fixed parent")
    need(source["training_cutoff_ms"] == job["closed_action_training_cutoff_ms"], "fixed label cutoff")
    need(job["output_directory"].endswith("/c216bbf84a164b52050b719f352e5c5e4f4feab18de2015af1cfd1ed00aab286/artifact"), "known original job output")
    need(job["objective"] == candidate["objective"] and job["objective"]["schema"] ==
         "heptatrader.laya-resident-objective.v8", "actual v8 objective")
    row_map = {r["row_id"]:r for r in source["closed_source"]["rows"]}
    need(len(row_map) == len(source["closed_source"]["rows"]), "unique original source ids")
    pairs = source["pair_row_ids"]
    flat = [r for pair in pairs for r in pair]
    ids = source["calibration_row_ids"]
    need(len(pairs) == 20 and len(flat) == len(set(flat)) == len(ids) == 40 and
         set(flat) == set(ids) and flat == candidate["action_phase"]["unique_row_ids"], "exact original forty selected rows")
    need(all(len(pair) == 2 for pair in pairs), "twenty original pairs")
    checked = []
    for rid in ids:
        row = row_map[rid]
        probs = row["frozen_parent_probs"]
        need(len(probs) == 7 and all(type(x) in (int,float) and math.isfinite(x) for x in probs), "stored parent output shape")
        pred = max(range(7), key=lambda i:probs[i])
        need(type(row["parent_correct"]) is bool and row["parent_correct"] == (pred == row["target_class"]), "parent label agrees with stored first argmax")
        need(row["parent_id"] == job["parent_id"] and row["future_outcome_available_ms"] <= source["training_cutoff_ms"], "original parent and cutoff")
        need(row["input_id"] == digest(row["state"]), "original sealed causal state identity")
        checked.append({"row_id":rid, "parent_first_argmax":pred, "target_class":row["target_class"],
                        "parent_correct":row["parent_correct"], "state_keys":sorted(row["state"])})
    need(all([row_map[r]["parent_correct"] for r in pair] == [True,False] for pair in pairs), "fixed one ACT then one ESCALATE pairing")
    steps = candidate["action_phase"]["steps"]
    need(len(steps) == 80 and all(s["epoch"] == i//20+1 and s["batch_in_epoch"] == i%20+1 and
         s["closed_action_row_ids"] == pairs[i%20] for i,s in enumerate(steps)), "all eighty stored step identities")
    module_checks = []
    for name, local in protocol["job_module_sources"].items():
        actual = pin(ROOT/local)["sha256"]
        expected = job["runtime_sha256"]["learn/laya_cell/"+name]
        need(actual == expected, "actual job source byte identity:"+name)
        module_checks.append({"name":name,"sha256":actual,"job_pin_equal":True})
    price_checks = []
    for name, expected in protocol["root_existing_price_certificate_source_pins"].items():
        actual = job["runtime_sha256"]["learn/laya_cell/"+name]
        need(actual == expected, "price proof source pin bridge:"+name)
        price_checks.append({"name":name,"job_pin":actual,"root_reported_complete_source_pin":expected,"equal":True})
    inv = unwrap((ROOT/"CANDIDATE_INVENTORY_TERMINAL.private.json").read_bytes())["snapshot"]
    need(inv["state"] == "completed" and inv["snapshot_ready"] and inv["statistics"]["coverage_complete"] and
         inv["statistics"]["traversal_complete"] and inv["next_cursor"] is None, "complete bounded candidate inventory")
    inventory = sorted(x["path"] for x in inv["results"])
    need(inventory == ["artifact/adapter.safetensors","artifact/candidate.json",
                       "gpu-tmp/comgr-cache/llvmcache.timestamp","sandbox-train.json"], "actual original candidate files")
    need(job.get("parent_action_cache_profile") is None and job.get("parent_action_cache_input") is None and
         candidate.get("parent_action_cache") is None, "parent ACT derived cache not enabled in this actual job")
    overlap = sorted(set(ids)&set(cache["ordered_row_ids"]))
    binding_pin, auditor_pin = pin(pp), pin(Path(__file__))
    out = {"schema":"hepta.act.closed40.actual-source-and-cache-availability.v1",
      "status":"COMPLETE_READ_ONLY_METADATA_AND_SOURCE_AUDIT", "candidate_id":cid,
      "source_id":sid,"complete_source":pin(ROOT/"closed_action_source.private.json"),
      "complete_actual_job":pin(ROOT/"current_job.private.json"),
      "actual_job_runtime_directory":job["runtime_directory"],
      "source_rows":len(row_map),"selected_rows":len(ids),"selected_pairs":len(pairs),
      "stored_training_step_identity_checks":len(steps),"parent_correct_ACT":sum(r["parent_correct"] for r in checked),
      "parent_wrong_ESCALATE":sum(not r["parent_correct"] for r in checked),
      "parent_label_argmax_disagreements":0,"existing_ACT210_RAW_rows":len(cache["ordered_row_ids"]),
      "row_id_overlap_with_existing_ACT210":len(overlap),"overlap_row_ids":overlap,
      "candidate_directory_inventory":inventory,"candidate_inventory_scope":inv["statistics"]["coverage_scope"],
      "parent_action_cache_enabled_in_actual_job":False,
      "actual_job_source_byte_checks":module_checks,"price_source_pin_bridge":price_checks,
      "selected_row_checks":checked,
      "missing_for_actual_current_head_training":["forty current frozen-PRICE ACT inputs772 or hidden256; for restricted P64 readout, hidden64 plus original base2 outputs suffice with exact numerical-profile binding", "current PRICE outputs on these forty if current-answer correctness is the intended objective instead of frozen-parent correctness"],
      "source_level_findings":["run_closed_action_phase captures current ACT inputs into a local RAM dictionary; its returned receipt has losses, gradient digests, norms and ids, not input/hidden arrays", "parent_action_cache caches only pre-update parent ACT2 logits when enabled; it explicitly excludes current PRICE-dependent inputs", "resident_predict writes old prediction probabilities and causal quote inputs, not Laya pooled or hidden activations"],
      "not_proved":["no possible unobserved cache elsewhere on the machine", "independent revalidation of all116 original prediction/outcome files", "current model accuracy or current-price agreement on these40", "new data capture, fitting, deployment or fresh generalization"],
      "new_NN":0,"new_softmax":0,"new_optimizer":0,"new_weight_edit":0,"new_graph_DP":0,
      "source_transport_failures_retained":4,"scientific_retries":0,
      "metadata_audit_CPU_seconds":time.process_time(),"metadata_audit_wall_seconds":time.monotonic()-ENTRY,
      "metadata_cost_scope":"Read-only local identity/field checks and all bound input hashes through final snapshot; final small result serialization/write/readback/print/exit excluded.",
      "remote_read_cost_scope":"Remote source I/O timings/CPU not measured as a scientific compute run; original complete receipts and failures retained.",
      "binding_manifest":binding_pin,"auditor_source":auditor_pin}
    raw = (json.dumps(out,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+"\n").encode()
    with (ROOT/"RESULT_PRIVATE.json").open("xb") as f:
        f.write(raw)
    need((ROOT/"RESULT_PRIVATE.json").read_bytes() == raw, "complete metadata result")
    print(json.dumps({k:v for k,v in out.items() if k not in ("selected_row_checks","overlap_row_ids")},sort_keys=True))

if __name__ == "__main__":
    main()
