"""31 passive original BP4 captures and versioned2272 inputs; no optimizer or DP."""
from pathlib import Path
import gzip,io,json,os,resource,sys,time,traceback
import capture_hidden as prior
need=prior.need;sha=prior.sha;canonical=prior.canonical;stable_read=prior.stable_read;eq=prior.eq
COUNTS=prior.COUNTS
COUNTS.update({k:0 for k in (
 "external_input_reads","old2241_rows_reused","old_root_H_rows_reused",
 "old_root_saved_output_field_bitchecks","old_root_saved_action_checks",
 "new_selector_row_identity_checks","old_row_metadata_checks","root_labels_replaced",
 "root_metadata_source_policy_replaced","old_nonlabel_array_prefix_word_checks",
 "prior_proposal_policy_bytes_hash_verified","saved_witness_row_identity_checks",
 "new_rows_disjointness_checks","original_root_capture_file_reads",
 "all_required_actions_different_from_BP4","new_input_arrays_created","saved_score_argmax_rows")})
OUTPUTS=[]

def save_blob(name,raw):
    rel=Path(name);need(not rel.is_absolute() and ".." not in rel.parts,"contained output")
    need(len(raw)<=2097152 and sum(x["bytes"] for x in OUTPUTS)+len(raw)<=8388608,"frozen output caps")
    path=OUT/rel;path.parent.mkdir(parents=True,exist_ok=True);temp=path.with_name(path.name+".partial")
    with temp.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    os.link(temp,path);temp.unlink();fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    pin={"path":name,"bytes":len(raw),"sha256":sha(raw)};OUTPUTS.append(pin);return pin
def save(name,x):return save_blob(name,canonical(x)+b"\n")
def save_npz(name,**arrays):
    stream=io.BytesIO();np.savez_compressed(stream,**arrays);return save_blob(name,stream.getvalue())
def words(a,b):
    return a.shape==b.shape and a.dtype==b.dtype and a.tobytes(order="C")==b.tobytes(order="C")
def ident(pin):return {k:pin[k] for k in ("bytes","sha256")}
def matches(pin,raw):return (pin["bytes"],pin["sha256"])==(len(raw),sha(raw))

