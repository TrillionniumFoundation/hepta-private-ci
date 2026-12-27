"""Original A/split/same-call H1 lineage and literal readout-only model patches.

No checkpoint, numerical input, model or optimizer is evaluated at import.
The old D and three-arm failures are provenance, not new comparison arms.
"""
import hashlib
import io
import json
import struct

SHAPES = ((18,10),(18,),(8,18),(8,),(2,8),(2,))
NAMES = ("W0","b0","W1","b1","W2","b2")
ACTIVE = (0,1,2,3,4,5,6,8)
ROW0 = (350,351,352,353,354,355,356,357,366)
ROW1 = (358,359,360,361,362,363,364,365,367)
EDITED = frozenset(ROW0[j] for j in ACTIVE) | frozenset(ROW1[j] for j in ACTIVE)
DORMANT = tuple(range(324,342))+(349,357,365)


def need(ok, why):
    if not ok:
        raise ValueError(why)


def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def bind_originals(raw, protocol, counts):
    need(set(raw)==set(protocol["data"]),"complete frozen role namespace")
    for role,expected in protocol["data"].items():
        need(pin(raw[role])=={k:expected[k] for k in ("bytes","sha256")},"input role identity: "+role)
        counts["data_original_identity_checks"]=counts.get("data_original_identity_checks",0)+1
    manifests={name:json.loads(raw[name]) for name in ("ABC_manifest","D_manifest")}
    need(manifests["ABC_manifest"]["complete_scientific_run"] is False,
         "original three-arm failed qualification retained")
    need(manifests["D_manifest"]["overall_passed"] is True and manifests["D_manifest"]["skipped"]==[],
         "complete successful D retained originals")
    for role,binding in protocol["retained_member_bindings"].items():
        actual=manifests[binding["manifest"]]["files"][binding["member"]]
        need(actual==pin(raw[role]),"retained producer member: "+role)
        counts["retained_manifest_member_checks"]=counts.get("retained_manifest_member_checks",0)+1
    old_process,old_result=json.loads(raw["ABC_process"]),json.loads(raw["ABC_result"])
    old_counts=json.loads(raw["ABC_counts"])["counts"]
    need(old_process["child_returncode"]==2 and old_process["overall_passed"] is False
         and old_process["unknown_launch_outcome"] is False
         and old_result["status"]=="REPLAY_FAILED_OR_INCOMPLETE", "historical failed status unchanged")
    need(old_counts["finetune_calls_completed"]==2 and old_counts["adam_step_call_intents"]==400
         and old_counts["backward_call_intents"]==400,"saved Adam200 provenance; not current calls")
    process,result=json.loads(raw["D_process"]),json.loads(raw["D_result"])
    collection=json.loads(raw["D_collection"])
    need(collection["overall_passed"] is True and collection["objective_key"]==process["objective_key"]
         and {k:collection["archive"][k] for k in ("bytes","sha256")}==protocol["prior_archives"]["D"],
         "unique D collection archive")
    need(process["overall_passed"] is True and process["child_returncode"]==0
         and process["child_launch_attempts"]==1 and process["timed_out"] is False
         and process["unknown_launch_outcome"] is False and process["before"]==process["after"],
         "same completed D process and ending source/input identity")
    need(result["execution_completed"] is True and result["candidate_created"] is True
         and result["candidate_accepted"] is True and result["test_performed"] is True
         and result["target_train_index"]==21 and result["target_original_row_id"]==235
         and result["stored_exact_LP_negative_rows"]==[5]
         and result["stored_exact_LP_constraints_all_nonnegative"] is False,
         "original D classification pass does not erase negative reserve")
    proposal,gate=json.loads(raw["D_proposal"]),json.loads(raw["D_train_gate"])
    need(proposal["input"]["hidden1"]["sha256"]==pin(raw["old_H"])["sha256"]
         and proposal["input"]["labels"]["sha256"]==pin(raw["train_y"])["sha256"]
         and proposal["input"]["base_logits"]["sha256"]==pin(raw["old_A_train_logits"])["sha256"],
         "same-call original A H1/labels/logits")
    need(proposal["target"]==21 and proposal["target_label"]==0 and proposal["test_data_used"] is False
         and proposal["solver_calls"]==1 and proposal["rn32_calls"]==1,
         "historical single-edit provenance remains fixed")
    need(gate==result["train_gate"] and gate["accepted"] is True and gate["outside_support_changed"]==0
         and gate["train_regressions"]==[],"actual saved D gate is provenance only")
    need(len(raw["A_parameters"])==2944 and len(raw["old_H"])==4608
         and len(raw["old_A_train_logits"])==512,"complete original parameter/feature/logit shapes")
    words=struct.unpack("<368Q",raw["A_parameters"])
    for i in DORMANT:
        need(words[i]&0x7fffffffffffffff==0,"original dormant unit is exactly numeric zero")
        counts["original_dormant_zero_word_checks"]=counts.get("original_dormant_zero_word_checks",0)+1
    ids=json.loads(raw["row_ids"])
    need(type(ids["train_row_ids"]) is list and len(ids["train_row_ids"])==32
         and type(ids["test_row_ids"]) is list and len(ids["test_row_ids"])==2172
         and ids["train_row_ids"][21]==235,"original row identities and fixed split")
    need(len(raw["train_X"])==2560 and len(raw["train_y"])==256
         and len(raw["test_X"])==173760 and len(raw["test_y"])==17376,"fixed raw data shapes")
    return {"row_ids":ids,"old_three_arm_status":"FAILED_EXIT2_UNCHANGED",
            "old_D_negative_reserve_rows":[5],"development_already_exposed":True,
            "edited_flat_indices":sorted(EDITED),"dormant_flat_indices":list(DORMANT)}


