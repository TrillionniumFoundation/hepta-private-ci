"""Fixed first-two-fit admission and one live8 invocation; no NumPy, labels, critic or owner."""
from hashlib import sha256
from pathlib import Path
import json
import byte_inputs as bio
import worker_checks as checks

ROOT=Path("/home/qian-qi/.cache/ndu-pen-pair-task-critic-282018167c22-v1")
DATA=ROOT/"data_run_v1";SCIENCE=ROOT/"science_numpy_v1";BUILD=ROOT/"compile_run_v3"
MODEL_PIN=dict(bytes=10664,sha256="2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74")
BUILD_FREEZE=dict(bytes=4511,sha256="31b1d074cdf975938dffb994583d8ca6351a19fb811384a14a92f318b64a912c")
SCIENCE_FREEZE=dict(bytes=3375,sha256="b4f02b0a14b4f713d2644601a4d805cc6d400fa4c0ae086b077aa99d797c21cf")
DATA_PINS={
 "data_manifest":dict(bytes=678,sha256="ea34edc31fd2bbbb89d48427603f379c896d0922f089dfd57ad50cab8f6ead75"),
 "data_receipt":dict(bytes=208980,sha256="8f6569b68329e2540a22d519b27245fe597f337d5a79379ba7d0d07711eb0c85"),
 "inference":dict(bytes=89831,sha256="e1bc03bfca52b5fdbc0b468490214cd9e1d56f760f4fc08ef9146fbbbe53d96b")}
INPUTS={
 "data_manifest":(DATA/"DATA_MANIFEST.json",65536),"data_receipt":(DATA/"DATA_RECEIPT.json",1048576),
 "inference":(DATA/"INFERENCE.json",1048576),"compile_result":(BUILD/"RESULT.json",6*1024**2),
 "compile_manifest":(BUILD/"MANIFEST.json",65536),"science_result":(SCIENCE/"RESULT.json",6*1024**2),
 "science_manifest":(SCIENCE/"MANIFEST.json",65536),"teacher_shard":(SCIENCE/"teacher_00.jsonl",80*16384),
 "teacher_receipt":(SCIENCE/"commands/teacher.receipt.json",1048576),
 "test_receipt":(SCIENCE/"commands/test.receipt.json",1048576),
 "reconciliation":(ROOT/"receipt_reconciliation_v1/RESULT.json",1048576),
 "reconciliation_manifest":(ROOT/"receipt_reconciliation_v1/MANIFEST.json",65536)}
WIRE_NAMES=tuple("wire_tests::"+n for n in (
    "fixed_teacher_shape_is_admitted_without_forward","label_field_is_not_an_inference_input",
    "missing_teacher_row_is_rejected","outside_raw_coordinate_domain_is_rejected",
    "alternative_model_bytes_are_rejected","zero_data_identity_is_rejected",
    "request_pin_is_not_self_declared","failed_prefix_serialization_keeps_the_first_error"))
ROUTES=("LL","LR","RL","RR")
SUFFIX=((0,0,0,0),(0,0,1,1),(1,1,0,0),(1,1,1,1))
UPPER=[192,16,2304,4608,4608,2304,2304,2304,2304,7680,384,2304,2304,96,9216]

def pin(raw): return dict(bytes=len(raw),sha256=sha256(raw).hexdigest())
def closed_owner(r):
    bio.require(r["schema"]=="ndu.owner.cargo-build-command.v3" and r["passed"] is True
        and type(r["returncode"]) is int and r["returncode"]==0
        and all(r[k] is True for k in ("started","wait_returned","waitpid_ECHILD","process_group_absent"))
        and r["eof"]==dict(stdout=True,stderr=True) and r["first_error"] is None
        and r["cleanup_error"] is None,"original_parent_Owner_closed")
def first_fit_pairs(raw):
    # The complete file is fixed by DATA_PINS. Only two fit values are decoded.
    marker=b'"critic_fit":['
    bio.require(raw.count(marker)==1,"one_fixed_fit_array_marker")
    p=raw.index(marker)+len(marker);decoder=json.JSONDecoder();pairs=[]
    for i in range(2):
        bio.require(p<len(raw) and raw[p]==91,"fixed_pair_array_start")
        # At most one 2x16 raw-coordinate pair; no later split is decoded.
        window=raw[p:p+512].decode("ascii")
        value,n=decoder.raw_decode(window)
        bio.require(type(value) is list and len(value)==2 and all(type(d) is list and len(d)==16
            and all(type(x) is int and 0<=x<=100 for x in d) for d in value),"two_raw_fit_digits")
        pairs.append(value);p+=n
        bio.require(raw[p:p+1]==b",","fixed_following_fit_pair_exists");p+=1
    return pairs