def load_inputs(p,payload):
    for pin in p["source_files"]:
        stable_read(payload/"source"/pin["path"],pin,"frozen source");COUNTS["source_reads"]+=1
    docs={role:stable_read(payload/pin["path"],pin,"declaration "+role) for role,pin in p["declarations"].items()}
    raw={}
    for role,pin in p["external_inputs"].items():
        raw[role]=stable_read(pin["path"],pin,"external "+role);COUNTS["external_input_reads"]+=1
    binary={"old_combined"}|{prefix+tag for prefix in ("root_capture_","policy_","witness_") for tag in p["world_order"]}
    obj={role:json.loads(b) for role,b in raw.items() if role not in binary}
    plan=json.loads(docs["merge_plan"])
    need(plan["world_order"]==p["world_order"]==["iid_43","iid_49","ood_51"],"exact preselected worlds")
    need(plan["combined_rows"]==2272 and plan["new_H_rows"]==31 and plan["old_rows_reused"]==2241,"same scope")
    cr,cf,ce=obj["old_capture_result"],obj["old_capture_freeze"],obj["old_capture_receipt"]
    need(cr["status"]=="COMPLETE_ORIGINAL_PROFILE_CAPTURE_AND_ALIAS_DIAGNOSTIC"
         and cr["all_original_BP4_output_words_equal"] is True and cr["exact_original_numeric_profile_pass"] is True,
         "previous complete original-profile capture")
    need(cr["protocol_sha256"]==cf["protocol_sha256"]==ce["protocol_sha256"]
         ==sha(raw["old_capture_protocol"])==p["original_capture_protocol_sha256"],"original capture identity")
    need(ce["exit_code"]==0 and ce["result_sha256"]==sha(raw["old_capture_result"]),"original capture terminal")
    for field,role in (("combined2241_inputs","old_combined"),("row_identities","old_row_identities"),("capture_freeze","old_capture_freeze")):
        need(matches(cr[field],raw[role]),"original output pin "+role)
    need(ident(cr["combined2241_inputs"])==ident(plan["old_combined2241"]),"plan binds original NPZ")
    vr,vf,ve=obj["proposal_result"],obj["proposal_freeze"],obj["proposal_receipt"]
    need(vr["status"]=="COMPLETE_FORCED_WAIT_BOOLEAN_DIAGNOSTIC" and vr["records"]==vf["records"],"complete prior proposals")
    need(vr["protocol_sha256"]==vf["protocol_sha256"]==ve["protocol_sha256"]
         ==sha(raw["proposal_protocol"])==p["proposal_protocol_sha256"],"same prior proposal identity")
    need(ve["returncode"]==0 and ve["worker_entry_called"] is True and ve["exception"] is None,
         "prior actual terminal; this receipt schema has no result SHA field")
    need(matches(vr["proposal_freeze"],raw["proposal_freeze"])
         and plan["proposal_freeze_sha256"]==sha(raw["proposal_freeze"]),"prior fixed policies")
    vpins={x["path"]:x for x in obj["proposal_output_manifest"]["files"]}
    need(len(vpins)==len(obj["proposal_output_manifest"]["files"])==13,"all prior13 outputs")
    for name,role in (("RESULT.json","proposal_result"),("ALL_PROPOSALS_FROZEN.json","proposal_freeze")):
        need(matches(vpins[name],raw[role]),"prior manifest "+name)
    vs={x["path"]:x for x in obj["proposal_source_manifest"]["files"]}
    need(matches(vs["PROTOCOL_FROZEN.json"],raw["proposal_protocol"]),"prior source manifest identity")
    need(obj["proposal_protocol"]["world_order"]==p["world_order"],"same fixed forced roots")
    selector=obj["selector"]
    need(selector["concatenated_world_order_uint8_policy_sha256"]==p["original_target_policy_sha256"]
         ==plan["prior_policy_specification_sha256"]==vf["other286_world_targets_unchanged_by_reference"],
         "complete predecessor target policy binding")
    need(sha(raw["selector"])==cf["selector_sha256"]==plan["prior_selector_sha256"],"original selector")
    need(cf["BP4_sha256"]==p["BP4_sha256"] and cf["all_original_BP4_output_words_equal"]
         and cf["exact_original_numeric_profile_pass"],"same BP4 original H qualification")
    need(obj["old_row_identities"]["domain_codes"]=={"0":"design161","1":"fresh128"},"original domain meaning")
    cw={w["world"]:w for w in cf["worlds"]};pw={w["world"]:w for w in vf["records"]}
    need(len(cw)==128 and set(pw)==set(p["world_order"]),"complete prior world maps")
    for tag in p["world_order"]:
        for field,role in (("policy_file","policy_"+tag),("Boolean_witness_file","witness_"+tag)):
            need(matches(pw[tag][field],raw[role]) and pw[tag][field]==vpins[pw[tag][field]["path"]],"prior policy/witness "+tag)
        need(matches(cw[tag]["capture"],raw["root_capture_"+tag]) and cw[tag]["rows"]==1
             and cw[tag]["source_policy"]=="SQ" and cw[tag]["all_original_BP4_output_words_equal"],"same old root capture")
        COUNTS["prior_proposal_policy_bytes_hash_verified"]+=len(raw["policy_"+tag])
    return plan,raw,obj

