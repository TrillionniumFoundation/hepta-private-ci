from pathlib import Path
import ast,difflib,hashlib,json
B=Path(__file__).resolve().parent
old=Path('/home/agent/hepta-research-9712401570d1/runtime_indexed152_actions_actual_v1r1/metadata/review_saved_partial_r1r1.py').read_text()
s=old.replace('Audit only newly retained R1 partial outputs; never invoke model or router.','Audit only newly retained R2 complete outputs; never invoke model or router.').replace('pft.indexed152-retained-record-audit.v1','pft.indexed152-r2-retained-record-audit.v1')
s=s.replace('def partial_audit(root,fixture_path,profile_path,outer_path):','def complete_audit(root,fixture_path,profile_path,outer_path):')
a=s.index('    check(outer["status"]=="failed_retained_prefix"');z=s.index('    requests=[parse(x)',a)
s=s[:a]+'''    check(outer["status"]=="completed_passed" and outer["completed"] is True and
          outer["scientific_completed"] is True and outer["scientific_gates_passed"] is True and
          outer["terminal_unknown"] is False and not outer["errors"],"OUTER_PASSED_KNOWN_TERMINAL")
    owner=document(saved.root/"OWNER_RESULT.json",2<<20)
    pin=owner["child_result"]
    result=document(saved.root/"COMBINATION_RESULT.json",2<<20,(pin["bytes"],pin["sha256"]))
    check(owner["status"]=="completed_scientific_pass" and owner["scientific_success"] is True and
          owner["primary_terminal_received"] is True and owner["primary_exit_code"]==0 and
          owner["owned_tree_empty"] is True and owner["terminal_unknown"] is False and
          owner["complete_owned_cost_available"] is True and not owner["errors"] and not owner["cleanup_errors"],
          "INNER_KNOWN_PASS")
    check(result["status"]=="completed_passed" and result["scientific_gates_passed"] is True and
          not result["errors"] and result["generation"]=="2","COMPLETE_RESULT")
    check(intent["source_before"]==expected_sources and
          owner["source_before"]==owner["source_after"]==expected_sources,"INNER_SOURCE_381_BEFORE_AFTER")
    check(owner["assets_before"]==owner["assets_after"]==profile["assets"] and
          len(owner["assets_before"])==7 and owner["python_before"]==owner["python_after"],
          "ASSETS7_PYTHON_BEFORE_AFTER")
    check(owner["inventory_complete"] is True,"INNER_INVENTORY_COMPLETE")
    before,after=outer["indexed_source_before"],outer["indexed_source_after"]
    check(before==after and before["bound_count"]==381 and before["freeze"]==
          {"bytes":SOURCE_FREEZE[0],"sha256":SOURCE_FREEZE[1]} and
          before["unchanged_from_admitted_v1r1_381"] is True,"ACTIONS_SOURCE_AFTER_BOUND")
    check(before["observed_identity_map_sha256"]==hashlib.sha256(canonical(expected_sources)+b"\\n").hexdigest(),"OUTER_SOURCE_MAP")
    check(outer["source_before"]==outer["source_after"] and outer["source_unchanged"] is True and
          len(outer["source_before"])==12,"SUPPLY_SOURCE_AFTER")
    phase=outer["phases"][-1]
    check(phase["name"]=="model" and phase["completed"] is True and phase["handle_returned"] is True and
          phase["primary_terminal_received"] is True and phase["primary_exit_code"]==0 and
          phase["owned_tree_empty"] is True and phase["terminal_unknown"] is False and
          phase["complete_owned_cost_available"] is True and not phase["errors"] and
          not phase["cleanup_errors"],"OUTER_OWNED_NORMAL_TERMINAL")
    check(len(phase["wait4"])==1 and phase["wait4"][0]["exit_code"]==0 and
          phase["wait4"][0]["origin"]=="normal_poll","OUTER_ONE_NORMAL_WAIT4")
    for record in (phase,owner):
        wait_cpu=sum(x["user_seconds"]+x["system_seconds"] for x in record["wait4"])
        check(wait_cpu==record["raw_wait4_cpu_sum_seconds"]==record["whole_owned_cpu_seconds"],
              "WHOLE_OWNED_CPU_NO_NESTED_ADD")
    check(read(saved.root/"OWNER_RESULT.json",2<<20)==
          read(Path(outer_path).parent/"logs/model.stdout",2<<20),"OWNER_STDOUT_SAME_BYTES")
    check(read(saved.root/"worker.stderr",65536)==b"" and
          read(Path(outer_path).parent/"logs/model.stderr",65536)==b"","MODEL_STDERR_EMPTY")
    brief=document(saved.root/"worker.stdout",65536)
    check(brief["status"]==result["status"] and brief["scientific_gates_passed"] is True,
          "WORKER_STDOUT_SUMMARY")
    scans=outer["disk_scan_accounting"]
    check(scans["calls"]==scans["returned"]==scans["complete_traversals"] and
          scans["failed_calls"]==0 and scans["attempts"]==scans["calls"]+scans["restarts"] and
          scans["recoverable_enoent"]==len(scans["races"])==scans["restarts"]<=32,
          "COMPLETE_SCAN_ACCOUNTING")
    for race in scans["races"]:
        check(race["errno"]==2 and race["stage"] in ("enumerated_child_stat","enumerated_child_scandir") and
              race["diagnostic_complete"] is True and race["traceback_complete"] is True and
              1<=race["attempt"]<4 and isinstance(race["filename"],str),"RACE_RESTART_EVIDENCE")
    REPORT["model_phase"]=phase
    REPORT["inner_owner_cost"]={k:owner[k] for k in ("whole_owned_cpu_seconds","owner_cpu_before_final_serialization",
        "owner_wall_before_final_serialization","raw_wait4_peak_rss_max_kib","wait4")}
    REPORT["disk_scan_accounting"]=scans
    REPORT["source_scope"]={"inner_before_after_381":True,"actions_before_after_381":True,
        "actions12_before_after":True,"assets7_before_after":True,"full_inner_completion":True}
''' + s[z:]
s=s.replace('check(len(requests)==88 and len(responses)==87 and requests[0]["op"]=="open"\n          and all(x["op"]=="probe" for x in requests[1:]),"PARTIAL_RPC_PREFIX")',
'''check(len(requests)==len(responses)==154 and requests[0]["op"]=="open" and
          requests[-1]["op"]=="close" and all(x["op"]=="probe" for x in requests[1:-1]),"COMPLETE_RPC_SEQUENCE")
    check(result["admission"]==responses[0]["result"] and result["close"]==responses[-1]["result"] and
          result["close"]["closed"] is True and result["close"]["artifacts_retained"] is True and
          result["close"]["forward_examples"]==152 and result["close"]["patch_candidates"]==0,
          "OPEN_CLOSE_COMPLETE")''')
