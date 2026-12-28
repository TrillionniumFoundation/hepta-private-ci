"""Byte lineage and fixed model layout; no forward or projection at import."""
import hashlib
import io
import json
import struct

SHAPES = ((18,10),(18,),(8,18),(8,),(2,8),(2,))
NAMES = ("W0","b0","W1","b1","W2","b2")
INCOMING = tuple(range(324,342)) + (349,)
OUTGOING = (357,365)
SUPPORT = frozenset(INCOMING + OUTGOING)

def need(ok, why):
    if not ok:
        raise ValueError(why)

def pin(raw):
    return {"bytes":len(raw), "sha256":hashlib.sha256(raw).hexdigest()}

def bind_originals(raw, protocol, counts):
    need(set(raw) == set(protocol["data"]), "complete fixed role namespace")
    for role, expected in protocol["data"].items():
        need(pin(raw[role]) == {k:expected[k] for k in ("bytes","sha256")}, "original role identity: "+role)
        counts["data_original_identity_checks"] = counts.get("data_original_identity_checks",0)+1
    manifests = {name:json.loads(raw[name]) for name in ("ABC_manifest","D_manifest")}
    need(manifests["ABC_manifest"]["complete_scientific_run"] is False,
         "original three-arm qualification remains failed")
    need(manifests["D_manifest"]["overall_passed"] is True and manifests["D_manifest"]["skipped"] == [],
         "complete successful D retained originals")
    for role, binding in protocol["retained_member_bindings"].items():
        member = manifests[binding["manifest"]]["files"][binding["member"]]
        need(member == pin(raw[role]), "actual producer manifest member: "+role)
        counts["retained_manifest_member_checks"] = counts.get("retained_manifest_member_checks",0)+1
    old_process, old_result = json.loads(raw["ABC_process"]), json.loads(raw["ABC_result"])
    need(old_process["child_returncode"] == 2 and old_process["overall_passed"] is False
         and old_process["unknown_launch_outcome"] is False
         and old_result["status"] == "REPLAY_FAILED_OR_INCOMPLETE", "unchanged historical failed execution")
    old_counts=json.loads(raw["ABC_counts"])
    need(old_counts["counts"]["finetune_calls_completed"]==2
         and old_counts["counts"]["adam_step_call_intents"]==400
         and old_counts["counts"]["backward_call_intents"]==400,
         "two retained complete Adam200 endpoints, not new training")
    process, result = json.loads(raw["D_process"]), json.loads(raw["D_result"])
    collection = json.loads(raw["D_collection"])
    need(collection["overall_passed"] is True and collection["objective_key"] == process["objective_key"]
         and {k:collection["archive"][k] for k in ("bytes","sha256")} == protocol["prior_archives"]["D"],
         "unique D collection and retained archive identity")
    need(process["overall_passed"] is True and process["child_returncode"] == 0
         and process["child_launch_attempts"] == 1 and process["timed_out"] is False
         and process["unknown_launch_outcome"] is False, "unique completed D process")
    need(process["before"] == process["after"], "D complete input/source ending identity")
    need(result["execution_completed"] is True and result["candidate_created"] is True
         and result["candidate_accepted"] is True and result["test_performed"] is True
         and result["target_train_index"] == 21 and result["target_original_row_id"] == 235
         and result["stored_exact_LP_negative_rows"] == [5]
         and result["stored_exact_LP_constraints_all_nonnegative"] is False,
         "D actual gate and negative-reserve history retained")
    need(result["candidate_npz"] == pin(raw["D_npz"])
         and result["candidate_parameters"] == pin(raw["D_parameters"]), "D complete candidate identity")
    proposal, gate = json.loads(raw["D_proposal"]), json.loads(raw["D_train_gate"])
    need(proposal["input"]["hidden1"]["sha256"] == pin(raw["old_H"])["sha256"]
         and proposal["input"]["labels"]["sha256"] == pin(raw["train_y"])["sha256"]
         and proposal["input"]["base_logits"]["sha256"] == pin(raw["old_A_train_logits"])["sha256"],
         "same-call original H, labels, logits")
    need(proposal["target"] == 21 and proposal["target_label"] == 0 and proposal["test_data_used"] is False
         and proposal["solver_calls"] == 1 and proposal["rn32_calls"] == 1, "fixed original one-LP provenance")
    need(gate == result["train_gate"] and gate["accepted"] is True
         and gate["outside_support_changed"] == 0 and gate["train_regressions"] == [], "saved D gate identity")
    words = proposal["stored"]["incoming_f32_words"]
    need(type(words) is list and len(words) == 19 and words == gate["stored_incoming_f32_words"],
         "original nineteen F32 words")
    need(all(type(s) is str and len(s) == 8 and s == "%08x" % int(s,16) for s in words),
         "canonical original F32 hex")
    old_words = struct.unpack("<368Q", raw["A_parameters"])
    d_words = struct.unpack("<368Q", raw["D_parameters"])
    unchanged = all(old_words[i] == d_words[i] for i in range(368) if i not in SUPPORT)
    need(unchanged and all(old_words[i] == 0 for i in SUPPORT), "A dormant21 and D nonedited347")
    need(d_words[357] == 0x3fe0000000000000 and d_words[365] == 0xbfe0000000000000,
         "D exact fixed output +1/2,-1/2")
    counts["saved_model_support_word_checks"] = 368
    incoming = b"".join(raw["D_parameters"][8*i:8*i+8] for i in INCOMING)
    need(hashlib.sha256(incoming).hexdigest() == gate["actual_incoming_f64_le_sha256"], "saved incoming order")
    ids = json.loads(raw["row_ids"])
    need(type(ids["train_row_ids"]) is list and len(ids["train_row_ids"]) == 32
         and type(ids["test_row_ids"]) is list and len(ids["test_row_ids"]) == 2172
         and ids["train_row_ids"][21] == 235, "original fixed split and target identity")
    need(len(raw["train_X"]) == 2560 and len(raw["train_y"]) == 256
         and len(raw["test_X"]) == 173760 and len(raw["test_y"]) == 17376, "fixed raw shapes")
    return {"incoming_raw":incoming, "incoming_words":[int(s,16) for s in words],
            "row_ids":ids, "protected_original_train_indices":proposal["protected_indices"],
            "original_reserve_negative_rows":[5], "target":21, "target_label":0}

