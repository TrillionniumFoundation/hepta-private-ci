"""Byte/JSON provenance binding for one new fixed278 eight-field computation."""
import gzip,hashlib,io,json

N=278
B=(11,14,17,20)
LAWS=("learned","independent")
CAUSAL="wsp601614-saved278-local-advantage-20261220-v1"
DOMINANCE="wsp601614-saved278-restoration-dominance8-20261220-v1"
RELU="wsp601614-saved597-residual-relu-capacity-20261221-v1"
CORE_SHA="b98f3c44bbb181f348d9e25e593ad2d160afbfb6a9ccd1af3d6e3c328e4e1314"
PARENT_SHA="e6e85fcf88331ac130ac08ca2cd0afcf1482d8526abd6542664ee71360de7de4"
PLAN_SHA="c6edf7055a137ac07414cd067bcc33c8739d44f76ac4a058d7368f4ea858d43b"

def need(ok,message):
    if not ok:raise ValueError(message)
def pin(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def plain(row):return {k:row[k] for k in ("bytes","sha256")}
def unpack(raw):
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:data=stream.read(2097153)
    need(len(data)<=2097152,"complete bounded original world")
    return json.loads(data)

def stage(raw,prefix,key):
    docs={k:json.loads(raw[prefix+"_"+k]) for k in
          ("result","process","protocol","envelope","claim")}
    result,process,protocol,envelope,claim=(docs[k] for k in
          ("result","process","protocol","envelope","claim"))
    need(result["key"]==protocol["key"]==process["scientific_key"]==
         envelope["scientific_key"]==claim["scientific_key"]==key,"exact upstream identities")
    need(result["passed"] is True and result["science_completed"] is True and
         process["overall_passed"] is True and process["scientific_completed"] is True and
         process["child_launch_attempts"]==1 and process["child_returncode"]==0 and
         process["timeout"] is False and process["unknown_launch_outcome"] is False and
         process["ending_source_readback_passed"] is True and process["errors"]==[],
         "completed original upstream, no unknown promoted")
    need(claim["envelope_sha256"]==pin(raw[prefix+"_envelope"])["sha256"] and
         plain(envelope["protocol"])==pin(raw[prefix+"_protocol"]),
         "complete original claim/envelope/protocol binding")
    outputs={r["relative_path"]:r for r in process["retained_outputs"]}
    need(len(outputs)==len(process["retained_outputs"]) and
         plain(outputs["scientific/RESULT.json"])==pin(raw[prefix+"_result"]),
         "complete original retained-result bytes")
    docs["outputs"]=outputs
    return docs

def bind(config,read):
    expected={prefix+"_"+suffix for prefix in ("causal","dominance","relu")
              for suffix in ("result","process","protocol","envelope","claim")}
    expected.update(("world","core","old_actions","plus_actions","baseline_actions",
                     "relu_actions","relu_parameters","relu_descriptor","relu_operator"))
    expected.update("causal_page_"+law+"_%02d"%page for law in LAWS for page in range(9))
    expected.update("dominance_row_"+law+"_"+str(i) for law in LAWS for i in B)
    need(set(config["inputs"])==expected,"all and only fixed input roles")
    raw={name:read(item) for name,item in config["inputs"].items()}
    ca=stage(raw,"causal",CAUSAL);dom=stage(raw,"dominance",DOMINANCE)
    relu=stage(raw,"relu",RELU)
    need(ca["result"]["ending_full_inputs_and_source_passed"] is True and
         ca["result"]["restored_negative_union"]==list(B) and
         ca["result"]["counts"]["local_residual_rows"]==556 and
         ca["result"]["counts"]["selected_policy_edges"]==306 and
         ca["result"]["counts"]["unchanged_action_zero_checks"]==532,
         "complete original saved residual scope")
    for law in LAWS:
        need(ca["result"]["laws"][law]["negative_advantage_states"]==list(B) and
             ca["result"]["laws"][law]["unchanged_action_nonzero_advantage"]==[],
             "fixed common negative-a set, not reselected")
    for role,member in (("plus_actions","STATE_POLICY_RESTORE_NEGATIVE_UNION.u8"),
                        ("baseline_actions","RESTORED_ORIGINAL_R3_ACTIONS.u8")):
        need(pin(raw[role])==plain(ca["outputs"]["scientific/"+member]),
             "same actual complete causal policy member")
    for role,oldrole in (("world","world"),("core","core"),("old_actions","actions")):
        need(pin(raw[role])==plain(ca["protocol"]["inputs"][oldrole]),
             "same original causal whole input")
    need(pin(raw["core"])["sha256"]==CORE_SHA and
         pin(raw["plus_actions"])=={"bytes":278,"sha256":PLAN_SHA},
         "original core and fixed plan")
    old,plus,baseline=(raw[k] for k in ("old_actions","plus_actions","baseline_actions"))
    need(len(old)==len(plus)==len(baseline)==278 and
         all(a<6 for a in old+plus+baseline),"complete fixed three policy byte arrays")
    for i in range(N):
        need(plus[i]==(baseline[i] if i in B else old[i]) and
             ((old[i],plus[i])==(2,1) if i in B else old[i]==plus[i]),
             "only four existing changes are implemented")
    world=unpack(raw["world"])
    need(set(world)=={"states","masks","public","raw_laws","root"} and
         len(world["states"])==len(world["masks"])==N and world["root"]==0 and
         set(world["raw_laws"])==set(LAWS),"same complete iid00 DAG")
    causal_rows={}
    for law in LAWS:
        page_groups=[x for x in ca["result"]["row_pages"] if x["law"]==law]
        need(len(page_groups)==1 and page_groups[0]["rows"]==N and
             len(page_groups[0]["pages"])==9,"complete saved delta page index")
        rows=[]
        for page,record in enumerate(page_groups[0]["pages"]):
            name="ADV_"+law.upper()+"_ROWS_%02d.jsonl"%page
            role="causal_page_"+law+"_%02d"%page
            need(record["name"]==name and record["closed"] is True and
                 record["fsync_completed"] is True and record["first_state"]==page*32 and
                 pin(raw[role])==plain(record)==plain(ca["outputs"]["scientific/"+name]),
                 "same complete actual causal page")
            need(raw[role].endswith(b"\n"),"complete original JSONL ending")
            page_rows=[json.loads(line) for line in raw[role].splitlines()]
            need(len(page_rows)==record["completed_rows"] and
                 len(page_rows)==min(32,N-page*32),"complete original page extent")
            rows.extend(page_rows)
        need(len(rows)==N,"all278 saved deltas without recomputation")
        for i,row in enumerate(rows):
            need(row["state"]==i and row["tick"]==world["states"][i]["tick"] and
                 row["candidate_action"]==old[i] and row["baseline_action"]==baseline[i] and
                 row["changed"]==(old[i]!=baseline[i]) and
                 type(row["delta"]) is str and type(row["edges"]) is int and
                 0<=row["edges"]<=64,"fixed saved row identity")
        causal_rows[law]=tuple(rows)
    need(dom["result"]["all_inputs_unchanged"] is True and
         dom["result"]["restored_states"]==list(B) and
         dom["result"]["old_candidate_nonregression_sufficient_condition"] is True and
         dom["result"]["counts"]["restoration_rows"]==8 and
         dom["result"]["counts"]["baseline_edge_products"]==8 and
         plain(dom["result"]["common_state_policy_pin"])==pin(plus),
         "completed original eight-row b and same plan")
    for role,domrole in (("world","world"),("core","core"),("old_actions","candidate_actions"),
                        ("plus_actions","planned_actions"),("baseline_actions","baseline_actions"),
                        ("causal_result","prior_result"),("causal_process","prior_process"),
                        ("causal_protocol","prior_protocol"),("causal_envelope","prior_envelope"),
                        ("causal_claim","prior_claim")):
        need(pin(raw[role])==plain(dom["protocol"]["inputs"][domrole]),
             "dominance input binds the same completed causal chain")
    restoration={}
    for law in LAWS:
        need(dom["result"]["laws"][law]["all_b_nonnegative"] is True and
             dom["result"]["laws"][law]["positive_states"]==list(B),"same saved positive b scope")
        restoration[law]={}
        for i in B:
            role="dominance_row_"+law+"_"+str(i)
            name="RESTORATION_B_"+law+"_STATE_"+str(i)+".json"
            need(pin(raw[role])==plain(dom["outputs"]["scientific/"+name])==
                 plain(dom["result"]["artifacts_before_result"][name]),
                 "same original full b row including its edges")
            row=json.loads(raw[role])
            need(row["state"]==i and row["tick"]==world["states"][i]["tick"] and
                 row["old_candidate_action"]==old[i] and row["restored_baseline_action"]==plus[i] and
                 row["delta"]==causal_rows[law][i]["delta"] and row["sign"]==1,
                 "same saved restoration state and original delta text")
            restoration[law][i]=row
    rr=relu["result"];real=rr["scientific_result"]
    need(rr["input_and_source_ending_passed"] is True and rr["denials"]==[] and
         rr["error"] is None and rr["partial_files"]==[] and rr["writer_poisoned"] is False and
         rr["candidate_count"]==1 and real["passed"] is True and real["science_completed"] is True and
         real["policy_checks"]["iid00_exact_saved_restore_policy"] is True and
         real["gate_bad_rows"]==[] and real["paired_bad_rows"]==[],
         "same uniquely completed actual ReLU candidate and original finite rows")
    for role,name in (("relu_actions","CANDIDATE_ACTIONS.u8"),
                      ("relu_parameters","RESIDUAL_PARAMETERS.f64le"),
                      ("relu_descriptor","RESIDUAL_MODEL.json")):
        need(pin(raw[role])==plain(relu["outputs"]["scientific/"+name]),
             "same actual candidate artifact")
    descriptor=json.loads(raw["relu_descriptor"])
    need(descriptor==real["candidate"] and
         plain(descriptor["parameters"])==pin(raw["relu_parameters"]) and
         plain(descriptor["operator_source"])==pin(raw["relu_operator"]) and
         descriptor["parent_checkpoint"]["sha256"]==PARENT_SHA and
         descriptor["runtime_state_ID_dependency"] is False and descriptor["changed_action"]==1,
         "complete fixed actual residual identity")
    need(len(raw["relu_actions"])==597 and raw["relu_actions"][319:]==plus,
         "actual full iid278 candidate actions equal old saved plan")
    for role,relurole in (("world","iid00_world"),("old_actions","iid00_parent_actions"),
                         ("plus_actions","causal_policy_plan"),("causal_result","causal_result")):
        need(pin(raw[role])==plain(relu["protocol"]["inputs"][relurole]),
             "same actual ReLU world/policy/causal source contract")
    need(plain(relu["protocol"]["sources"]["residual_gate_core"])==pin(raw["relu_operator"]),
         "operator source in original frozen ReLU protocol")
    return {"world":world,"old_actions":old,"plus_actions":plus,"baseline_actions":baseline,
            "causal_rows":causal_rows,"restoration":restoration,"core_raw":raw["core"],
            "all_raw":raw,"binding":{"case_id":"exposed128_iid_00","ordinal":49,
            "states":278,"root":0,"laws":list(LAWS),"B":list(B),
            "world":pin(raw["world"]),"old_policy":pin(old),"plus_policy":pin(plus),
            "actual_residual_parameters":pin(raw["relu_parameters"]),
            "actual_residual_descriptor":pin(raw["relu_descriptor"]),
            "original_e6_edges_expected":306,"saved_restoration_edges_expected":8,
            "source_gap":"causal pages contain edge counts only; new selected normalization is counted",
            "old_V_a_b_not_recomputed":True,"new_policy_or_parameter_selection":False}}