def admit(specs,reconciliation,deadline,observed,record):
    bio.require(set(specs)==set(INPUTS),"only_fixed_live8_parent_inputs")
    bio.require(type(reconciliation) is dict and set(reconciliation)=={
        "accepted","publication","original_science_exit_code","quality_passed","all_fixed_work_returned",
        "only_receipt_snapshot_alias","no_science_replay","input","manifest","archive"} and reconciliation["accepted"] is True
        and type(reconciliation["original_science_exit_code"]) is int
        and reconciliation["original_science_exit_code"]==1 and reconciliation["quality_passed"] is False
        and reconciliation["all_fixed_work_returned"] is True and reconciliation["only_receipt_snapshot_alias"] is True
        and reconciliation["no_science_replay"] is True and reconciliation["input"]==specs["reconciliation"]
        and reconciliation["manifest"]==specs["reconciliation_manifest"]
        and type(reconciliation["publication"]) is str and len(reconciliation["publication"])==40
        and set(reconciliation["publication"])<=set("0123456789abcdef"),"Root_accepted_independent_readonly_reconciliation")
    locations=dict(INPUTS);raws={}
    for name,(path,cap) in locations.items():
        bio.require(type(specs[name]) is dict and set(specs[name])=={"path","pin"}
            and specs[name]["path"]==str(path),"exact_parent_path:"+name)
        p,raw,meta=bio.read_file(path,deadline,cap,keep=True)
        observed.append(dict(name=name,path=str(path),pin=p,metadata=meta))
        bio.require(p==specs[name]["pin"],"whole_parent_pin:"+name)
        if name in DATA_PINS: bio.require(p==DATA_PINS[name],"unchanged_fixed_data:"+name)
        raws[name]=raw
    pack=json.loads(raws["reconciliation"]);pm=json.loads(raws["reconciliation_manifest"])
    q=pack["qualification"];rec=pack["reconciliation"]
    bio.require(pack["schema"]=="hepta.pen-pair.receipt-pack-result.v1" and pack["passed"] is True
        and pack["first_error"] is None and not pack["cleanup_errors"] and not pack["byte_cleanup"]
        and pack["original_H_exit_code"]==1 and pack["original_quality_passed"] is False
        and pack["whole_experiment_accepted"] is False
        and all(pack[k]==0 for k in ("new_model_calls","new_Owner_calls","new_fit_calls","new_exp_calls"))
        and q["passed"] is True and q["first_error"] is None and q["attempted"]==q["complete"]
        and len(q["complete"])==len(set(q["complete"]))==6
        and q["report_started"]==q["report_calls"]==8,"actual_readonly_snapshot_qualification")
    bio.require(rec["schema"]=="hepta.pen-pair.saved-reconciliation.v1" and rec["reconciled"] is True
        and rec["original_H_exit_code"]==1 and rec["original_quality_passed"] is False
        and rec["whole_experiment_accepted"] is False and rec["automatic_model_replay"] is False
        and len(rec["complete_files"])==len(set(rec["complete_files"]))==38
        and set(rec["complete_files"])==set(pack["original_before"])
        and len(rec["complete_phases"])==2 and len(pack["original_before"])==38
        and pack["original_before"]==pack["original_after"]
        and pack["source_before"]==pack["source_after"] and len(pack["source_before"])==13
        and pack["source_before"][str(ROOT/"receipt_reconciliation_source_v1/SOURCE_FREEZE.json")]["pin"]==
            dict(bytes=1720,sha256="a665a33fd57f780b4bad27330d27c137bec1fecefb070e8995cd5a2ba9a38bb6")
        and pack["runtime_before"]==pack["runtime_after"] and pack["runtime_before"] is not None
        and set(pack["archive_members"])==set(pack["original_before"])|
            {"_provenance/ORIGINAL_H_STATUS.json","_provenance/ORIGINAL_ROOT_PREFIX_SCOPE.json"}
        and len(pack["archive_members"])==40 and pack["archive_uncompressed"]["bytes"]==19599360
        and pack["archive"]==reconciliation["archive"]
        and pm["schema"]=="hepta.pen-pair.receipt-pack-manifest.v1" and pm["passed"] is True
        and pm["original_H_exit_code"]==1 and pm["original_quality_passed"] is False
        and pm["files"]=={"RESULT.json":specs["reconciliation"]["pin"],
                          "ORIGINALS.tar.gz":reconciliation["archive"]},"accepted_whole_original_archive_provenance")
    for name in ("science_result","science_manifest","teacher_shard","teacher_receipt","test_receipt"):
        relative=str(Path(specs[name]["path"]).relative_to(SCIENCE))
        bio.require(pack["original_before"][relative]["pin"]==specs[name]["pin"]
            and pack["archive_members"][relative]==specs[name]["pin"],"same_consumed_originals_as_reconciliation")
    dm=json.loads(raws["data_manifest"]);cm=json.loads(raws["compile_manifest"])
    c=json.loads(raws["compile_result"]);sm=json.loads(raws["science_manifest"]);r=json.loads(raws["science_result"])
    bio.require(dm["schema"]=="hepta.pen-pair.data-manifest.v1" and dm["model_sha256"]==MODEL_PIN["sha256"]
        and dm["files"]["INFERENCE.json"]==DATA_PINS["inference"]
        and dm["files"]["DATA_RECEIPT.json"]==DATA_PINS["data_receipt"],"same_original_data_manifest")
    bio.require(c["schema"]=="hepta.pen-pair.compile-result.v1" and c["passed"] is True
        and c["first_error"] is None and not c["cleanup_errors"] and not c["python_cleanup"]
        and c["entry"]["source_freeze"]==BUILD_FREEZE and c["entry"]["entry_error"] is None
        and not c["entry"]["entry_cleanup"] and len(c["commands"])==4
        and all(x["complete"] is True for x in c["commands"]) and len(c["wire_cases"])==8
        and set(c["wire_cases"])==set(WIRE_NAMES) and cm["schema"]=="hepta.pen-pair.compile-manifest.v1"
        and cm["files"]["RESULT.json"]==specs["compile_result"]["pin"],"original_accepted_build_not_replayed")
    old_binary=c["execution_artifacts_after"]["inference"]
    bio.require(old_binary["path"]==str(BUILD/"execution_artifacts/inference")
        and old_binary=={k:c["artifacts"]["inference"]["execution_artifact"][k] for k in ("path","pin","metadata")}
        and old_binary["pin"]==cm["files"]["execution_artifacts/inference"],"teacher_original_binary_provenance")
    bio.require(r["schema"]=="hepta.pen-pair.science-result.v1" and r["completed"] is False
        and r["all_fixed_work_returned"] is True and r["quality_passed"] is False
        and r["first_error"] is None and not r["cleanup_errors"] and not r["byte_cleanup"]
        and r["entry"]["source_freeze"]==SCIENCE_FREEZE and r["entry"]["entry_error"] is None
        and len(r["entry"]["entry_cleanup"])==1
        and r["entry"]["entry_cleanup"][0]["stage"]=="Owner_output_inventory"
        and r["entry"]["entry_cleanup"][0]["message"]=="actual_Owner_receipt_full_join"
        and sm["schema"]=="hepta.pen-pair.science-manifest.v1" and sm["completed"] is False
        and sm["quality_passed"] is False and sm["files"]["RESULT.json"]==specs["science_result"]["pin"]
        and sm["files"]["teacher_00.jsonl"]==specs["teacher_shard"]["pin"],"preserve_original_failed_science_and_negative_quality")
    for old_entry in (c["entry"],r["entry"]):
        for path,item in old_entry["source_before"].items():
            bio.require(old_entry["source_after"][path]==item,"parent_source_first_last_full_join")
    for item in r["entry"]["extra_inputs_before"]:
        bio.require(r["entry"]["source_after"][item["path"]]=={k:item[k] for k in ("pin","metadata")},
                    "parent_entry_input_first_last_full_join")
    bio.require(r["numerical_epoch"]["snapshots"]["before"]["complete"] is True
        and r["numerical_epoch"]["snapshots"]["after"]["complete"] is True,"original_complete_numeric_epoch")
    for phase in ("teacher","test"):
        q=json.loads(raws[phase+"_receipt"]);closed_owner(q)
        old=r[phase];sink=old["sink"]
        joined=[x for x in rec["complete_phases"] if x["phase"]==phase]
        bio.require(old["completed"] is True and sink["complete"] is True and sink["first_error"] is None
            and sink["phase"]==phase and sink["records"]==(1280 if phase=="teacher" else 1024)
            and len(joined)==1 and joined[0]["rows"]==sink["records"]
            and joined[0]["reconstructed_stdout"]==sink["delivered_stdout_pin"]
            and q["argv"]==[old_binary["path"],"--stdin-sha256",old["request"]["sha256"]]
            and q["stdout_is_materialized_blob_stream"] is True
            and sink["delivered_stdout_pin"]==dict(bytes=q["observed_bytes"]["stdout"],sha256=q["observed_sha256"]["stdout"])
            and sink["footer"]["data_sha256"]==DATA_PINS["data_receipt"]["sha256"]
            and sink["footer"]["model_sha256"]==MODEL_PIN["sha256"],"actual_parent_native_prefix_and_original_owner")
    files=r["teacher"]["sink"]["files"]
    bio.require(len(files)==16 and files[0]==dict(name="teacher_00.jsonl",pin=specs["teacher_shard"]["pin"]),
                "whole_original_teacher_zero_shard")
    pairs=first_fit_pairs(raws["inference"]);rows=[];pos=0
    for i in range(4):
        end=raws["teacher_shard"].find(b"\n",pos)
        bio.require(end>=pos and end+1-pos<=16384,"four_complete_original_teacher_lines")
        line=raws["teacher_shard"][pos:end+1];pos=end+1
        bio.require(line.isascii(),"original_teacher_ASCII_words")
        v=json.loads(line)
        bio.require(v["schema"]=="hepta.pen-pair.native-row.v1" and v["phase"]=="teacher"
            and type(v["index"]) is int and v["index"]==i and v["input"]==pairs[i//2][i%2],
            "first_four_original_teacher_rows_match_first_two_fit_pairs")
        rows.append(line.decode("ascii"))
    record.update(accepted=True,original_science_exit_code=1,original_quality_passed=False,
        original_science_result=specs["science_result"],reconciliation=reconciliation,
        first_fit_pair_indices=[0,1],teacher_rows=[pin(x.encode("ascii")) for x in rows],
        teacher_prefix_bytes=pos,labels_decoded=0,calibration_pairs_decoded=0,test_pairs_decoded=0,
        remaining_inference_and_teacher_bytes="whole-file identity only",teacher_provenance_binary=old_binary)
    return dict(inputs=pairs,teacher_rows=rows,teacher_shard_sha256=specs["teacher_shard"]["pin"]["sha256"])

def parsed_stdout(raw,request,record,deadline):
    record.update(parsed_records=0,snapshots=[],routes=[],batch=None,parse_complete=False,parse_error=None)
    try:
        bio.require(len(raw)<=4*1024**2 and raw.endswith(b"\n"),"bounded_complete_live8_stdout")
        lines=raw.splitlines(keepends=True)
        bio.require(len(lines)==129 and all(len(x)<=16384 and x.endswith(b"\n") for x in lines),
                    "exact_129_bounded_original_records")
        used=[0]*15
        for index,line in enumerate(lines):
            bio.check_time(deadline);row=json.loads(line);record["parsed_records"]+=1
            if index<128:
                route=index//16;slot=index%16;pair,arm=divmod(route,4)
                bio.require(row["pair"]==pair and row["route"]==arm and row["route_name"]==ROUTES[arm],
                            "fixed_eight_route_order")
                if slot<15:
                    # Keep the actual complete original state in the retained stdout file.
                    record["snapshots"].append(dict(pair=pair,route=arm,index=slot,pin=pin(line)))
                    path=[0,1]*4+list(SUFFIX[arm])
                    action=None if slot==0 else "Refine("+str(path[slot-1])+")" if slot<=12 else "Emit("+str(slot-13)+")"
                    view=row["view"]
                    bio.require(row["schema"]=="hepta.pen-continuation.snapshot.v1" and row["index"]==slot
                        and row["action"]==action and view["last_error"] is None
                        and view["held"]==[0]*15,"actual_original_snapshot_position_and_no_unsettled_work")
                    if slot==14:
                        bio.require(view["paid_mask"]==3 and view["mode"]=="Complete","two_real_paid_outputs")
                        for j,x in enumerate(view["used"]):
                            bio.require(type(x) is int and 0<=x<=UPPER[j],"bounded_paid_operation_word")
                            used[j]+=x
                else:
                    record["routes"].append(row)
                    bio.require(row["schema"]=="hepta.pen-continuation.route-result.v1"
                        and row["start_attempted"] is True and row["start_failure"] is None
                        and row["snapshot_count"]==15 and row["first_error"] is None and row["done"] is True,
                        "one_completed_live_route_with_original_prefix")
            else:
                record["batch"]=row
                bio.require(row["schema"]=="hepta.pen-continuation.batch-result.v1"
                    and row["request_sha256"]==pin(request)["sha256"]
                    and row["data_sha256"]==DATA_PINS["data_receipt"]["sha256"]
                    and row["inference_sha256"]==DATA_PINS["inference"]["sha256"]
                    and row["model_sha256"]==MODEL_PIN["sha256"] and row["fit_pair_indices"]==[0,1]
                    and row["routes"]==8 and row["commutation_pairs"]==[0,1]
                    and row["preflight_complete"] is row["done"] is True and row["first_error"] is None
                    and row["observation_error"] is None and row["failed_start_control_unknown"] is False,
                    "complete_fixed_live8_batch")
                bio.require(row["known_used"]==used and row["unsettled_held"]==[0]*15
                    and row["normal_operation_upper"]==UPPER and all(0<=used[j]<=UPPER[j] for j in range(15))
                    and all(used[j]==UPPER[j] for j in range(15) if j not in (6,7,8))
                    and (row["control_observed_child_begins"],row["control_observed_child_refines"],
                         row["control_observed_child_emits"])==(16,96,16),"actual_16_begin_96_point_16_paid_Emit")
                bio.require(row["observations"]==dict(word_pairs=8808,integer_pairs=22844,boolean_gates=4722,
                    snapshot_attempts=120,snapshot_returns=120,teacher_points=12,live_teacher_points=64,
                    commutation_points=8),"frozen_native_comparison_work")
                bio.require(row["teacher_parse_rows"]==4 and row["teacher_parse_bytes_are_original"] is True
                    and row["model_load_calls"]==1 and row["model_load_gain_checks"]==48
                    and row["original_loader_gain_predicates"]==row["extra_loader_branch_audit_predicates"]==48
                    and type(row["model_load_softplus_exp"]) is int and 0<=row["model_load_softplus_exp"]<=48
                    and row["model_load_softplus_exp"]==row["model_load_softplus_ln1p"]
                    and row["model_loading_other_work_priced"] is False and row["physical_price"] is None
                    and row["quality_gain"] is None and row["critic_training"] is False
                    and row["replayed_teacher_forward"] is False and row["no_label_fields_in_request"] is True,
                    "unpriced_control_and_no_new_quality_or_fit_claim")
        record["parse_complete"]=True
    except BaseException as exc:
        record["parse_error"]=dict(type=type(exc).__name__,message=str(exc)[:2000])
        raise

def run(admitted,artifact,workspace,env,output,deadline,meter,record):
    record.update(started=False,complete=False,first_error=None,request=None,owner=None,comparison={})
    try:
        model_path=workspace/"codex-rs/hepta-neuron/fixtures/hcsn-pen-phase-v1.bin"
        p,model,meta=bio.read_file(model_path,deadline,10664,keep=True)
        bio.require(p==MODEL_PIN,"original_whole_PEN_model_in_new_workspace")
        record["model"]=dict(path=str(model_path),pin=p,metadata=meta)
        request=dict(schema="hepta.pen-pair.continuation-input.v1",phase="continuation",
            data_sha256=DATA_PINS["data_receipt"]["sha256"],inference_sha256=DATA_PINS["inference"]["sha256"],
            model=list(model),fit_pair_indices=[0,1],inputs=admitted["inputs"],
            teacher_shard_sha256=admitted["teacher_shard_sha256"],
            teacher_rows=admitted["teacher_rows"],
            teacher_row_sha256=[pin(x.encode("ascii"))["sha256"] for x in admitted["teacher_rows"]])
        raw=(json.dumps(request,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode("ascii")
        bio.require(len(raw)<=262144,"bounded_original_native_stdin")
        record["request"]=pin(raw);record["started"]=True
        streams,owner=checks.command([artifact["path"],"--stdin-sha256",pin(raw)["sha256"]],
            workspace/"codex-rs",env,output,"live_continuation8",deadline,60,4*1024**2,meter,
            stdin=raw,stderr_cap=65536)
        record["owner"]=owner
        bio.require(streams["stderr"]==b"","successful_native_has_no_error_record")
        parsed_stdout(streams["stdout"],raw,record["comparison"],deadline)
        batch=record["comparison"]["batch"]
        bio.require(batch["teacher_shard_sha256"]==request["teacher_shard_sha256"]
            and batch["teacher_row_sha256"]==request["teacher_row_sha256"],"exact_native_teacher_input_identity")
        record["complete"]=True
    except BaseException as exc:
        record["first_error"]=dict(type=type(exc).__name__,message=str(exc)[:2000])
        # The original Owner/checks retain raw failed stdout/stderr and closure receipts.
        if checks.OBSERVED and checks.OBSERVED[-1]["name"]=="live_continuation8":
            record["owner"]=checks.OBSERVED[-1]
        raise