def load_old(raw,refs,selector,net):
    specs={"hidden49":((2241,49),"<f8"),"BP4_q":((2241,6),"<f8"),"masks":((2241,6),"|b1"),
      "desired_actions":((2241,),"|u1"),"world_indices":((2241,),"<i4"),"local_states":((2241,),"<i4"),
      "global_ids":((2241,),"<i8"),"domain":((2241,),"|u1"),"reference_head":((4,49),"<f8"),
      "old1387_target_position":((),"<i8")}
    with np.load(io.BytesIO(raw),allow_pickle=False) as z:
        need(set(z.files)==set(specs) and len(z.files)==len(specs),"original complete10 roles");old={k:z[k] for k in specs}
    need(all(old[k].shape==shape and old[k].dtype==np.dtype(dt) for k,(shape,dt) in specs.items()),"same typed original2241")
    head=np.c_[np.asarray(net["w2"],np.float64),np.asarray(net["b2"],np.float64)]
    need(eq(head,old["reference_head"]),"same original full BP4 head")
    need(old["domain"].tolist()==[0]*1387+[1]*854 and len(refs)==2241,"ordered original domains")
    keys=[tuple(map(int,x)) for x in zip(old["domain"],old["world_indices"],old["local_states"])]
    need(len(set(keys))==2241,"unique original domain/world/state")
    need(np.isfinite(old["hidden49"]).all() and np.all(np.abs(old["hidden49"])<=1)
         and np.all(old["hidden49"][:,48].view(np.uint64)==0x3ff0000000000000),"finite original H/bias")
    need(np.isfinite(old["BP4_q"]).all() and np.all(old["desired_actions"]<6)
         and all(old["masks"][i,int(a)] for i,a in enumerate(old["desired_actions"])),"original finite legal labels")
    expected=[{"domain":"design161","world_index":int(old["world_indices"][i]),
               "state":int(old["local_states"][i]),"global_state":int(old["global_ids"][i])} for i in range(1387)]
    offsets={};offset=0
    need(len(selector["worlds"])==len(set(selector["world_order"]))==128,"all128 original world identities")
    for wi,item in enumerate(selector["worlds"]):
        tag=item["world"];need(tag==selector["world_order"][wi],"original world order");offsets[tag]=offset
        for row in item["required_rows"]:
            i=len(expected);s=row["state"]
            need(keys[i]==(1,wi,s) and int(old["global_ids"][i])==offset+s
                 and int(old["desired_actions"][i])==row["action"],"original fresh numeric identities")
            need(sum(1<<a for a,b in enumerate(old["masks"][i]) if b)==row["legal_mask"],"original masks")
            expected.append({"domain":"fresh128","world":tag,"world_index":wi,"state":s,
                             "global_state":offset+s,"source_policy":item["source_policy"]})
        offset+=item["states"]
    need(offset==56392 and expected==refs,"all original four/six-key provenance fields")
    COUNTS["old_row_metadata_checks"]=2241;COUNTS["old2241_rows_reused"]=2241;COUNTS["old_H_rows_reused"]=2241
    return old,keys,offsets