def model_words(model):
    return b"".join(array.astype("<f8",copy=False).tobytes(order="C")
                    for pair in zip(model.W,model.b) for array in pair)

def model_from_bytes(np, author, npz_raw, expected_flat, counts, arm):
    with np.load(io.BytesIO(npz_raw),allow_pickle=False) as archive:
        need(set(archive.files) == set(NAMES)|{"meta"}, "exact model NPZ namespace "+arm)
        arrays = {name:archive[name] for name in archive.files}
    for name, shape in zip(NAMES,SHAPES):
        need(arrays[name].shape == shape and arrays[name].dtype.str == "<f8"
             and np.isfinite(arrays[name]).all(), "actual finite F64 architecture "+arm+name)
    model = author.MLP.from_npz(arrays)
    model.validate(10,2,max_hidden=18,max_layers=2)
    need(model.act == "relu" and model.sizes == [10,18,8,2] and model.n_params == 368,
         "fixed original architecture "+arm)
    need(model_words(model) == expected_flat, "all368 model words equal saved flat "+arm)
    counts["loaded_fixed_model_parameter_word_checks"] = counts.get("loaded_fixed_model_parameter_word_checks",0)+368
    return model

def patch_model(np, author, model_d, lifted_words, counts):
    need(len(lifted_words) == 19, "one nineteen-word patch")
    flat = bytearray(model_words(model_d))
    for index, word in zip(INCOMING,lifted_words):
        flat[8*index:8*index+8] = struct.pack("<Q",word)
    all_words = np.frombuffer(bytes(flat),dtype="<f8")
    values, offset = [], 0
    for shape in SHAPES:
        size = 1
        for dimension in shape: size *= dimension
        values.append(all_words[offset:offset+size].reshape(shape).copy())
        offset += size
    need(offset == 368, "complete model patch shape")
    model = author.MLP(values[::2],values[1::2],act=model_d.act,units=model_d.units)
    model.validate(10,2,max_hidden=18,max_layers=2)
    need(model_words(model) == bytes(flat) and model.meta() == model_d.meta(), "literal patch and unchanged metadata")
    counts["candidate_constructed_from_one_literal_patch"] = 1
    return model, bytes(flat)

def full_support_gate(base, model_d, candidate, expected_flat, incoming_words):
    a,d,e = model_words(base),model_words(model_d),model_words(candidate)
    aw,dw,ew = [struct.unpack("<368Q",x) for x in (a,d,e)]
    outside_d = [i for i in range(368) if i not in INCOMING and dw[i] != ew[i]]
    outside_a = [i for i in range(368) if i not in SUPPORT and aw[i] != ew[i]]
    actual_incoming = [ew[i] for i in INCOMING]
    passed = (e == expected_flat and not outside_d and not outside_a and actual_incoming == incoming_words
              and ew[357] == 0x3fe0000000000000 and ew[365] == 0xbfe0000000000000)
    return {"passed":passed, "full368_words_compared":368,
            "outside_D_incoming19_changed_indices":outside_d, "outside_A_support21_changed_indices":outside_a,
            "incoming_lift_identity":actual_incoming == incoming_words,
            "D_349_words_preserved":not outside_d, "A_347_words_preserved":not outside_a,
            "candidate_flat":pin(e), "no_extra_F32_cast":True}
