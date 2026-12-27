"""Bind complete final bundle. Preparation does not authorize a launch."""
from pathlib import Path
import datetime,hashlib,json,os
ROOT=Path(__file__).resolve().parents[1]
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
    for x in ("run","LAUNCH_INTENT.private.json","SCIENTIFIC_RUN_CLAIM.private.json","PROTOCOL_FROZEN.json"):
        if (ROOT/x).exists():raise ValueError("freeze only once before science")
    draft=json.loads((ROOT/"PROTOCOL_DRAFT.json").read_bytes())
    if draft["status"]!="DRAFT_NOT_FROZEN_NOT_EXECUTABLE":raise ValueError("reviewed draft")
    q=json.loads((ROOT/"QUALIFICATION.json").read_bytes())
    if q["actor_calls"] or q["real_worlds_generated"] or q["entropy_calls"] or not all(x["passed"] for x in q["checks"]):
        raise ValueError("data-free qualification required")
    source_files={str(p.relative_to(ROOT)):sha(p) for p in sorted((ROOT/"source").glob("*.py"))}
    if q["source_sha256"]!=source_files:raise ValueError("qualify final source closure")
    guard=json.loads((ROOT/"GUARD_QUALIFICATION.json").read_bytes())
    if (not guard["passed"] or guard["scientific_driver_exec"] or guard["Actor"] or guard["entropy"]
        or guard["source_sha256"]!=sha(ROOT/"source/parent_death_guard.py")
        or guard["qualifier_sha256"]!=sha(ROOT/"source/qualify_parent_death.py")):
        raise ValueError("final parent-death source qualification")
    resource=json.loads((ROOT/"RESOURCE_DECISION.json").read_bytes())
    if (resource["status"]!="EXECUTION_BACKEND_SELECTED"
        or resource["backend"] not in ("heptaruntime_colab","heptaruntime_kaggle","desktop_cpu_fallback")
        or resource["execution_root"]!=str(ROOT) or resource["request_id"]!=draft["request_id"]
        or resource["scientific_launches_before_freeze"]!=0 or not resource["current_cloud_availability_checked"]
        or not resource["single_owner_no_cross_backend_retry"]):
        raise ValueError("explicit current resource decision before entropy")
    source={str(p.relative_to(ROOT)):sha(p) for sub in ("source","support") for p in sorted((ROOT/sub).glob("*")) if p.is_file()}
    source["transport/safe_unpack_private_input.py"]=sha(ROOT/"transport/safe_unpack_private_input.py")
    declared=("PROTOCOL_DRAFT.json","DESIGN_DRAFT_ZH.md","ARMS_PREPARED.json","NUMERIC_PROFILE_FROZEN.json","QUALIFICATION.json",
        "INPUT_MANIFEST.json","INPUT_PREPARATION.private.json","INPUT_READ_LEDGER.private.json","RESOURCE_DECISION.json",
        "PAYLOAD_SIZE_ESTIMATE.json","ALPHA_LEDGER_AUDIT.json","GUARD_QUALIFICATION.json","README.md")
    declarations={x:sha(ROOT/x) for x in declared}
    arms=json.loads((ROOT/"ARMS_PREPARED.json").read_bytes());expected=draft["checkpoint_pins"]
    if set(arms["arms"])!=set(expected):raise ValueError("fixed five arms")
    for name,row in arms["arms"].items():
        if any(row[k]!=expected[name][k] for k in ("path","sha256","bytes","tensors","words","storage","execution")):
            raise ValueError("fixed endpoint identity "+name)
    p={k:draft[k] for k in ("request_id","namespace","arms","sampling","statistical_status","limits",
        "support_radius","thread_keys","evaluation","pairwise_comparisons","root_floor_reported_arms",
        "failure_and_reentry","comparison_limits","design_scope","lineage")}
    p.update(schema="BP4-centered-five-fixed-endpoints-prospective128-protocol-v1",status="FROZEN_BEFORE_ENTROPY",
        created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),fixed_root=str(ROOT),fixed_output_relative="run",
        checkpoint_pins=arms["arms"],design_exposure=arms["design_exposure"],source_pins=source,declaration_pins=declarations,
        input_manifest_sha256=declarations["INPUT_MANIFEST.json"],arms_prepared_sha256=declarations["ARMS_PREPARED.json"],
        numeric_profile_sha256=declarations["NUMERIC_PROFILE_FROZEN.json"],data_free_qualification_sha256=declarations["QUALIFICATION.json"],
        resource=resource,execution=resource["execution_description"],
        cost_accounting="All imports/identity/entropy/proposals/complete graphs/five original Actor passes/ten exact values per world/archives counted; zero training, solver or weight edits.",
        fresh_entropy_generated_at_freeze=False,fresh_worlds_generated_at_freeze=0,fresh_actor_calls_at_freeze=0)
    b=(json.dumps(p,sort_keys=True,indent=2,ensure_ascii=False)+"\n").encode()
    with (ROOT/"PROTOCOL_FROZEN.json").open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
    fd=os.open(ROOT,os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    print(json.dumps({"status":"FROZEN_NOT_LAUNCHED","protocol_sha256":hashlib.sha256(b).hexdigest(),"sources":len(source),"declarations":len(declarations),"Actor":0,"entropy":0}))
if __name__=="__main__":main()