def validate_worlds(p,plan,raw,obj,old,keys,offsets,reader):
    selectors={w["world"]:w for w in obj["selector"]["worlds"]}
    prepared=[];all_new=[];old_positions=[]
    for item in plan["worlds"]:
        tag=item["world"];wi=item["world_index"];selection=selectors[tag]
        rec=next(x for x in obj["proposal_freeze"]["records"] if x["world"]==tag)
        need(selection["source_policy"]=="SQ" and selection["root"]==0
             and selection["union_closure"]==selection["separate_fixed_law_closures"]["independent"]
             ==selection["separate_fixed_law_closures"]["learned"]==[0],"old closure only root")
        need(selection["world_archive"]==item["original_world_archive"]
             and selection["original_INPUTS"]==item["original_INPUTS"]
             and selection["original_FULL_FORWARD"]==item["original_FULL_FORWARD"],"three original baselines")
        ap=selection["world_archive"];need(reader.pins[ap["path"]]==ap,"original world master membership")
        world,arrays=prior.world_arrays(reader.raw(ap["path"]),selection)
        policy=raw["policy_"+tag];witness=json.loads(gzip.decompress(raw["witness_"+tag]))
        need(len(policy)==item["states"]==selection["states"] and policy[0]==1,"fixed whole policy")
        need(rec["root_viable"] is True and rec["root_forced_action"]==1
             and rec["union_closure"]==item["new_union_closure"]
             and rec["separate_fixed_law_closures"]==item["new_separate_fixed_law_closures"],"previous viable closed proposal")
        need(rec["existing_qualified_H_states"]==witness["existing_qualified_H_states"]==[0],"only root H existed")
        for name in ("world","root_viable","root_forced_action","policy_file","required_H_rows",
                     "union_closure","separate_fixed_law_closures"):
            need(witness[name]==rec[name],"prior witness/proposal "+name)
        need(witness["world"]==tag and witness["root"]==0 and witness["new_value_DP"]==0,"prior witness identity")
        need([r["state"] for r in item["new_H_rows"]]==[r["state"] for r in rec["required_H_rows"]],"exact31 selected states")
        pos=item["old_combined_root_row"];old_positions.append(pos)
        need([i for i,k in enumerate(keys) if k[:2]==(1,wi)]==[pos] and keys[pos]==(1,wi,0),"actual old overlap exactly root")
        need(old["desired_actions"][pos]==item["old_root_target"]==5 and item["new_root_target"]==1,"three root5-to1 replacements")
        need(sha(old["hidden49"][pos].tobytes())==item["old_root_H49_word_sha256"]
             and sha(old["BP4_q"][pos].tobytes())==item["old_root_q_word_sha256"],"original root words")
        specs={"hidden49":((1,49),"<f8"),"BP4_q":((1,6),"<f8"),"mass":((1,33),"<f8"),
          "bank":((1,9),"<f8"),"belief":((1,),"<f8"),"logit":((1,),"<f8"),
          "local_states":((1,),"<i4"),"desired_actions":((1,),"|u1"),"masks":((1,6),"|b1"),"BP4_actions":((1,),"|u1")}
        with np.load(io.BytesIO(raw["root_capture_"+tag]),allow_pickle=False) as z:
            need(set(z.files)==set(specs) and len(z.files)==len(specs),"old root capture roles");cap={k:z[k] for k in specs}
        need(all(cap[k].shape==shape and cap[k].dtype==np.dtype(dt) for k,(shape,dt) in specs.items()),"root capture formats")
        need(int(cap["local_states"][0])==0 and int(cap["desired_actions"][0])==5
             and eq(cap["hidden49"][0],old["hidden49"][pos])
             and eq(cap["BP4_q"][0],old["BP4_q"][pos]) and words(cap["masks"][0],old["masks"][pos]),"root H/q/mask reuse")
        for a,b in (("BP4_q","matched_bp4_f32__q"),("belief","matched_bp4_f32__belief"),
                    ("logit","matched_bp4_f32__logit"),("mass","common_mass"),("bank","common_bank")):
            need(eq(cap[a][0],arrays[b][0]),"saved root five-field word check "+a)
            COUNTS["old_root_saved_output_field_bitchecks"]+=1
        need(int(cap["BP4_actions"][0])==int(arrays["matched_bp4_f32__actions"][0])==1,"saved root BP4 WAIT")
        COUNTS["old_root_saved_action_checks"]+=1;COUNTS["old_root_H_rows_reused"]+=1
        COUNTS["original_root_capture_file_reads"]+=1
        saved={r["state"]:r for r in witness["saved_envelope_witnesses"]}
        need(len(saved)==len(witness["saved_envelope_witnesses"]) and sorted(saved)==item["new_union_closure"],"saved closure witnesses")
        for s in item["new_union_closure"]:
            a=policy[s];mask=arrays["legal_masks"][s]
            need(a<6 and mask[a] and witness["K_full"][s] is True
                 and witness["eligible_masks_full"][s]&(1<<a),"saved viable legal action")
            need(saved[s]["action"]==a and set(saved[s]["saved_advantages"])=={"independent","learned"},"two original law witnesses")
            for value in saved[s]["saved_advantages"].values():
                need(int(value["denominator"])>0 and int(value["numerator"])>=0,"saved nonnegative advantage")
            COUNTS["saved_witness_row_identity_checks"]+=1
        for row in item["new_H_rows"]:
            s=row["state"];a=row["action"];key=(1,wi,s)
            need(key not in keys and key not in all_new and row["domain"]==1 and row["world"]==tag
                 and row["world_index"]==wi and row["global_state"]==offsets[tag]+s,"new row disjoint provenance")
            need(row["combined_row"]==2241+len(all_new) and row["source_policy"]=="FORCED_WAIT_V3","frozen appended order")
            need(world["states"][s]["tick"]==row["tick"] and a==policy[s] and arrays["legal_masks"][s,a],"saved state/tick/action/mask")
            all_new.append(key);COUNTS["new_rows_disjointness_checks"]+=1
        prepared.append((item,world,arrays,policy))
    need(len(all_new)==31 and old_positions==plan["replacement_combined_positions"]==[1847,1948,2202],"same31 new + three old roots")
    return prepared