a=s.index('    check(len(expected_prefix)==140');z=s.index('    body_pin=',a)
s=s[:a]+'''    check(len(expected_prefix)==140,"FIXED_PRE_RECURSIVE_PREFIX")
    for seq in fixture["recursive"]:
        check(seq["generation_cap"]==len(seq["expected_ids"])==3 and seq["eos_id"]==0,"RECURSIVE_FIXTURE")
        for step in range(3):
            expected_prefix.append((seq["id"]+"_recursive_"+str(step),"field",
                                    seq["initial_ids"]+seq["expected_ids"][:step]))
    check(len(expected_prefix)==152,"FIXED_FULL_PREFIX")
    probe_requests,probe_responses=requests[1:-1],responses[1:-1]
    forwards=[]
    for i,(request,response) in enumerate(zip(probe_requests,probe_responses)):
        label,role,ids=expected_prefix[i]
        inputs=request["params"]["inputs"]
        check(inputs["role"]==role and inputs["input_ids"]==ids,"RETURNED_FIXED_FIXTURE")
        value=response["result"]; computation=value["computation"]
        forwards.append({"label":label,"role":role,"input_ids":ids,"route":computation["selected_route"],
                         "logits":computation["raw_logits"],"hidden":computation["raw_hidden"],
                         "generation_receipt":value["generation_receipt"],"all_76_restored":True})
    check(forwards==result["raw_forward_records"] and len(forwards)==152,"FULL_RESULT_FORWARD_ROSTER")
''' + s[z:]
s=s.replace('zip(forwards,requests[1:len(responses)],responses[1:])','zip(forwards,probe_requests,probe_responses)')
a=s.index('    check(native==49');z=s.index('    teacher=[]',a)
s=s[:a]+'''    check(native==88 and field_count==88 and parent_count==64 and positions==2032 and
          field_positions==1136 and parent_positions==896,"FULL_COUNTS")
    check(result["counts"]=={"field_returned":88,"model_attempted":152,"model_returned":152,
          "native_spawn_attempts":88,"parent_counterfactual_returned":64,"positions_returned":2032},
          "RESULT_COUNTS")
    ledger_names={p.name for p in (saved.artifacts/"indexed12-native-requests").iterdir()}
    check(ledger_names=={"binding.json"}|{f"{i:03d}.{kind}.json" for i in range(1,89)
          for kind in ("pending","done")},"NATIVE_88_COMPLETE_NO_EXTRA")
    pending_files=list((saved.artifacts/"requests").glob("*.pending.json"))
    done_files=list((saved.artifacts/"requests").glob("*.done.json"))
    check(len(pending_files)==len(done_files)==154,"RPC_JOURNAL_COUNTS")
    request_map={x["id"]:(x,y) for x,y in zip(requests,responses)};seen=set()
    for p in pending_files:
        pending=document(p); ident=pending["request"]["id"]
        check(ident not in seen and ident in request_map,"RPC_JOURNAL_ID");seen.add(ident)
        request,response=request_map[ident]
        done=document(p.with_name(p.name.replace(".pending.json",".done.json")))
        check(pending["request"]==request and pending["request_sha256"]==digest(request)==
              done["request_sha256"] and done["response"]==response,"RPC_JOURNAL_MATCH")
    check(seen==set(request_map),"NO_UNANSWERED_REQUESTS")
''' + s[z:]
s=s.replace('fixture["protection"][:37]','fixture["protection"]')
s=s.replace('metric.update(id=item["id"],route=forwards[13+2*i]["route"],\n                      hidden_bytes_equal=a[1]==b[1])','metric.update(id=item["id"],route=forwards[13+2*i]["route"],\n                      hidden_bytes_equal=a[1]==b[1],parent_route=forwards[13+2*i]["route"]==0)')
a=s.index('    REPORT.update(status="verified_partial_saved_records');z=s.index('\ndef main():',a)
s=s[:a]+'''    check(teacher==result["teacher"] and protection==result["protection"],"SAVED_METRICS_EQUAL_INDEPENDENT")
    recursive=[]
    teacher_by_prefix={tuple(x["input_ids"]):x for x in fixture["teacher"]}
    for sequence_index,seq in enumerate(fixture["recursive"]):
        ids=list(seq["initial_ids"]);generated=[];steps=[]
        for step in range(3):
            index=140+sequence_index*3+step
            check(forwards[index]["input_ids"]==ids,"ACTUAL_GREEDY_PREFIX")
            metric=measure_margin(raw_rows[index][0],seq["expected_ids"][step])
            expected=teacher_by_prefix.get(tuple(ids))
            expected_route=None if expected is None else expected["expected_route"]
            metric.update(step=step,input_ids=list(ids),route=forwards[index]["route"],
                          expected_route_if_target_prefix=expected_route,
                          target_prefix_route_matches=expected_route is None or forwards[index]["route"]==expected_route)
            steps.append(metric);generated.append(metric["argmax"]);ids.append(metric["argmax"])
            check((metric["argmax"]==seq["eos_id"])==(step==2),"ACTUAL_EOS_FINAL_ONLY")
        recursive.append({"id":seq["id"],"expected_ids":seq["expected_ids"],"generated_ids":generated,
                          "exact_sequence_including_eos":generated==seq["expected_ids"],
                          "steps":steps,"stopped_on_eos":generated[-1]==seq["eos_id"]})
    check(recursive==result["recursive"],"RECURSIVE_RAW_MEASUREMENTS")
    gates={"all_returned_restore76":all(x["restore76"] for x in REPORT["forwards"]),
        "four_recursive_eos":all(x["exact_sequence_including_eos"] and x["stopped_on_eos"] for x in recursive),
        "positive_full_workload":len(forwards)==152 and positions==2032 and native==88,
        "protect64_argmax":all(x["argmax_equal"] for x in protection),
        "protect64_difference_le_1_over5000":all(x["max_difference_at_most_1_over5000"] for x in protection),
        "protect64_full_parent_bytes":all(x["all_bytes_equal"] and x["hidden_bytes_equal"] for x in protection),
        "protect64_parent_route":all(x["parent_route"] for x in protection),
        "teacher12_margin_ge1":all(x["margin_at_least_one"] and x["route_matches"] for x in teacher)}
    check(gates==result["gates"] and all(gates.values()),"ALL_ORIGINAL_GATES_INDEPENDENT")
    check(result["HIA_registration_build_or_adoption_calls"]==result["new_weight_RNE"]==
          result["new_weight_constructions"]==result["retries"]==0 and result["rpc_attempts"]==154 and
          result["model_trained"] is False and result["fresh_holdout"] is False and
          result["general_knowledge_preservation_claim"] is False,"NO_OVERCLAIMS_OR_EXTRA_WORK")
    historical=[]
    for index,item in enumerate(fixture["teacher"]):
        historical.append({"id":item["id"],"hidden_hash_equal":forwards[index]["hidden"]["sha256"]==item["historical_hidden_sha256"],
                           "logits_hash_equal":forwards[index]["logits"]["sha256"]==item["historical_logits_sha256"]})
    for index,item in enumerate(fixture["protection"]):
        row=forwards[12+2*index]
        historical.append({"id":item["id"],"parent_hidden_hash_equal":row["hidden"]["sha256"]==item["historical_parent_hidden_sha256"],
                           "parent_logits_hash_equal":row["logits"]["sha256"]==item["historical_parent_logits_sha256"]})
    check(historical==result["historical_drift"],"HISTORICAL_DRIFT_NOT_DISCARDED")
    REPORT.update(status="verified_complete_saved_records",counts=result["counts"],teacher=teacher,
        protection=protection,recursive=recursive,historical_drift=historical,gates=gates,
        scientific_completed=True,full_scientific_gates_passed=True,referenced_payloads=saved.refs,
        unanswered_requests=0,scope="Saved complete R2 bytes only; no model/HIA/geometry/RNE rerun. Stored-F32 measurements are post-run analysis, not additional forward calls. Fixed exposed fixtures only, no global preservation claim.")
''' + s[z:]
s=s.replace('choices=("interfaces","partial")','choices=("interfaces","complete")').replace('partial_audit(a.root,a.fixture,a.profile,a.outer)','complete_audit(a.root,a.fixture,a.profile,a.outer)')
# Pin producer fixture field spelling through source text, before any audit execution.
fixture=json.loads(Path('/home/agent/hepta-research-9712401570d1/runtime_pythia_indexed12_provider_v1r1/FIXTURES_V1.json').read_bytes())
assert all(k in fixture['teacher'][0] for k in ['historical_hidden_sha256','historical_logits_sha256'])
assert all(k in fixture['protection'][0] for k in ['historical_parent_hidden_sha256','historical_parent_logits_sha256'])
ast.parse(s)
p=B/'review_saved_complete_r2.py';assert not p.exists();p.write_text(s)
(B/'PARTIAL_R1_TO_COMPLETE_R2_AUDITOR.diff').write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True),fromfile='retained_R1_auditor',tofile='new_R2_complete_auditor')))
print(json.dumps({'path':str(p),'bytes':len(s.encode()),'sha256':hashlib.sha256(s.encode()).hexdigest(),'science_execution':0}))
