"""Isolated post-seal scoring of real prefixes; missing outputs retain loss one."""
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path
import struct
import sys
import time

from shared_capture_conditional_data_v1.terminal_inputs import TerminalInputs
from shared_capture_conditional_data_v1.score_core import mse, target_values, unpack_output
from shared_capture_joint_v1.prepare_capture_inputs import float32_table
from .q_contract import DATA_SOURCE_SHA as DATA_FREEZE,REQUESTS
from .q_io import decoded, read, identity, write, preserve_failure
from shared_capture_conditional_selector_qualification_v1 import qualification_reference as ref

def emitted_losses(root, actual, target):
    output=actual["output"]
    raw=read(root/"EMISSIONS.f32",{k:output[k] for k in ("bytes","sha256")},empty=True)
    image=Fraction(1); videos=[Fraction(1)]*4; seen=set(); cursor=0; hashes={}
    table=float32_table()
    for entry in output["entries"]:
        kind,frame=entry["kind"],entry["frame"]; pair=(kind,frame)
        if pair in seen or kind not in ("image","video"): raise ValueError("unique emitted modality/frame")
        shape,width=((1,28,28),3136) if kind=="image" else ((1,3,32,32),12288)
        if (frame not in ((3,) if kind=="image" else (4,5,6,7))
                or tuple(entry["shape"])!=shape or entry["offset"]!=cursor or entry["bytes"]!=width
                or entry["encoding"]!="float32-little-endian-C"):
            raise ValueError("actual prefix output layout")
        selected=raw[cursor:cursor+width];cursor+=width
        prediction=unpack_output(selected,entry)
        target_raw=target["IMAGE"] if kind=="image" else target["FUTURE"][(frame-4)*3072:(frame-3)*3072]
        value=mse(prediction,target_values(target_raw,kind,table))
        if kind=="image": image=Fraction.from_float(value)
        else: videos[frame-4]=Fraction.from_float(value)
        seen.add(pair);hashes[kind+":"+str(frame)]=entry["sha256"]
    count=sum(k=="video" for k,_ in seen)
    if (cursor!=len(raw) or {f for k,f in seen if k=="video"}!=set(range(4,4+count))):
        raise ValueError("contiguous same-capture video prefix")
    return image,videos,("image",3) in seen,count,hashes

def verify_original_prefix(inputs, request_id, actual, hashes):
    seal=decoded(inputs.load("original_collection/COLLECTION_SEAL.json"))
    receipt=decoded(inputs.load("original_collection/COLLECTOR_RECEIPT.json"))
    if (seal["schema"]!="hepta.shared-conditional-collection.v1" or seal["complete"] is not True
            or seal["passed"] is not True or receipt.get("passed") is not True
            or receipt.get("complete") is not True or receipt["completed"]!=seal["completed"]
            or seal["model_family_generation"]!=actual["model_family_generation"]
            or seal["source_freeze"]["sha256"]!=DATA_FREEZE):
        raise ValueError("original full-prefix actual prerequisites")
    item=next(r for r in seal["completed"] if r["request_id"]==request_id)
    rel="original_collection/"+item["directory"]+"/CAPTURE_RESULT.json"
    original=decoded(inputs.load(rel))
    if identity(read(inputs.path(rel)))!=item["capture_result"]:
        raise ValueError("original capture identity")
    expected={r["kind"]+":"+str(r["frame"]):r["sha256"] for r in original["output"]["entries"]}
    for key,value in hashes.items():
        if key=="image:3" and actual["selected_profile"]["image_mode"]=="copy": continue
        if expected[key]!=value: raise ValueError("actual model prefix differs from original frozen trajectory")
    return {"original_capture_result":item["capture_result"],"all_shared_model_outputs_equal":True,
            "copy_is_a_different_output_function":actual["selected_profile"]["image_mode"]=="copy"}