def merge_alias(old,new,old_refs,plan,refs):
    joined={k:np.concatenate((old[k],new[k]),axis=0) for k in
        ("hidden49","BP4_q","masks","desired_actions","world_indices","local_states","global_ids","domain")}
    joined["reference_head"]=old["reference_head"].copy()
    joined["old1387_target_position"]=old["old1387_target_position"].copy()
    positions=plan["replacement_combined_positions"];joined["desired_actions"][positions]=1
    for k in old:
        if k=="desired_actions":continue
        actual=joined[k][:2241] if k not in ("reference_head","old1387_target_position") else joined[k]
        need(words(actual,old[k]),"unchanged original nonlabel prefix "+k);COUNTS["old_nonlabel_array_prefix_word_checks"]+=1
    need(np.flatnonzero(joined["desired_actions"][:2241]!=old["desired_actions"]).tolist()==positions,"exactly three original label changes")
    need(sha(joined["desired_actions"][:2241].tobytes())==plan["replacement_old_prefix_label_sha256"],"predeclared new prefix labels")
    merged_refs=json.loads(json.dumps(old_refs))
    for i in positions:
        need(merged_refs[i]["source_policy"]=="SQ","old root provenance");merged_refs[i]["source_policy"]="FORCED_WAIT_V3"
    merged_refs+=refs
    COUNTS["root_labels_replaced"]=3;COUNTS["root_metadata_source_policy_replaced"]=3
    need(joined["hidden49"].shape==(2272,49) and len(merged_refs)==2272,"2272 complete rows")
    need(len(set(zip(joined["domain"].tolist(),joined["world_indices"].tolist(),joined["local_states"].tolist())))==2272,"unique merged coordinates")
    arrays_pin=save_npz("COMBINED2272_PROTECTED_INPUTS.private.npz",**joined)
    refs_pin=save("COMBINED2272_ROW_IDENTITIES.json",{"domain_codes":{"0":"design161","1":"fresh128"},"rows":merged_refs})
    COUNTS["new_input_arrays_created"]+=1
    frozen=save("MERGED_INPUTS_FROZEN.json",{"schema":"hepta.closed2272-input-version.v1",
      "protocol_sha256":PROTOCOL_SHA,"predecessor2241":plan["old_combined2241"],
      "original2241_infeasibility_theorem_unchanged":True,"new31_capture_freeze_sha256":CAPTURE_SHA,
      "combined":arrays_pin,"row_identities":refs_pin,"replacement_rows":positions,
      "old_nonlabel_array_prefix_exact":True,"old_row_order_unchanged":True,
      "source_policy_metadata_changed_only_at_old_root_rows":positions,"appended_rows":31,
      "old_H_rows_reused":2241,"worlds":plan["worlds"],
      "other286_world_targets_unchanged_by_original_reference":True,"counts_before_alias":COUNTS.copy(),
      "new_weight_candidate":False})
    # All actual H/target bytes are frozen before this necessary-only analysis.
    groups={};minimum=0
    for i in range(2272):
        h=joined["hidden49"][i];q=joined["BP4_q"][i];mask=joined["masks"][i]
        need(np.isfinite(h).all() and np.all(np.abs(h)<=1) and h[48].view(np.uint64)==0x3ff0000000000000,"finite original H/bias")
        need(np.isfinite(q).all() and np.all(np.abs(q[[0,4,5]])<=1) and q[0]==0,"fixed terminal scores")
        need(mask[int(joined["desired_actions"][i])],"legal required action")
        groups.setdefault(h.tobytes()+mask.tobytes()+q[[0,4,5]].tobytes(),[]).append(i)
        for word in h.view(np.uint64).tolist():
            if word&0x7fffffffffffffff:
                e=(word>>52)&2047;minimum=min(minimum,-1074 if e==0 else e-1075)
    duplicate=[];conflict=[]
    for key,rows in groups.items():
        if len(rows)<2:continue
        actions=sorted({int(joined["desired_actions"][i]) for i in rows})
        record={"exact_key_sha256":sha(key),"actions":actions,
                "rows":[dict(merged_refs[i],combined_row=i,desired_action=int(joined["desired_actions"][i])) for i in rows]}
        duplicate.append(record)
        if len(actions)>1:conflict.append(record)
    COUNTS["combined_alias_rows"]=2272;COUNTS["exact_alias_groups"]=len(groups)
    COUNTS["exact_alias_duplicate_groups"]=len(duplicate);COUNTS["exact_alias_conflict_groups"]=len(conflict)
    alias=save("EXACT_ALIAS_DIAGNOSIS.json",{"schema":"hepta.closed2272-exact-input-alias.v1",
      "combined_npz_sha256":arrays_pin["sha256"],"rows":2272,"unique_keys":len(groups),"duplicate_groups":duplicate,
      "conflict_groups":conflict,"no_exact_alias_conflict":not conflict,"minimum_nonzero_H_raw_dyadic_power":minimum,
      "shared_Q147_feasibility_or_optimality_proved":False,
      "scope":"Exact H49/mask/fixed-terminal necessary obstruction only; no optimizer or root-value impossibility claim."})
    old_act=np.where(old["masks"],old["BP4_q"],-np.inf).argmax(axis=1)
    COUNTS["saved_score_argmax_rows"]=2241
    COUNTS["all_required_actions_different_from_BP4"]=int(np.count_nonzero(joined["desired_actions"][:2241]!=old_act))+int(np.count_nonzero(new["desired_actions"]!=new["BP4_actions"]))
    return arrays_pin,refs_pin,frozen,alias,not conflict

