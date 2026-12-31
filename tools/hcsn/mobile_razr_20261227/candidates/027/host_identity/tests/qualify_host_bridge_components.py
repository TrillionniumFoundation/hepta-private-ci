#!/usr/bin/env python3
"""Component qualification only: real original constants, labeled synthetic mutations.
Does not create an APK, phone episode, real held-out outcome or an adopted model.
"""
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import subprocess
import sys

BASE = Path(__file__).resolve().parents[1]
SCRIPT = BASE/"tools/prepare_readout_native_candidate.py"
spec = importlib.util.spec_from_file_location("host_bridge_under_test", SCRIPT)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

def main():
    root = BASE/"qualification-r1/component-tests"
    root.mkdir(parents=True,exist_ok=False)
    native_path = BASE/"qualification-r1/native-export/constant-export.stdout"
    raw = native_path.read_bytes()
    assert m.identify(native_path) == {
        "bytes":158188,"sha256":"3bbeed6a58717cc5271f8438085099dfe376e619a7f4104e9e4dcab947aad4f5"}
    parsed = m.parse_binding(raw)
    head_path = BASE/"source-inputs/native-r4/phone-readout.original-native-export.f32le"
    original = head_path.read_bytes()
    m.verify_pin(original,m.HEAD,"EXACT_ORIGINAL_HEAD")
    assert parsed["slots"][10]["weight"] == original
    cases,commands = [],[]

    def case(name,call,scope):
        try:
            call()
        except Exception as exc:
            cases.append({"name":name,"passed":False,"scope":scope,
                          "exception":type(exc).__name__,"error":str(exc)})
        else:
            cases.append({"name":name,"passed":True,"scope":scope})

    def check(value):
        assert value

    def refuse(code,call):
        try:
            call()
        except m.Refused as exc:
            assert str(exc)==code,(str(exc),code)
        else:
            raise AssertionError("expected refusal: "+code)

    def mutated_at(offset):
        result=bytearray(raw)
        result[offset]^=1
        return bytes(result)

    offsets,at=[],316
    for slot,(rows,cols) in enumerate(zip(m.ROWS,m.COLS)):
        assert struct.unpack_from("<4I",raw,at)==(slot,rows,cols,rows)
        offsets.append(at+16)
        at += 16+4*(rows*cols+rows)
    assert at==len(raw)
    allowed_index=21*71
    allowed=mutated_at(offsets[10]+4*allowed_index)
    head_mutation=m.parse_binding(allowed)["slots"][10]["weight"]
    old,new=struct.unpack("<1988f",original),struct.unpack("<1988f",head_mutation)
    delta=abs(new[allowed_index]-old[allowed_index])
    assert delta>0

    case("original_native_constant_structure_and_exact_head",
         lambda:check(parsed["model_f32_count"]==39368 and len(original)==7952),
         "actual compiled original C; no Java/App")
    case("allowed_synthetic_one_bit_head_edit_invalidates_old_bank",
         lambda:check(m.validate_candidate_binding_delta(raw,allowed)["different_f32_count"]==1),
         "synthetic byte mutation of actual original constants")
    case("unchanged_bank_is_not_an_edit",
         lambda:refuse("CHANGED_HEAD_MUST_INVALIDATE_OLD_BANK",
                       lambda:m.validate_candidate_binding_delta(raw,raw)),
         "identity/refusal semantics")
    case("changed_stem_weight_rejected",
         lambda:refuse("EDIT_CHANGED_FIXED_NATIVE_PARAMETERS",
                       lambda:m.validate_candidate_binding_delta(raw,mutated_at(offsets[0]))),
         "synthetic non-head mutation")
    case("changed_untrainable_phone_row_rejected",
         lambda:refuse("EDIT_CHANGED_FIXED_NATIVE_PARAMETERS",
                       lambda:m.validate_candidate_binding_delta(raw,mutated_at(offsets[10]))),
         "synthetic untrainable-row mutation")
    case("changed_core_f64_bits_rejected",
         lambda:refuse("CHANGED_HEAD_MUST_INVALIDATE_OLD_BANK",
                       lambda:m.validate_candidate_binding_delta(raw,mutated_at(28))),
         "synthetic finite configuration-bit mutation")
    negative_zero=bytearray(raw)
    struct.pack_into("<I",negative_zero,offsets[10]+28*71*4,0x80000000)
    case("negative_zero_auxiliary_bias_rejected",
         lambda:refuse("GRAPH_READOUT_POSITIVE_ZERO_BIAS",lambda:m.parse_binding(bytes(negative_zero))),
         "native extra bias ABI")
    wrong_order=bytearray(raw)
    struct.pack_into("<I",wrong_order,316,1)
    case("wrong_slot_order_rejected",
         lambda:refuse("BINDING_SLOT_ORDER_SHAPE",lambda:m.parse_binding(bytes(wrong_order))),
         "binary protocol refusal")
    case("truncated_binding_rejected",
         lambda:refuse("BINDING_BYTE_LENGTH",lambda:m.parse_binding(raw[:-1])),
         "binary protocol refusal")
    case("stored_f32_delta_uses_actual_bits",
         lambda:check(m.validate_head_delta(original,head_mutation,2*delta)==delta),
         "synthetic mutation, actual F32 storage")
    case("stored_f32_budget_overrun_rejected",
         lambda:refuse("ACTUAL_STORED_F32_L2_BUDGET",
                       lambda:m.validate_head_delta(original,head_mutation,delta/2)),
         "synthetic mutation, actual budget check")
    protected=bytearray(original)
    protected[(21*71+68)*4]^=1
    case("protected_receipt_column_bytes_rejected",
         lambda:refuse("PROTECTED_HEAD_BYTES_CHANGED",
                       lambda:m.validate_head_delta(original,bytes(protected),2)),
         "synthetic protected-column mutation")

    x=[0.0]*71
    x[70]=1.0
    target=[None]*28
    target[21]=1.0
    mask=[False]*28
    mask[21]=True
    request={
        "schema":"hepta.phone-stem.frozen-edit-request.v2","original_sha256":m.HEAD[1],
        "features":[x],"targets":[target],"mask":[mask],"protection":[[False]*28],
        "training_episode_ids":["synthetic-component-training-1"],
        "validation":[{"episode_id":"synthetic-component-heldout-1","features":x,
            "expected_head":21,"candidate_heads":[21,22,23],
            "minimum_score":0.8,"minimum_margin":0.1,"protected_heads":[22,23]}],
        "max_stored_update_norm":2.0,
    }
    # Same vector in distinct fixture IDs exercises the API only. It does not
    # establish statistical independence, phone effects or utility.
    with_utility=dict(request,wsp_utility=1.0)
    case("caller_utility_field_rejected",
         lambda:refuse("UNKNOWN_OR_MISSING_FIELDS",
                       lambda:m.validate_edit_request(m.json_bytes(with_utility))),
         "no WSP promotion from caller score")

    def execute(name,argv):
        directory=root/name
        directory.mkdir()
        with (directory/"stdout").open("xb") as out,(directory/"stderr").open("xb") as err:
            completed=subprocess.run([str(v) for v in argv],stdout=out,stderr=err,
                                     cwd=directory,timeout=30,check=False)
        commands.append({"name":name,"argv":[str(v) for v in argv],
                         "returncode":completed.returncode})
        return completed.returncode,directory

    editor=BASE/"source-inputs/editor-v2/tools/propose_edit.py"
    original_before=m.identify(head_path)
    for accepted,budget,name in ((True,2.0,"synthetic-editor-accept"),
                                 (False,1e-9,"synthetic-editor-budget-reject")):
        value=dict(request,max_stored_update_norm=budget)
        data=m.json_bytes(value)
        frozen=root/(name+".request.json")
        m.create_file(frozen,data)
        destination=root/(name+".candidate.f32le")
        report=root/(name+".report.json")
        rc,_=execute(name,[sys.executable,"-I",editor,"--request",frozen,
            "--request-sha256",m.digest(data),"--original",head_path,
            "--candidate",destination,"--report",report])
        obj=m.parse_json(report.read_bytes())
        def check_editor(accepted=accepted,rc=rc,obj=obj,destination=destination):
            check(rc==(0 if accepted else 2))
            check(obj["accepted"] is accepted and obj["candidate_written"] is accepted)
            check(obj["original_written"] is False and obj["business_adoption_allowed"] is False)
            check(m.identify(head_path)==original_before)
            if accepted:
                proposal=destination.read_bytes()
                m.validate_head_delta(original,proposal,2.0)
                check(obj["candidate_sha256"]==m.digest(proposal))
            else:
                check(not destination.exists())
                check(obj["rejection_code"]=="STORED_UPDATE_NORM_EXCEEDED")
        case(name,check_editor,
             "real original editor and exact original head; SYNTHETIC features/labels, no phone qualification")

    missing=root/"no-such-apk"
    wrong=root/"wrong-apk.bin"
    m.create_file(wrong,b"not an APK\n")
    for name,apk in (("cli-missing-apk",missing),("cli-wrong-apk-pin",wrong)):
        output=root/(name+".output")
        rc,_=execute(name,[sys.executable,"-I",SCRIPT,"--apk",apk,
            "--source-inputs",BASE/"source-inputs","--edit-request",root/"absent-request",
            "--edit-request-sha256","0"*64,"--toolchain",root/"absent-toolchain",
            "--toolchain-sha256","0"*64,"--out-dir",output])
        obj=m.parse_json((output/"RESULT.json").read_bytes())
        case(name,lambda rc=rc,obj=obj,output=output:check(
            rc==3 and obj["processes"]==[] and not obj["host_candidate_prepared"]
            and not obj["business_adoption_allowed"] and obj["phone_calls"]==0
            and not (output/"COMPLETE.json").exists()),
            "actual wrapper CLI; rejects before compiler/editor/device work")

    existing=root/"existing-output"
    existing.mkdir()
    m.create_file(existing/"sentinel",b"preserve\n")
    rc,_=execute("cli-existing-output",[sys.executable,"-I",SCRIPT,"--apk",missing,
        "--source-inputs",BASE/"source-inputs","--edit-request",missing,
        "--edit-request-sha256","0"*64,"--toolchain",missing,
        "--toolchain-sha256","0"*64,"--out-dir",existing])
    case("cli-existing-output-untouched",
         lambda:check(rc==3 and sorted(p.name for p in existing.iterdir())==["sentinel"]
                      and (existing/"sentinel").read_bytes()==b"preserve\n"),
         "exclusive output ownership")
    report={
        "schema":"hepta.host-readout-bridge-component-qualification.v1",
        "passed":all(row["passed"] for row in cases),"case_count":len(cases),"cases":cases,
        "commands":commands,"source_under_test":m.identify(SCRIPT),
        "native_constant_binding":m.identify(native_path),"original_head":m.identify(head_path),
        "test_script":m.identify(Path(__file__)),
        "synthetic_features_labels_and_mutations_used":True,
        "actual_signed_apk_accessed":False,"actual_java_native_pair":"NOT_EXECUTED",
        "actual_full_wrapper_pipeline":"NOT_EXECUTED","actual_phone_heldout":"NOT_EXECUTED",
        "wsp_utility":None,"model_adoption":False,"phone_calls":0,"qnn_calls":0,
        "new_real_task_training":False,"business_adoption_allowed":False,
        "synthetic_accepted_proposal_is_a_test_artifact_only":True,
    }
    m.create_file(root/"RESULT.json",m.json_bytes(report))
    print(json.dumps({"passed":report["passed"],"case_count":len(cases),
                      "failed":[row for row in cases if not row["passed"]],
                      "actual_full_wrapper_pipeline":"NOT_EXECUTED"}))
    return 0 if report["passed"] else 1

if __name__=="__main__":
    raise SystemExit(main())
