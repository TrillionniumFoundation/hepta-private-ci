"""Pinned byte/provenance binding for the sole Q147 LP; no calls on import."""
import base64
import gzip
import hashlib
import io
import json
import struct
import zipfile

LAWS=("independent","learned")
MODES=("r3","e6","union")
SHARED=("SHARED_H_OLD.f64le","SHARED_H_NEW.f64le","SHARED_NEW_GROUP_IDS.i32le",
        "SHARED_ROW_IDENTITIES.i32le","SHARED_RHS.f64le","SHARED_PARAMETERS.f64le",
        "SHARED_EXACT_CONTRACT.zip","SHARED_R3_MODEL.json.gz")
E6_SHA="e6e85fcf88331ac130ac08ca2cd0afcf1482d8526abd6542664ee71360de7de4"
TARGETS={(66,"exposed128_iid_17",251):(1,4),(75,"exposed128_iid_26",117):(3,5),
         (80,"exposed128_iid_31",20):(2,1),(90,"exposed128_iid_41",8):(1,2),
         (104,"exposed128_iid_55",116):(2,1),(112,"exposed128_iid_63",30):(2,1)}
PARENTS=("cases","locators","r3_parent","r3_entry","r3_result","e6_parent",
         "e6_entry","e6_result","e6_protocol","e6_intent","original_binding","byte_audit")

def need(ok,why):
    if not ok:raise ValueError(why)
def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def identity(x):
    return {k:x[k] for k in ("bytes","sha256")}
def decode(raw):
    return json.loads(raw,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def gzdecode(raw):
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as f:
        b=f.read(1048577)
        need(len(b)<=1048576 and not f.read(1),"bounded complete model JSON")
    return decode(b)
def unzip(raw,maximum_members,maximum_bytes,count):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        info=z.infolist()
        need(0<len(info)<=maximum_members and len({x.filename for x in info})==len(info),
             "bounded unique ZIP members")
        need(sum(x.file_size for x in info)<=maximum_bytes,"bounded complete decompression")
        out={}
        for x in info:
            need(x.file_size<=4*1048576 and not x.is_dir() and not x.filename.startswith("/")
                 and ".." not in x.filename.split("/") and "\\" not in x.filename
                 and not x.flag_bits&1 and x.compress_type in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED),
                 "ordinary original ZIP member")
            b=z.read(x.filename)
            need(len(b)==x.file_size,"whole CRC checked member")
            out[x.filename]=b
            count["input_ZIP_members"]+=1;count["input_ZIP_uncompressed_bytes"]+=len(b)
    return out
def passed_parent(p):
    need(p["scientific_completed"] is True and p["collection_complete"] is True
         and p["child_exit_code"]==0 and p["success"] is True
         and not p["timeout"] and not p["errors"],"original complete parent")
def returned_parent(p):
    need(p["scientific_completed"] is True and p["collection_complete"] is True
         and p["child_returncode"]==0 and p["overall_passed"] is True
         and p["full_scientific_manifest_verified"] is True
         and not p["timeout"] and not p["unknown_launch_outcome"] and not p["errors"],
         "completed retained diagnostic parent")
    return {x["relative_path"]:x for x in p["retained_outputs"]}