def execute(p,payload):
    global np,CAPTURE_SHA
    plan,raw,obj=load_inputs(p,payload)
    import numpy as imported_np
    import scipy
    from scipy.linalg import expm  # Load the original SciPy BLAS image; never call expm.
    np=imported_np;prior.np=np
    from numeric_profile import RoundingGuard,observe
    from actor_capture import actor_factory
    from f32_codec import decode_f32
    for name in ("capture_hidden","numeric_profile","actor_capture","f32_codec","original","common","limits"):
        need(name in sys.modules and Path(sys.modules[name].__file__).resolve()==(payload/"source"/(name+".py")).resolve(),
             "frozen imported helper origin "+name)
    tensor_pin=next(x for x in p["source_files"] if x["path"]=="tensor_io_source.py")
    need(matches(tensor_pin,sys.modules["f32_codec"].raw),"codec AST uses exact pinned tensor source")
    guard=RoundingGuard();profile=observe(np,scipy,guard)
    need(canonical(profile)==canonical(obj["original_numeric_profile"]),"exact original Actor numerical profile")
    save("NUMERIC_PROFILE_BEFORE_CAPTURE.json",profile)
    master=obj["original_master"];pins={x["path"]:x for x in master["files"]}
    need(len(pins)==len(master["files"])==353 and master["protocol_sha256"]==p["original_fresh_protocol_sha256"],
         "original complete353 master identity")
    reader=prior.Reader(p["original_fresh_root"],pins)
    for role,pin in p["original_files"].items():
        need(pins[pin["path"]]==pin,"original source/model master membership "+role)
    need(reader.raw("NUMERIC_PROFILE_FROZEN.json")==raw["original_numeric_profile"],"same original numeric bytes")
    bp4=reader.raw(p["original_files"]["BP4"]["path"]);need(sha(bp4)==p["BP4_sha256"],"same full BP4")
    net=decode_f32(bp4);model=reader.obj(p["original_files"]["parent_template"]["path"])
    need(model["schema"]=="joint-policy-v1" and model["family"]=="renewal" and model["head_dimensions"]==[85,48,4]
         and model["public_dimensions"]==43 and model["n_grid"]==31,"same exact analytic Actor family")
    physical=sha(canonical({k:v for k,v in model.items() if k!="network"}))
    need(physical==p["physical_template_identity"],"same analytic physical template");model["network"]=net
    old_refs=obj["old_row_identities"]["rows"]
    old,keys,offsets=load_old(raw["old_combined"],old_refs,obj["selector"],net)
    prepared=validate_worlds(p,plan,raw,obj,old,keys,offsets,reader)
    save("CAPTURE_SELECTOR_FROZEN.json",{"merge_plan_sha256":p["declarations"]["merge_plan"]["sha256"],
      "worlds":plan["worlds"],"new_Actor_budget":31,"counts_before_first_new_Actor":COUNTS.copy(),
      "old_roots_have_no_new_forward":True,"original2241_infeasibility_theorem_unchanged":True})
    Actor,observer,ast_sha=actor_factory(reader,need,sha)
    need(ast_sha==p["original_Actor_AST_sha256"],"unchanged original Actor AST")
    actor=Actor(model);expected_net={k:np.asarray(v,np.float64) for k,v in net.items()}
    need(all(eq(actor.network[k],v) for k,v in expected_net.items()),"exact original lifted F32 network")
    merged={k:[] for k in ("hidden49","BP4_q","masks","desired_actions","world_indices","local_states","global_ids","domain","BP4_actions")}
    refs=[];reports=[]
    for item,world,arrays,policy in prepared:
        tag=item["world"]
        local={k:[] for k in ("hidden49","BP4_q","mass","bank","belief","logit","local_states","desired_actions","masks","BP4_actions")}
        for row in item["new_H_rows"]:
            need(time.monotonic()-START<60,"shared capture wall60")
            s=row["state"];mask=arrays["legal_masks"][s];target=row["action"]
            need(COUNTS["new_Actor_calls_started"]<31,"one actual forward per selected new state")
            observer.last_tanh=None;before=observer.tanh_calls;guard.check();COUNTS["new_Actor_calls_started"]+=1
            pred=actor.predict(world["public"],world["states"][s])
            COUNTS["new_Actor_calls_completed"]+=1;guard.check()
            h0=observer.last_tanh;observed=observer.tanh_calls-before;COUNTS["head_tanh_calls_observed"]+=observed
            need(observed==1 and isinstance(h0,np.ndarray) and h0.shape==(48,) and h0.dtype==np.float64,
                 "one passive original tanh; no second head/representation")
            COUNTS["new_head_forward_completed"]+=1
            need(np.isfinite(h0).all() and np.all(np.abs(h0)<=1),"actual finite H48")
            expected={"q":arrays["matched_bp4_f32__q"][s],"belief":arrays["matched_bp4_f32__belief"][s],
              "logit":arrays["matched_bp4_f32__logit"][s],"mass":arrays["common_mass"][s],"bank":arrays["common_bank"][s]}
            actual={k:np.asarray(pred[k],np.float64) for k in expected}
            for field,value in expected.items():
                if not eq(actual[field],value):
                    save("MISMATCH.json",{"world":tag,"state":s,"field":field,
                      "actual_hex":[float(x).hex() for x in actual[field].reshape(-1)],
                      "saved_hex":[float(x).hex() for x in np.asarray(value).reshape(-1)],"counts":COUNTS.copy()})
                    raise ValueError("original BP4 word mismatch; no tolerance or substitute capture")
                COUNTS["saved_output_field_bitchecks"]+=1
            need(all(np.isfinite(x).all() for x in actual.values()),"finite original output domain")
            old_action=int(np.where(mask,actual["q"],-np.inf).argmax())
            need(old_action==int(arrays["matched_bp4_f32__actions"][s]),"same original first-legal BP4 action")
            COUNTS["saved_BP4_action_checks"]+=1;COUNTS["new_required_action_changes_from_BP4"]+=old_action!=target
            h=np.concatenate((h0,np.array([1.],np.float64)))
            values={"hidden49":h,"BP4_q":actual["q"],"mass":actual["mass"],"bank":actual["bank"],
              "belief":float(actual["belief"]),"logit":float(actual["logit"]),"local_states":s,
              "desired_actions":target,"masks":mask.copy(),"BP4_actions":old_action}
            for k in local:local[k].append(values[k])
            extra={"world_indices":row["world_index"],"global_ids":row["global_state"],"domain":1}
            for k in merged:merged[k].append(extra[k] if k in extra else values[k])
            refs.append({"domain":"fresh128","world":tag,"world_index":row["world_index"],"state":s,
                         "global_state":row["global_state"],"source_policy":"FORCED_WAIT_V3"})
            COUNTS["new_selector_row_identity_checks"]+=1;COUNTS["hidden_rows_captured"]+=1
        dt={k:np.float64 for k in ("hidden49","BP4_q","mass","bank","belief","logit")}
        dt.update(local_states=np.int32,desired_actions=np.uint8,masks=bool,BP4_actions=np.uint8)
        pin=save_npz("worlds/"+tag+".CAPTURE31.private.npz",**{k:np.asarray(v,dt[k]) for k,v in local.items()})
        reports.append({"world":tag,"new_rows":len(item["new_H_rows"]),"old_root_H_reused":1,"capture":pin,
                        "all_five_original_BP4_output_fields_bit_equal":True})
        COUNTS["worlds_completed"]+=1;save("progress/"+tag+".json",{"world":tag,"counts":COUNTS.copy()})
    need(COUNTS["new_Actor_calls_started"]==COUNTS["new_Actor_calls_completed"]==COUNTS["head_tanh_calls_observed"]
         ==COUNTS["hidden_rows_captured"]==COUNTS["new_head_forward_completed"]==31,"exactly31 actual forwards")
    need(COUNTS["saved_output_field_bitchecks"]==155 and COUNTS["saved_BP4_action_checks"]==31
         and COUNTS["old_root_H_rows_reused"]==3,"all new words checked and three old H reused")
    need(all(eq(actor.network[k],v) for k,v in expected_net.items())
         and sha(canonical({k:v for k,v in model.items() if k!="network"}))==physical,"unchanged network and physical model")
    guard.check();after=observe(np,scipy,guard);need(canonical(after)==canonical(profile),"original numeric profile unchanged")
    save("NUMERIC_PROFILE_AFTER_CAPTURE.json",after)
    dt={"hidden49":np.float64,"BP4_q":np.float64,"masks":bool,"desired_actions":np.uint8,"world_indices":np.int32,
        "local_states":np.int32,"global_ids":np.int64,"domain":np.uint8,"BP4_actions":np.uint8}
    new={k:np.asarray(v,dt[k]) for k,v in merged.items()}
    fresh=save_npz("FRESH31_CAPTURE_INPUTS.private.npz",**new);COUNTS["new_input_arrays_created"]+=1
    capture=save("H31_CAPTURE_FROZEN.json",{"schema":"hepta.forcedwait31-original-BP4-capture.v1",
      "protocol_sha256":PROTOCOL_SHA,"BP4_sha256":sha(bp4),"original_Actor_AST_sha256":ast_sha,
      "physical_template_identity":physical,"fresh_inputs":fresh,"worlds":reports,
      "new_rows_have_no_existing_qualified_H49_to_compare":True,"all_five_original_BP4_output_fields_bit_equal":True,
      "all_saved_BP4_actions_equal":True,"exact_original_numeric_profile_pass":True,"counts_before_merge":COUNTS.copy()})
    CAPTURE_SHA=capture["sha256"]
    combined,identities,frozen,alias,no_conflict=merge_alias(old,new,old_refs,plan,refs)
    guard.check();need(canonical(observe(np,scipy,guard))==canonical(profile),"numeric profile still unchanged after merge")
    unique={x["path"]:{k:x[k] for k in ("bytes","sha256")} for x in prior.LEDGER}
    for path,pin in unique.items():
        stable_read(path,pin,"final unchanged input");COUNTS["input_final_rechecks"]+=1
    return {"schema":"hepta.closed31-capture-and2272-merge-result.v1",
      "status":"COMPLETE_ORIGINAL_PROFILE31_CAPTURE_AND_VERSIONED2272_MERGE","counts":COUNTS.copy(),
      "capture_freeze":capture,"fresh31":fresh,"combined2272":combined,"row_identities":identities,
      "merge_freeze":frozen,"exact_alias_diagnosis":alias,"no_exact_alias_conflict":no_conflict,
      "all_five_original_BP4_output_fields_bit_equal":True,"exact_original_numeric_profile_pass":True,
      "original2241_arrays_and_infeasibility_theorem_unchanged":True,"only_old_label_positions_changed":[1847,1948,2202],
      "appended_distinct_rows":31,"shared_Q147_feasibility_or_optimality_proved":False,
      "new_model_or_policy_selected":False,"new_candidate_checkpoint":False,"new_value_evaluation":False,
      "generalization_evidence":False,"live_model_mutated":False}