def score_all(inputs, output, seal_pin):
    output=Path(output);seal=decoded(read(output/"SELECTION_SEAL.json",seal_pin))
    if seal.get("complete") is not True: raise ValueError("no targets before complete choice seal")
    if "torch" in sys.modules or "numpy" in sys.modules: raise ValueError("isolated stdlib terminal scorer")
    terminal=TerminalInputs(inputs.root/"terminal",inputs.pin_for("terminal/SCORER_MANIFEST.json")["sha256"],
        DATA_FREEZE,inputs.pin_for("policy/POLICY_MANIFEST.json")["sha256"])
    bank=decoded(inputs.load("train_bank.json")); rows=[]; roots=[]; comparisons=[]
    report=dict(schema="hepta.copy-catalog-terminal-audit.v1",passed=False,
        rows=rows,roots=roots,comparisons=comparisons,oracle_feedback=False,
        true_conditional_value_established=False,formal_full_setup_interval_claim=False)
    started=time.perf_counter()
    try:
        scored_prior=decoded(inputs.load("original_scoring/SCORER_RECEIPT.json"))
        if (scored_prior.get("passed") is not True or scored_prior["train_rows"]!=21
                or scored_prior["source_freeze"]["sha256"]!=DATA_FREEZE
                or scored_prior["outputs"]["train_bank.json"]!=inputs.pin_for("train_bank.json")
                or scored_prior["terminal_manifest"]!=terminal.manifest_identity):
            raise ValueError("completed separated bank scoring identity")
        with localcontext() as ctx:
            ctx.prec=100
            for item in seal["cases"]+([] if seal["recovery_case"] is None else [seal["recovery_case"]]):
                if not item["complete"]: continue
                root=output/item["directory"];actual=decoded(read(root/"RESULT.json",item["result"]))
                if (actual.get("complete") is not True or actual["future_target_values_read"] is not False
                        or actual["model_family_generation"]!=inputs.manifest["model_family_generation"]):
                    raise ValueError("real sealed trajectory with the same frozen model")
                target=terminal.targets(actual["request"]["request_id"])
                image,videos,present,count,hashes=emitted_losses(root,actual,target)
                prefix=verify_original_prefix(inputs,actual["request"]["request_id"],actual,hashes)
                iscopy=actual["selected_profile"]["image_mode"]=="copy"
                if (present!=(actual["selected_profile"]["image_mode"]!="absent")
                        or count!=actual["selected_profile"]["video"]):raise ValueError("actual outputs equal selected profile")
                if iscopy and (not present or image!=0): raise ValueError("actual known-past copy must score zero")
                rates=ref.independent_rates(present,count,actual["policy"]=="ndu",iscopy)
                if rates!=actual["stage_fee_ticks"]: raise ValueError("observed prefix and all economic rates")
                point,bank_videos,captures=ref.independent_law(bank,actual["request"])
                estimated=ref.terminal_values(present,count,Fraction(0) if iscopy else point,bank_videos,False)
                generation=ref.fixed_value(estimated,rates,roots)
                setup=ref.dec(Fraction(actual["setup_fee_ticks"],ref.SCALE))
                full=ref.inverse(generation-setup,roots)
                realized=-image/2-sum(videos,Fraction(0))/8
                ex_post_generation=ref.fixed_value([realized],rates,roots)
                ex_post_full=ref.inverse(ex_post_generation-setup,roots)
                row=dict(directory=item["directory"],request_id=actual["request"]["request_id"],
                    policy=actual["policy"],image_mode=actual["selected_profile"]["image_mode"],
                    forced_functional_only=actual["forced_functional_only"],image_present=present,video_prefix=count,
                    losses_F64_bits=dict(image=struct.pack(">d",float(image)).hex(),
                        video=[struct.pack(">d",float(v)).hex() for v in videos]),
                    estimated_generation_decimal=str(generation),
                    estimated_full_setup_decimal=str(full),
                    ex_post_generation_decimal=str(ex_post_generation),
                    ex_post_full_setup_decimal=str(ex_post_full),
                    ex_post_single_capture_is_not_a_conditional_law=True,
                    native_work=actual["native_work"],setup_fee_ticks=actual["setup_fee_ticks"],
                    stage_fee_ticks=rates,original_prefix=prefix,
                    bank_support=captures,unknown_full_past_model_error=None,
                    statistical_confidence_claim=False,physical=actual["actual_physical"],
                    host_case_seconds=actual["host_whole_case_seconds"])
                rows.append(row);write(output/("SCORE_"+str(len(rows)-1).zfill(2)+".json"),row)
            for request_id in REQUESTS:
                selected=[r for r in rows if r["request_id"]==request_id and r["directory"]!="recovery"]
                baselines=[r for r in selected if r["policy"]=="direct_copy_and_video"]
                ndus=[r for r in selected if r["policy"]=="ndu"]
                if len(baselines)!=1 or len(ndus)>1:raise ValueError("one actual direct reference per frozen request")
                if not ndus:
                    comparisons.append(dict(request_id=request_id,comparable=False,
                        reason="original actual NDU request unsupported; no replacement",estimated_setup_advantage_decimal=None))
                    continue
                baseline,n=baselines[0],ndus[0]
                comparisons.append(dict(request_id=request_id,comparable=True,
                    baseline=baseline["policy"],same_payoff_and_resources=True,full_bindings_differ=True,
                    estimated_setup_advantage_decimal=str(Decimal(n["estimated_full_setup_decimal"])-
                                                          Decimal(baseline["estimated_full_setup_decimal"])),
                    ex_post_advantage_decimal=str(Decimal(n["ex_post_full_setup_decimal"])-
                                                  Decimal(baseline["ex_post_full_setup_decimal"])),
                    positive_advantage_required=False,forced_branches_excluded=True,development_observation=True))
        if len(roots)!=18*len(rows): raise ValueError("fixed post-seal scorer root count")
        report.update(passed=True,actual_paths=len(rows),decimal_root_evaluations=len(roots),
            expected_roots_per_actual_path=18,terminal_reads=terminal.read_log,
            terminal_inputs_after=terminal.verify_unchanged(),
            current_future_never_returned_to_policy=True,reference_precision=100,
            elapsed_seconds=time.perf_counter()-started,
            work_in_this_audit_is_not_added_back_into_setup_self_pricing=True)
        write(output/"TERMINAL_AUDIT.json",report)
        return report
    except BaseException as error:
        preserve_failure(output/"TERMINAL_AUDIT_FAILED.json",error,{"partial":lambda:report})
        raise