def bind(packets,poll,count):
    """Consume root-pinned packets. Full source H files were hashed by the frozen byte preparer.
    This stage verifies its lossless selected fragments, actual producers and saved marks;
    it never claims to re-read absent whole H/forward files or recompute a graph.
    """
    need(set(packets)=={"COMMON_OLD_H.zip","COMMON_REST.zip","SAVED_SUPPORT.zip","ORIGINAL_PROVENANCE.zip"},
         "four fixed private inputs")
    for k in ("input_ZIP_members","input_ZIP_uncompressed_bytes","byteplane_bytes_restored",
              "saved_union_mark_bytes_checked","selected_H_bytes_bound","selected_Q6_bytes_bound"):
        count.setdefault(k,0)
    old=unzip(packets["COMMON_OLD_H.zip"],2,4*1048576,count)
    rest=unzip(packets["COMMON_REST.zip"],8,4*1048576,count)
    support=unzip(packets["SAVED_SUPPORT.zip"],1246,6*1048576,count)
    proof=unzip(packets["ORIGINAL_PROVENANCE.zip"],41,6*1048576,count)
    proof_names={"parents/"+x+".json" for x in PARENTS}
    proof_names|={"rootreach/"+x for x in ("PROCESS_RECEIPT.json","RESULT.json","ENTRY_RESULT.json",
      "OUTPUT_INDEX.json","PROTOCOL_FROZEN.json","METHOD_FROZEN_ZH.md","BYTE_AND_STREAM_REVIEW.json",
      "ACTUAL_LIBRARY_VERIFIED.json")}
    proof_names|={"producer_source/"+x for x in ("reachability_core.py","reach_saved177.py",
      "bind_saved177.py","joint_deploy.py")}
    proof_names|={"constant_gate/"+x for x in ("PROCESS_RECEIPT.json","RESULT.json","OUTPUT_INDEX.json")}
    proof_names|={"e6/"+x for x in ("NUMERIC_PROFILE_BEFORE.json","NUMERIC_PROFILE_AFTER.json",
                                   "INPUT_AND_RUNTIME_QUALIFICATION.json")}
    proof_names|={"common/"+x for x in ("PROCESS_RECEIPT.json","RESULT.json","PROTOCOL_FROZEN.json",
      "ENTRY_RESULT.json","COMMON_COMPILE_RESULT.json","DOWNSTREAM_PRIVATE_INPUT_ACCOUNT.json",
      "ACTUAL_NUMERIC_PROFILE_BEFORE.json","ACTUAL_NUMERIC_PROFILE_AFTER.json","INTENT.json")}
    proof_names|={"E6_CHECKPOINT.json.gz","byte_preparation/SOURCE_INPUTS.json"}
    need(set(proof)==proof_names,"complete original provenance roles; no other data")
    o={k:decode(proof["parents/"+k+".json"]) for k in PARENTS}
    p0,p1=o["r3_parent"],o["e6_parent"]
    passed_parent(p0);passed_parent(p1)
    old_entries=[x for x in p0["retained_outputs"] if x["relative_path"]=="ENTRY_RESULT.json"]
    need(len(old_entries)==1 and identity(old_entries[0])==pin(proof["parents/r3_entry.json"])
         and identity(p0["scientific_result"])==pin(proof["parents/r3_result.json"])
         and identity(p1["entry_result"])==pin(proof["parents/e6_entry.json"])
         and identity(p1["scientific_result"])==pin(proof["parents/e6_result.json"]),
         "original full entry/result parent commitments")
    for name in ("r3_entry","e6_entry"):
        need(o[name]["scientific_completed"] is True and o[name]["entry_exit_code"]==0
             and not o[name]["error"],"original completed entry")
    need(o["r3_result"]["scientific_completed"] is True
         and not o["r3_result"]["runtime_denials_observed"],"original R3 scientific result")
    need(o["e6_result"]["scientific_completed"] is True and o["e6_result"]["finalization_complete"] is True
         and not o["e6_result"]["errors"] and not o["e6_result"]["denied_events"]
         and o["e6_result"]["same_call_H48_observed_without_extra_body"] is True,
         "complete same-call E6 hidden result")
    ep=o["e6_protocol"]
    need(identity(ep["prior177"]["parent"])==pin(proof["parents/r3_parent.json"])
         and identity(ep["prior177"]["result"])==pin(proof["parents/r3_result.json"])
         and identity(ep["binding_pin"])==pin(proof["parents/original_binding.json"])
         and identity(o["e6_intent"]["protocol"])==pin(proof["parents/e6_protocol.json"])
         and o["e6_intent"]["binding"]==ep["binding_pin"],
         "same original R3 baseline and E6 source lineage")
    need(o["cases"]["Fresh6_read"] is False and o["cases"]["source_groups_distinct_law_provenance"] is True
         and o["locators"]["source_groups_distinct_law_provenance"] is True
         and identity(o["original_binding"]["cases_pin"])==pin(proof["parents/cases.json"]),
         "fixed exposure and per-source law parents")
    audit=o["byte_audit"]
    need(audit["status"]=="ALL_REQUIRED_ORIGINAL_BYTES_LOCATED_AND_BOUND"
         and audit["cases"]==177 and audit["states_metadata"]==76984
         and audit["recovered_essential_files"]==1239 and not audit["unresolved_required_byte_sources"],
         "complete original provenance audit")
    cases=o["cases"]["cases"];locators=o["locators"]["rows"]
    need(len(cases)==len(locators)==177 and sum(x["states"] for x in cases)==76984,
         "full original support axis")
    e6_art={x["path"]:x for x in o["e6_result"]["fully_completed_artifacts"]}
    r3_art={x["path"]:x for x in o["r3_result"]["fully_completed_artifacts"]}
    rp=decode(proof["rootreach/PROCESS_RECEIPT.json"]);retained=returned_parent(rp)
    rr=decode(proof["rootreach/RESULT.json"]);re=decode(proof["rootreach/ENTRY_RESULT.json"])
    ri=decode(proof["rootreach/OUTPUT_INDEX.json"]);rprotocol=decode(proof["rootreach/PROTOCOL_FROZEN.json"])
    for n in ("RESULT.json","ENTRY_RESULT.json","OUTPUT_INDEX.json"):
        need(identity(retained["scientific/"+n])==pin(proof["rootreach/"+n]),"complete rootreach output")
    need(rr["scientific_completed"] is True and not rr["errors"] and not rr["denied_events"]
         and re["scientific_completed"] is True and re["entry_exit_code"]==0
         and identity(re["result"])==pin(proof["rootreach/RESULT.json"])
         and not ri["poisoned"] and rr["counts"]["graph_calls"]==177
         and rr["counts"]["states"]==76984 and len(rr["cases"])==177,
         "qualified original boolean traversal")
    for role in PARENTS:
        need(identity(rprotocol["provenance"][role])==pin(proof["parents/"+role+".json"]),
             "rootreach bound to the same original producer: "+role)
    rindex={x["name"]:x for x in ri["files"]}
    sp=decode(proof["constant_gate/PROCESS_RECEIPT.json"]);sr=decode(proof["constant_gate/RESULT.json"])
    srp=returned_parent(sp)
    need(identity(srp["scientific/RESULT.json"])==pin(proof["constant_gate/RESULT.json"])
         and sr["scientific_completed"] is True and sr["constant_gate_passed"] is True
         and not sr["errors"] and not sr["denied_events"]
         and {tuple(x["identity"][:3]):tuple(x["identity"][3:]) for x in sr["rows"]}==TARGETS,
         "unchanged actual six fixed-terminal necessary gate")
    need(pin(proof["E6_CHECKPOINT.json.gz"])=={"bytes":162017,"sha256":E6_SHA},
         "same sole E6 model input")
    e6_model=gzdecode(proof["E6_CHECKPOINT.json.gz"])
    for n in ("NUMERIC_PROFILE_BEFORE.json","NUMERIC_PROFILE_AFTER.json",
              "INPUT_AND_RUNTIME_QUALIFICATION.json"):
        need(identity(e6_art[n])==pin(proof["e6/"+n]),"original numeric source metadata")

    # Lossless original COMMON data; old inner bounds remain only in the old posterior.
    cr=decode(proof["common/RESULT.json"]);ce=decode(proof["common/ENTRY_RESULT.json"])
    cp=decode(proof["common/PROCESS_RECEIPT.json"]);cc=decode(proof["common/COMMON_COMPILE_RESULT.json"])
    cprotocol=decode(proof["common/PROTOCOL_FROZEN.json"])
    need(cr["scientific_completed"] is True and cr["exit_code"]==0
         and cr["status"]=="COMMON_PROBLEM_AND_LOSSLESS_CODEC_VERIFIED"
         and ce["scientific_completed"] is True and ce["exit_code"]==0 and ce["worker_exit_code"]==0
         and identity(ce["worker_result"])==pin(proof["common/RESULT.json"])
         and cp["parent_exit_code"]==cp["child_exit_code"]==0 and not cp["child_timed_out"]
         and cp["scientific_child_launches"]==1 and cp["input_bytes_unchanged_after"] is True,
         "actual retained complete common compilation")
    need(cr["common_report"]==cc and decode(proof["common/INTENT.json"])["protocol_sha256"]
         ==pin(proof["common/PROTOCOL_FROZEN.json"])["sha256"],"common original source contract")
    cm={x["path"]:x for x in cr["retained_outputs"]};em={x["path"]:x for x in ce["shared_files"]}
    data={}
    for packet in (old,rest):
        manifest=decode(packet["CODEC_MANIFEST.json"])
        need(manifest["schema"]=="original-common8-byteplane-v1"
             and set(packet)=={"CODEC_MANIFEST.json"}|{x["member"] for x in manifest["components"].values()},
             "closed common byte codec")
        for name,item in manifest["components"].items():
            poll("common_byte_planes",len(data))
            need(name in SHARED and name not in data,"unique original common file")
            b=packet[item["member"]]
            need(pin(b)==item["encoded"],"complete encoded component")
            if item["codec"]=="byteplanes8-v1":
                need(name.endswith(".f64le") and len(b)%8==0,"whole F64 byte-plane extent")
                n=len(b)//8;out=bytearray(len(b))
                for j in range(8):out[j::8]=b[j*n:(j+1)*n]
                b=bytes(out);count["byteplane_bytes_restored"]+=len(b)
            else:need(item["codec"]=="identity","known byte codec")
            need(pin(b)==item["original"]==identity(cm[name])==identity(em[name]),"all original common bytes")
            data[name]=b
    need(set(data)==set(SHARED) and sum(map(len,data.values()))==6660523,"same complete eight inputs")
    fixed=data["SHARED_PARAMETERS.f64le"]
    pieces={"q0":fixed[:1176],"lower":fixed[1176:2352],"upper":fixed[2352:3528],
            "B49":fixed[3528:3920],"parent196":fixed[3920:5488]}
    for name in ("q0","lower","upper"):need(pin(pieces[name])==identity(cc[name]),"saved fixed component")
    component_names={"old_H49":SHARED[0],"fresh_H49":SHARED[1],"fresh_gids":SHARED[2],
                     "identities":SHARED[3],"rhs":SHARED[4],"fixed_words":SHARED[5]}
    expected={"components":{k:pin(data[v]) for k,v in component_names.items()},
      "fixed_components":{k:pin(v) for k,v in pieces.items()},
      "dense_A_sha256":cc["A"]["sha256"],"dense_rhs_sha256":cc["rhs"]["sha256"],
      "identities_canonical_sha256":cc["identities_sha256"]}
    auth=lambda raw:{"base64":base64.b64encode(raw).decode(),**pin(raw)}
    context={"admitted_common_protocol":auth(proof["common/PROTOCOL_FROZEN.json"]),
             "admitted_common_result":auth(proof["common/RESULT.json"]),"shared_decoder_expected":expected}

    # The complete source support is fixed by saved marks, not by the new objective.
    selection=decode(support["SELECTION.json"])
    need(selection["schema"]=="saved-whole-union-byte-selection-v1"
         and selection["selected_rows"]==1569 and selection["old_complete_states"]==76984
         and selection["old_complete_worlds"]==177 and selection["Fresh6_read"] is False
         and {tuple(x[:3]):tuple(x[3:]) for x in selection["fixed_targets"]}==TARGETS,
         "predetermined union support and target list")
    names={"SELECTION.json"}|{"data/"+x for x in ("H48_SELECTED.f64le","Q6_SELECTED.f64le",
      "AXIS.u32le","MASKS.u8","E6_ACTIONS.u8","R3_ACTIONS.u8")}
    names|={"original/%03d/%s"%(i,n) for i in range(177) for n in
            ("WORLD_IDENTITY.json","MASKS.u8","H48_IDENTITY.json","R3_ACTIONS.u8",
             "E6_ACTIONS.u8","REACH.bin","REACH_SUMMARY.json")}
    need(set(support)==names and len(selection["cases"])==177,"no omitted or extra selected input")
    H=support["data/H48_SELECTED.f64le"];Q=support["data/Q6_SELECTED.f64le"]
    axis=support["data/AXIS.u32le"];mask=support["data/MASKS.u8"]
    actions=support["data/E6_ACTIONS.u8"];old_actions=support["data/R3_ACTIONS.u8"]
    need(len(H)==602496 and len(Q)==75312 and len(axis)==12552
         and len(mask)==len(actions)==len(old_actions)==1569,"whole retained fragments")
    byte_audit=decode(proof["byte_preparation/SOURCE_INPUTS.json"])
    old_pins={(x["bytes"],x["sha256"]) for x in byte_audit["files"]}
    need(byte_audit["H_F64_decodes"]==byte_audit["score_F64_decodes"]
         ==byte_audit["Fraction_parses"]==byte_audit["dot_products"]==byte_audit["graph_traversals"]
         ==byte_audit["solver_calls"]==byte_audit["Actor_calls"]==byte_audit["DP_calls"]==0,
         "frozen input preparation did not perform science")
    descriptors=[];position=0;seen=set();unions=[0,0]
    for ordinal,(case,loc,record,rc) in enumerate(zip(cases,locators,selection["cases"],rr["cases"])):
        poll("selected_saved_support",ordinal);n=case["states"];prefix="cases/%03d_%s"%(ordinal,case["case_id"])
        stem="original/%03d/"%ordinal
        need(record["ordinal"]==loc["ordinal"]==rc["ordinal"]==ordinal
             and record["case_id"]==loc["case_id"]==rc["case_id"]==case["case_id"]
             and record["states"]==loc["states"]==rc["states"]==n
             and record["first_selected_row"]==position,"same original complete state order")
        summary_raw=support[stem+"REACH_SUMMARY.json"];summary=decode(summary_raw);frame=support[stem+"REACH.bin"]
        sn="WORLD_%03d_SUMMARY.json"%ordinal;bn="WORLD_%03d_REACHABILITY.bin"%ordinal
        need(pin(summary_raw)==identity(rc["summary_file"])==identity(rindex[sn])
             ==identity(retained["scientific/"+sn])
             and pin(frame)==identity(summary["streams"])==identity(rindex[bn])
             ==identity(retained["scientific/"+bn]),"saved whole graph result commitments")
        marks={};offset=0
        for li,law in enumerate(LAWS):
            for mi,mode in enumerate(MODES):
                for fi,(field,width,dtype) in enumerate((("reachable_u8",1,"u8"),
                  ("discovery_parent_i32le",4,"<i4"),("discovery_action_u8",1,"u8"))):
                    need(summary["layout"][9*li+3*mi+fi]=={"law":law,"mode":mode,"field":field,
                      "dtype":dtype,"offset":offset,"bytes":width*n,"count":n},"full saved frame layout")
                    if mode=="union" and fi==0:
                        marks[law]=frame[offset:offset+n]
                        need(len(marks[law])==n and set(marks[law])<={0,1} and marks[law][0]==1,
                             "original full union mark bytes")
                        count["saved_union_mark_bytes_checked"]+=n;unions[li]+=sum(marks[law])
                    offset+=width*n
        need(offset==len(frame)==36*n,"complete two-law three-mode frame")
        selected=[i for i in range(n) if marks[LAWS[0]][i] or marks[LAWS[1]][i]]
        need(selected==record["selected_states"] and len(selected)==record["selected_count"],
             "exact source support; no new graph traversal")
        worldid=decode(support[stem+"WORLD_IDENTITY.json"]);whole_masks=support[stem+"MASKS.u8"]
        a0=support[stem+"R3_ACTIONS.u8"];a1=support[stem+"E6_ACTIONS.u8"]
        hidraw=support[stem+"H48_IDENTITY.json"];hid=decode(hidraw)
        need(worldid["ordinal"]==ordinal and worldid["case_id"]==case["case_id"]
             and worldid["states"]==n and worldid["root"]==case["root"]==0
             and worldid["public_id"]==case["public_id"]
             and identity(worldid["original_world"])==identity(case["world"])==identity(record["world_source"])
             and pin(whole_masks)==worldid["masks"]==record["whole_masks_u8"]
             and len(whole_masks)==len(a0)==len(a1)==n
             and pin(a0)==identity(r3_art[prefix+"/reference_r3_ACTIONS.u8"])
             and pin(a1)==identity(e6_art[prefix+"/candidate_ACTIONS.u8"])
             and pin(hidraw)==identity(e6_art[prefix+"/H48_IDENTITY.json"]),
             "same frozen masks and original action/H producers")
        need(hid["case_id"]==case["case_id"] and hid["ordinal"]==ordinal
             and hid["shape"]==[n,48] and hid["states"]==n
             and hid["candidate"]["sha256"]==E6_SHA and hid["same_tanh_return_object"] is True
             and hid["additional_body_or_forward_calls"]==0 and hid["bias_one_appended"] is False
             and identity(hid["world_input"])==identity(case["world"])
             and identity(hid["actions"])==pin(a1)
             and identity(hid["H48"])==identity(record["H_source"])==identity(e6_art[prefix+"/candidate_H48.f64le"])
             and identity(hid["forward50"])==identity(record["forward_source"])
                 ==identity(e6_art[prefix+"/candidate_FORWARD.f64le"]),
             "same-call H and original six-score source identities")
        for x in (hid["H48"],hid["forward50"],case["world"]):
            need((x["bytes"],x["sha256"]) in old_pins,"whole original source hash in frozen byte preparation")
        end=position+len(selected)
        need(pin(H[384*position:384*end])==record["H_fragment"]
             and pin(Q[48*position:48*end])==record["Q6_fragment"],"whole selected raw fragments")
        for i in selected:
            need(struct.unpack_from("<II",axis,position*8)==(ordinal,i)
                 and mask[position]==whole_masks[i] and 0<mask[position]<64
                 and actions[position]==a1[i]<6 and old_actions[position]==a0[i]<6
                 and mask[position]&(1<<a1[i]) and mask[position]&(1<<a0[i]),
                 "complete selected identity/mask/actions")
            key=(ordinal,case["case_id"],i)
            if key in TARGETS:
                need((a1[i],a0[i])==TARGETS[key],"same fixed restoration target");seen.add(key)
            descriptors.append((ordinal,case["case_id"],i,mask[position],a1[i]))
            position+=1
    need(position==1569 and seen==set(TARGETS) and unions==[1569,1569],"all fixed support")
    count["selected_H_bytes_bound"]=len(H);count["selected_Q6_bytes_bound"]=len(Q)
    report={"complete_original_worlds":177,"original_states":76984,"selected_states":1569,
      "target_changes":6,"retained_E6_actions":1563,"B49_is_original_F64_not_F32":True,
      "saved_H_same_call_E6":True,"new_H_or_forward_or_graph_or_DP_calls":0,
      "byte_preparation_provenance_is_explicit_not_recomputed_whole_H":True,
      "COMMON_historical_python_denial_attempts":cr["Python_denial_attempts"],
      "COMMON_historical_denial_not_new_runtime_qualification":True,
      "old_46686_not_in_new_LP":True,"Fresh6_read":False,
      "E6_checkpoint":pin(proof["E6_CHECKPOINT.json.gz"]),
      "same_prior_R3_and_per_source_group_laws":True}
    return {"shared":data,"common_context":context,"e6_model":e6_model,
            "H48":H,"Q6":Q,"descriptors":tuple(descriptors),"report":report}