def model_words(model):
    return b"".join(array.astype("<f8",copy=False).tobytes(order="C")
                    for pair in zip(model.W,model.b) for array in pair)


def model_from_bytes(np, author, npz_raw, expected_flat, counts, arm):
    with np.load(io.BytesIO(npz_raw),allow_pickle=False) as archive:
        need(set(archive.files)==set(NAMES)|{"meta"},"exact NPZ namespace "+arm)
        arrays={name:archive[name] for name in archive.files}
    for name,shape in zip(NAMES,SHAPES):
        need(arrays[name].shape==shape and arrays[name].dtype.str=="<f8"
             and np.isfinite(arrays[name]).all(),"finite original architecture "+arm+name)
    model=author.MLP.from_npz(arrays)
    model.validate(10,2,max_hidden=18,max_layers=2)
    need(model.act=="relu" and model.sizes==[10,18,8,2] and model.n_params==368,
         "same 368-word architecture "+arm)
    need(model_words(model)==expected_flat,"all368 model words match literal flat "+arm)
    counts["loaded_model_parameter_word_checks"]=counts.get("loaded_model_parameter_word_checks",0)+368
    return model


def model_from_flat(np, author, base, flat, counts, arm):
    need(type(flat) is bytes and len(flat)==2944,"complete literal endpoint")
    values=np.frombuffer(flat,dtype="<f8")
    need(np.isfinite(values).all(),"finite literal endpoint weights")
    arrays,offset=[],0
    for shape in SHAPES:
        size=1
        for dimension in shape:size*=dimension
        arrays.append(values[offset:offset+size].reshape(shape).copy());offset+=size
    need(offset==368,"literal shape accounting")
    model=author.MLP(arrays[::2],arrays[1::2],act=base.act,units=base.units)
    model.validate(10,2,max_hidden=18,max_layers=2)
    need(model_words(model)==flat and model.meta()==base.meta(),"unchanged complete metadata "+arm)
    counts["literal_endpoint_models_constructed"]=counts.get("literal_endpoint_models_constructed",0)+1
    return model


def support_gate(a_raw, endpoint_raw, expected_raw, counts, arm):
    need(all(type(x) is bytes and len(x)==2944 for x in (a_raw,endpoint_raw,expected_raw)),
         "three complete flat parameter artifacts")
    a,e=struct.unpack("<368Q",a_raw),struct.unpack("<368Q",endpoint_raw)
    changed=[i for i in range(368) if a[i]!=e[i]]
    forbidden=[i for i in changed if i not in EDITED]
    counts["complete_support_word_checks"]=counts.get("complete_support_word_checks",0)+368
    return {"arm":arm,"passed":endpoint_raw==expected_raw and not forbidden,
            "full368_compared":368,"unchanged_complement_words":352,
            "editable_flat_indices":sorted(EDITED),"changed_indices":changed,
            "forbidden_changes":forbidden,"body350_unchanged":a[:350]==e[:350],
            "dead_output_pair_unchanged":[a[357],a[365]]==[e[357],e[365]],
            "original":pin(a_raw),"endpoint":pin(endpoint_raw)}