def entry(p,payload,protocol_sha):
    global OUT,START,PROTOCOL_SHA
    START=time.monotonic();cpu=time.process_time();PROTOCOL_SHA=protocol_sha
    OUT=Path(p["execution_root"])/"output";OUT.mkdir(parents=False,exist_ok=False)
    save("CLAIM.json",{"protocol_sha256":protocol_sha,"automatic_retry":False,"counts":COUNTS.copy()});code=1
    try:
        need(resource.getrlimit(resource.RLIMIT_CPU)==(30,30)
             and resource.getrlimit(resource.RLIMIT_AS)==(536870912,536870912),"same hard shared capture process limits")
        need(sorted(os.sched_getaffinity(0))==list(range(48)),"original affinity0..47, not one physical core")
        need(sys.flags.isolated==1 and sys.dont_write_bytecode,"isolated original venv/no bytecode")
        result=execute(p,payload);code=0
    except BaseException as e:
        result={"schema":"hepta.closed31-capture-and2272-merge-result.v1","status":"FAILED_PRESERVED_NO_RETRY",
          "error":repr(e),"traceback":traceback.format_exc(),"counts":COUNTS.copy(),
          "partial_counts_are_completed_lower_bounds":True,"automatic_retry":False,"no_new_candidate_checkpoint":True}
    result.update(protocol_sha256=protocol_sha,CPU_seconds=time.process_time()-cpu,
                  wall_seconds=time.monotonic()-START,maxrss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    pin=save("RESULT.json",result);save("READ_LEDGER.json",{"files":prior.LEDGER})
    save("OUTPUT_MANIFEST.json",{"files":OUTPUTS.copy()})
    print(json.dumps({"status":result["status"],"result_sha256":pin["sha256"],"counts":COUNTS},sort_keys=True),flush=True)
    return code
if __name__=="__main__":raise RuntimeError("Use the separately reviewed create-only launcher.")



