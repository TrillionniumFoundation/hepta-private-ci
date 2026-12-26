"""Create-only metadata recipe projection. No scientific module is imported."""
import copy,difflib,hashlib,json,os,pathlib,stat,time
ROOT=pathlib.Path("/home/qian-qi/hepta-cell-fcf2-learn-a4-b2-formal-preparation-20261223-v3")
OLD=pathlib.Path("/home/qian-qi/hepta-cell-fcf2-learn-a4-b2-formal-preparation-20261223-v1")
CORE=pathlib.Path("/home/qian-qi/hepta-cell-fcf2-learn-a4-storage-b2-static-20261223-v3")
STUDY="/home/qian-qi/hepta-cell-fcf2-learn-a4-b2-study-20261223-v3"
TRANSPORT="/home/qian-qi/a4b2v3"
def need(ok,why):
    if not ok: raise ValueError(why)
def raw(path,limit=4*1048576):
    p=pathlib.Path(path);s=p.lstat()
    need(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size<=limit,"bounded original regular file")
    b=p.read_bytes();need(len(b)==s.st_size,"complete original bytes");return b
def pin(p,b=None):
    b=raw(p) if b is None else b
    return {"path":str(p),"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def checked(p):
    b=raw(p["path"]);need(pin(p["path"],b)==p,"exact original FilePin");return json.loads(b)
def fixed(root,name,n,h):
    return checked({"path":str(root/name),"bytes":n,"sha256":h})
def put(name,v):
    p=ROOT/name;p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    b=v if isinstance(v,bytes) else (json.dumps(v,sort_keys=True,indent=2)+"\n").encode()
    with p.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
    return pin(p,b)
SOURCE={"path":str(CORE/"SOURCE_MANIFEST_B2_V3.json"),"bytes":23290,"sha256":"c9f9a9203ca03f52167c224987823992b84d4d281ab29a4bc1ff22332433a5c6"}
SCOPE={"path":"/home/qian-qi/hepta-cell-fcf2-learn-a4-b2-identity-metadata-v3r2-20261223/TWO_STAGE_SCOPE_PLAN_V3R2.json","bytes":6021,"sha256":"2b86f285f58e5d020a70177fd9a7a72917210dfef503bd3ece8fb4c63150d63f"}
def guards():
    m=checked(SOURCE);need(len(m["files"])==88,"same88 member closure");seen=set()
    for r in m["files"]:
        p=pathlib.PurePosixPath(r["path"])
        need(not p.is_absolute() and ".." not in p.parts and r["path"] not in seen,"contained unique source")
        seen.add(r["path"]);b=raw(CORE.joinpath(*p.parts))
        need(len(b)==r["bytes"] and hashlib.sha256(b).hexdigest()==r["sha256"],"source unchanged")
def embedded(row):
    b=row["raw_utf8"].encode();p=row["original_pin"]
    need(pin(p["path"],b)==p,"raw UTF8 retains original host path and exact content")
    return json.loads(b)
def stage(row,bound,go_raw):
    need(row["stage"]==bound["stage"] and row["host"]==bound["host"],"same ordered host")
    a=row["originals"];need(set(a)=={"h_terminal","begin","result","terminal","observed","root_go"},"six originals")
    h,b,r,t,o,g=[embedded(a[k]) for k in ("h_terminal","begin","result","terminal","observed","root_go")]
    pins={k:v["original_pin"] for k,v in a.items()}
    need(a["root_go"]["raw_utf8"]==go_raw and g["status"]=="GO"
         and g["stages"][row["stage"]]==bound and g["formal_study_authorized"] is False,"same actual scope GO")
    for k,n in (("begin","BEGIN.json"),("result","RESULT.json"),("terminal","TERMINAL.json"),("observed","OBSERVED.json")):
        need(pins[k]["path"]==bound["output_directory"]+"/"+n,"original output paths unchanged")
    need(pins["root_go"]["path"]==bound["actual_scope_GO_path"],"original GO path")
    need(h["job_id"]==row["job_id"] and h["launch_nonce"]==row["launch_nonce"] and h["launch_nonce"]
         and h["state"]=="succeeded" and h["exit_code"]==0 and h["cancelled"] is False
         and h["timed_out"] is False and h["automatic_retry"] is False
         and h["output_complete"] is True and h["output_durable"] is True
         and h["terminal_publication_confirmed"] is True,"actual authoritative h success")
    need(b["stage"]==r["stage"]==o["stage"]==bound["stage"] and b["input"]==bound["inputs"]
         and b["runtime_manifest"]==bound["runtime_manifest"] and b["root_go"]==pins["root_go"]
         and b["attempts"]==1,"original runtime/input/GO binding")
    need(r["status"]==t["status"]==o["status"]=="PASS" and r["error"] is None
         and r["source_before"]==r["source_after"] and r["case_count"]==len(bound["case_ids"])
         and [v["case"] for v in r["completed_cases"]]==bound["case_ids"]
         and r["new_Reader_calls"]==r["new_native_calls"]==r["official_feature_label_payload_reads"]==0
         and r["artificial_profile_relabelled"] is False and r["old_qualifications_reexecuted"] is False,
         "complete original metadata roster, no new science")
    need(t["result"]==o["result"]==pins["result"] and o["terminal"]==pins["terminal"],"original result chain")
    start=b["started_ns"];deadline=b["original_deadline_ns"];end=o["actual_end_ns"]
    need(type(start) is int and type(deadline) is int and deadline-start==60_000_000_000
         and r["original_started_ns"]==t["original_started_ns"]==o["original_started_ns"]==start
         and r["original_deadline_ns"]==t["original_deadline_ns"]==o["original_deadline_ns"]==deadline
         and start<=t["after_result_write_ns"]<=end<deadline
         and end-start==o["observed_elapsed_ns"],"original60s includes result and terminal handling")
    need(o["final_instrumentation_write_unmeasured"] is True
         and o["h_authoritative_exit_zero_also_required"] is True,"unmeasured tail not invented")
    need(len(r["actual_top_level_calls"])==(3 if row["stage"]=="rog_profile3" else 9),"same12-call total")
    return {"stage":row["stage"],"host":row["host"],"job_id":row["job_id"],"originals":pins,
       "original_started_ns":start,"actual_end_ns":end,"observed_elapsed_ns":end-start,
       "clock_id":o["clock_id"],"original_deadline_ns":deadline,"case_ids":bound["case_ids"],
       "new_Reader_calls":0,"new_native_calls":0,"official_feature_label_payload_reads":0,
       "full_job_active_ns":None,"preprobe_interpreter_startup_and_final_write_unmeasured":True}

def main():
    started=time.monotonic_ns();guards()
    need(not pathlib.Path(STUDY).exists() and not pathlib.Path(TRANSPORT).exists(),"fresh independent outputs")
    preview=fixed(ROOT,"FORMAL_INPUT_RECIPE_PREVIEW_B2_V3.json",9736,"951ab27b01cdfe4c8db9550b6cd7c23bf766afbacb7bef944cb77432dc42e767")
    base=fixed(ROOT,"HISTORICAL_COST_BASE_B2_V3.json",6630,"4ee60e5a8d08ad72cbf367e11e70a4d576520f200c480e8816df745e782e482e")
    fixed(ROOT,"FROZEN_ASSETS_B2_V3.json",21366,"5c9c3c1479cb61c982c070f1bee20e255b2bf269e7312821ebad80cc610f57e6")
    fixed(ROOT,"RUNTIME_OWNER_CONTRACT_B2_V3.json",441,"c39d8147b067c3b4df92cd84db5df07a5deba19bb68d89caa4e885040de9a484")
    ev=fixed(ROOT,"IDENTITY_METADATA_ORIGINALS_V3.json",62234,"dc71dd490bb066e636e6b754e794f7bf83a73c29a4c4ff3868c11ff38a091608")
    plan=checked(SCOPE)
    need(ev["schema"]=="hepta.research.b2-v3-identity-originals.v1"
         and ev["formal_study_authorized"] is False
         and [r["stage"] for r in ev["stages"]]==plan["stage_order"],"same actual two-stage original index")
    g=ev["stages"][0]["originals"]["root_go"]["raw_utf8"]
    reports=[stage(r,plan["stages"][r["stage"]],g) for r in ev["stages"]]
    need([r["job_id"] for r in reports]==["1a2a684ce2c-d253-1881f","1a2a6852cd9-d253-18828"],
         "original once-only jobs, not later replacement")
    scope={"schema":"hepta.research.b2-v3-identity-metadata-cost-scope.v1","status":"PASS_METADATA_ONLY",
      "original_index":pin(ROOT/"IDENTITY_METADATA_ORIGINALS_V3.json"),"scope_plan":SCOPE,"stages":reports,
      "case_count":8,"top_level_function_calls":12,"new_Reader_calls":0,"new_native_calls":0,
      "formal_study_authorized":False,"cumulative_internal_reservation_ns":120000000000,
      "cumulative_outer_reservation_seconds":180,
      "sum_of_separate_observed_intervals_ns":sum(r["observed_elapsed_ns"] for r in reports),
      "full_job_or_historical_active_ns":None,"cross_host_timestamps_subtracted":False,
      "physical_write_bytes":None,"original_interpreter_startup_and_final_write_unknown":True,
      "root_actual_results_review_commit":"a172430aa08b3563ac9bc7f630d127a68247036b"}
    need(scope["sum_of_separate_observed_intervals_ns"]==133824653,"actual observed sum")
    scope_pin=put("history/IDENTITY_METADATA_COST_SCOPE_REVIEW_V3.json",scope)
    base["original_scope_reports"].append(scope_pin)
    base["identity_metadata_revision"]={"status":"ACTUAL_EIGHT_CASE_METADATA_PASS","scope":scope_pin,
      "not_formal_scientific_success":True,"original_two_stage_reservation_ns":120000000000}
    base["status"]="FINAL_HISTORY_FOR_NEW_B2_V3"
    history_pin=put("HISTORICAL_COST_INVENTORY_B2_V3.json",base)
    recipe=copy.deepcopy(preview)
    recipe["config"]["historical_cost_inventory"]=history_pin
    recipe["status"]="EXACT_METADATA_AWAITING_ROOT_CURATOR_GO"
    recipe.pop("allowed_before_recipe_freeze_change_only")
    recipe["identity_metadata_history"]=scope_pin
    recipe_pin=put("FORMAL_INPUT_RECIPE_B2_V3.json",recipe)
    c=recipe["config"]
    old=fixed(OLD,"FORMAL_INPUT_RECIPE_B2.json",9228,"c3829c08d8211dcd2410531e88627d218142d485e8a6d683c8b669aa458e8d12")["config"]
    for k in ("unit_order","learning_generations","owner_valid_from_ms","owner_expires_ms","prior_study_failure",
              "protocol_sha256","logical_cell_id","normalizer_shared_across_all_units","baseline_dependencies",
              "curator_result","python"):
        need(c[k]==old[k],"original fixed scientific field: "+k)
    diff="".join(difflib.unified_diff((json.dumps(old,sort_keys=True,indent=2)+"\n").splitlines(True),
          (json.dumps(c,sort_keys=True,indent=2)+"\n").splitlines(True),
          fromfile="original_B2_recipe_config",tofile="new_B2_V3_recipe_config"))
    put("B2_TO_V3_INPUT_RECIPE.diff",diff.encode())
    go=fixed(OLD,"ROOT_STUDY_GO_TEMPLATE_B2.json",5102,"da60c483a4d90018c791ee84ca4cf1d3c5a1c7282967eabb819a925d6829ad82")
    go.update(source_manifest_sha256=SOURCE["sha256"],accounting_contract=c["accounting_contract"],
      storage_contract=c["storage_contract"],frozen_asset_manifest=c["frozen_asset_manifest"],
      historical_cost_inventory=history_pin,capacity_dependency_external_admission=c["a2_capacity_admission"],
      identity_metadata_cost_scope=scope_pin,prior_B2_failure_scope=base["failed_B2_formal"]["scope"],
      root_review="Independent new B2 V3 identity-binding revision; no resumed B1/B2. Same56/112,1200s,512MiB,2GiB,originallease,ELF and all scientific rules. Metadata PASS is not formal scientific success.")
    put("ROOT_STUDY_GO_TEMPLATE_B2_V3.json",go)
    execution=fixed(OLD,"FORMAL_PLAN_B2.json",4781,"68b485b1e39181a6bd51b9416ee91db1a02368b042167be6bf5cb0e8bf9e9c2f")
    execution.update(source_manifest=SOURCE,recipe=recipe_pin,asset_manifest=c["frozen_asset_manifest"],
      history_inventory=history_pin,runtime_contract=c["runtime_owner_contract"],
      actual_identity_metadata_dependency=scope_pin,prior_B2_failure_scope=base["failed_B2_formal"]["scope"])
    cmd=execution["command"]
    cmd.update(cwd=str(ROOT),idempotency_key="cell-fcf2-a4-b2-v3-fixed-har-study-20261223")
    cmd["args"]=["-I","-B",str(CORE/"source/study_entry.py"),"--inputs",str(ROOT/"EXECUTION_INPUTS_B2_V3.json"),
      "--inputs-sha256","ROOT_FINAL_EXECUTION_INPUTS_SHA256","--go",str(ROOT/"ROOT_STUDY_GO_B2_V3.json"),
      "--go-sha256","ROOT_ACTUAL_STUDY_GO_SHA256"]
    plan_pin=put("FORMAL_PLAN_B2_V3.json",execution)
    guards()
    result={"schema":"hepta.research.b2-v3-formal-freeze.v1","status":"WAITING_FOR_TWO_ROOT_GO_FILES",
      "source":SOURCE,"recipe":recipe_pin,"plan":plan_pin,"history":history_pin,"metadata_scope":scope_pin,
      "source88_unchanged":True,"new_scientific_execution_or_formal_payload_reads":0,
      "original_old_failures_and_unknown_costs_retained":True,
      "engineering_observed_ns_before_receipt_write":time.monotonic_ns()-started,
      "full_historical_active_ns":None,"bootstrap_and_final_instrumentation_write_unknown":True}
    receipt=put("FORMAL_FREEZE_RESULT_V3.json",result)
    print(json.dumps({"receipt":receipt,"recipe":recipe_pin,"plan":plan_pin,"scientific_execution":False},sort_keys=True))

if __name__=="__main__":
    try:main()
    except BaseException:
        import traceback
        put("FORMAL_FREEZE_FAILURE_V3.json",{"status":"FAILED_METADATA_ONLY","traceback":traceback.format_exc(),
          "new_models_or_formal_payload_reads":0,"formal_study_started":False})
        raise
