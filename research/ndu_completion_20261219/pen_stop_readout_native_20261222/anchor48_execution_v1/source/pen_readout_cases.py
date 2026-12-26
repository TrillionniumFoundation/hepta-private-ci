"""Eight fixed PNPS tests: original Owner; same-thread FENV and full integer word evidence."""
from pathlib import Path
from hashlib import sha256
import json
import re
import byte_inputs as bio
import worker_checks as checks

NAMES = [
    "policy::stop_readout::tests::pnps_wire_links_original_fit_and_all_parameter_domains",
    "policy::stop_readout::tests::pnps_feature_words_preserve_sum8_subnormal_ties_and_negative_zero",
    "policy::stop_readout::tests::pnps_three_heads_use_each_block_separate_arithmetic_and_lowest_tie",
    "policy::stop_readout::tests::pnps_risk_uses_nine_rows_per_output_feasibility_and_lowest_tie",
    "policy::stop_readout::tests::pnps_nonfma_overflow_and_reservation_failure_keep_prefix",
    "policy::stop_readout::tests::pnps_live_original_paid_pair_all_three_routes",
    "policy::stop_readout::tests::pnps_live_readout_failure_keeps_first_paid_emit",
    "policy::stop_readout::tests::pnps_packet_boundary_and_output_are_fixed_no_label_or_id"
]
OLD_WIRE = (
    "alternative_model_bytes_are_rejected","failed_prefix_serialization_keeps_the_first_error",
    "fixed_teacher_shape_is_admitted_without_forward","label_field_is_not_an_inference_input",
    "missing_teacher_row_is_rejected","outside_raw_coordinate_domain_is_rejected",
    "request_pin_is_not_self_declared","zero_data_identity_is_rejected",
)
ALL_NAMES = set(NAMES) | {"wire_tests::"+n for n in OLD_WIRE}
ENV_SCHEMA = "hepta.pen-stop-readout.fpenv.v1"
WORD_SCHEMA = "hepta.pen-stop-readout.word-comparison.v1"
STREAM_CAP = 1024**2
OBSERVED = dict(listing="not_run",actual_list_names=[],passed_cases=0,complete=False,
    records=[],cases=[dict(name=n,status="not_run",passed=False,first_error=None,
    partial_scan_error=None,record_indices=[]) for n in NAMES])

def integer(x,maximum):
    return type(x) is int and 0<=x<=maximum
def no_duplicates(pairs):
    out={}
    for key,value in pairs:
        bio.require(key not in out,"no_duplicate_saved_JSON_key");out[key]=value
    return out
def words(values,width=64):
    return [format(v,"08x" if width==32 else "016x") for v in values]

def expected_rows(index):
    if index==0: return [("fit_minimum",64,[0x3f7b993fe00d5376])]
    if index==1: return [
        ("sum8_f32",32,[0x3f800000,0x80000000,0,2,0x80000002,0x7dffffff,0x40000000,0x80000000]),
        ("sum8_f64",64,[0x3ff0000000000000,0x8000000000000000,0x4000000000000000,0x8000000000000000])]
    if index==2: return [("head_stop_"+str(stop),64,
        [0x4015000000000000 if c in (i+1,9) else 0 for c in range(10)])
        for i,stop in enumerate((4,6,8))]
    if index==3:
        scores=[0x3fb0000000000000,0x3fc0000000000000,0x3fe8000000000000,
            0x3fc0000000000000,0x3fd0000000000000,0x3fc0000000000000,
            0x3fe0000000000000,0x3fd0000000000000,0x3fd0000000000000]
        return [("risk_raw",64,scores),("risk_clipped",64,scores),
            ("risk_clip_signed_zero",64,[0x3fc0000000000000,0x8000000000000000,
                0x3ff0000000000000,0x3fc0000000000000,0,0x3ff0000000000000,
                0x3ff0000000000000,0x3ff0000000000000,0x3ff0000000000000])]
    if index==4: return [("separate_mul_add",64,[0]),("overflow_prefix",64,[0x7ff0000000000000])]
    if index==5:
        rows=[]
        for choice,classes in enumerate(((3,1),(2,2),(1,3))):
            rows.append(("original_paid_route_"+str(choice),32,None))
            rows.append(("new_paid_heads_route_"+str(choice),64,
                [0x3ff0000000000000 if c in (cls,9) else 0 for cls in classes for c in range(10)]))
        return rows
    return []

def snapshot(value):
    bio.require(type(value) is dict and set(value)=={"linux_tid","fe_round","mxcsr","control",
        "sticky_status","round","ftz","daz","exception_masks","compatible"},"exact_fpenv_snapshot")
    bio.require(type(value["linux_tid"]) is int and value["linux_tid"]>0 and
        type(value["fe_round"]) is int and value["fe_round"]==0 and
        integer(value["mxcsr"],65535),"actual_thread_RNE_integer_fields")
    x=value["mxcsr"]
    bio.require(value["control"]==x&0xffc0==0x1f80 and value["sticky_status"]==x&0x003f and
        value["round"]==x&0x6000==0 and value["ftz"]==x&0x8000==0 and
        value["daz"]==x&0x0040==0 and value["exception_masks"]==x&0x1f80==0x1f80 and
        value["compatible"] is True,"RNE_FTZ_DAZ_masks_computed_from_actual_MXCSR")
    return value

def validate(index,records):
    expected=expected_rows(index);short=NAMES[index].split("::")[-1]
    bio.require(len(records)==len(expected)+2,"exact_two_fpenv_plus_fixed_word_rows")
    before,after=records[0]["record"],records[-1]["record"]
    common={"schema","phase","label","snapshot","body_started","first_error","work","physical_price"}
    bio.require(set(before)==common and set(after)==common|{"body_complete","same_tid","same_controls",
        "sticky_status_changed"},"exact_before_after_schema")
    for phase,value,calls in (("before",before,1),("after",after,2)):
        bio.require(value["schema"]==ENV_SCHEMA and value["phase"]==phase and value["label"]==short and
            value["first_error"] is None and value["physical_price"] is None and
            value["work"]==dict(samples=calls,gettid_calls=calls,fegetround_calls=calls,stmxcsr_calls=calls),
            "fixed_fpenv_record_and_actual_call_count")
        snapshot(value["snapshot"])
    b,a=before["snapshot"],after["snapshot"]
    bio.require(before["body_started"] is False and after["body_started"] is after["body_complete"] is True
        and after["same_tid"] is after["same_controls"] is True and
        a["linux_tid"]==b["linux_tid"] and a["fe_round"]==b["fe_round"] and a["control"]==b["control"] and
        after["sticky_status_changed"] is (a["sticky_status"]!=b["sticky_status"]),
        "actual_test_thread_unchanged_controls_sticky_recorded_separately")
    pairs=0
    for saved,(label,width,fixed) in zip(records[1:-1],expected):
        r=saved["record"]
        bio.require(type(r) is dict and set(r)=={"schema","label","width","actual","expected","equal"}
            and r["schema"]==WORD_SCHEMA and r["label"]==label and type(r["width"]) is int
            and r["width"]==width and r["equal"] is True,"fixed_word_comparison_record")
        count=20 if fixed is None else len(fixed)
        for side in ("actual","expected"):
            bio.require(type(r[side]) is list and len(r[side])==count and
                all(type(w) is str and re.fullmatch("[0-9a-f]{"+str(width//4)+"}",w)
                    for w in r[side]),"complete_fixed_width_words")
        bio.require(r["actual"]==r["expected"],"bitwise_actual_expected_equal")
        if fixed is not None:
            bio.require(r["expected"]==words(fixed,width),"independent_fixed_integer_words")
        else:
            bio.require(index==5 and width==32 and all((int(w,16)>>23)&255!=255 for w in r["actual"]),
                "finite_original_paid_reference_words")
        pairs+=count
    for row in records: row["accepted"]=True
    return pairs

def capture(raw,index,row,deadline,*,complete):
    bio.require(len(raw)<=STREAM_CAP,"one_MiB_original_test_stdout")
    lines=raw.decode("utf-8").splitlines(keepends=True)
    bio.require(len(lines)<=1024,"bounded_test_stdout_lines")
    clean=[];records=[]
    for line in lines:
        bio.check_time(deadline);at=line.find("{")
        if at<0: clean.append(line);continue
        prefix,body=line[:at],line[at:].rstrip("\r\n")
        bio.require(prefix in ("","test "+row["name"]+" ... ") and len(body.encode())<=16384
            and len(records)<16,"exact_harness_prefix_and_record_caps")
        value=json.loads(body,object_pairs_hook=no_duplicates,
            parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite_JSON_constant")))
        saved=dict(case=row["name"],pin=dict(bytes=len(body.encode()),sha256=sha256(body.encode()).hexdigest()),
            record=value,accepted=False)
        OBSERVED["records"].append(saved);records.append(saved)
        row["record_indices"].append(len(OBSERVED["records"])-1)
        clean.append(prefix)
    if complete:
        row["word_pairs"]=validate(index,records)
        text="".join(clean)
        actual=re.findall(r"(?m)^test ([^\r\n]+) \.\.\.\s*ok$",text)
        row["actual_names"]=actual
        bio.require(actual==[row["name"]] and re.search(r"(?m)^running 1 test$",text) is not None and
            re.search(r"(?m)^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 15 filtered out;",text),
            "one_actual_pass_no_empty_or_ignored_test")
    return records

def run(artifact,workspace,env,output,deadline,meter,state):
    state.update(OBSERVED)
    state["listing"]="started"
    streams,_=checks.command([artifact["path"],"--list"],workspace/"codex-rs",env,output,
        "pnps8_list",deadline,10,STREAM_CAP,meter)
    text=streams["stdout"].decode("utf-8")
    names=[line[:-6] for line in text.splitlines() if line.endswith(": test")]
    state["actual_list_names"]=names
    bio.require(len(names)==16 and len(set(names))==16 and set(names)==ALL_NAMES and
        re.search(r"(?m)^16 tests, 0 benchmarks$",text),"exact_sixteen_inventory_only_eight_new_run")
    bio.require(streams["stderr"]==b"","no_list_stderr")
    state["listing"]="completed"
    for index,row in enumerate(state["cases"]):
        name="pnps8_case"+str(index+1);row["status"]="started";returned=False
        try:
            streams,item=checks.command([artifact["path"],row["name"],"--exact","--nocapture",
                "--test-threads=1"],workspace/"codex-rs",env,output,name,deadline,30,STREAM_CAP,meter)
            returned=True
            capture(streams["stdout"],index,row,deadline,complete=True)
            bio.require(streams["stderr"]==b"","no_successful_test_stderr")
            row.update(status="completed",passed=True,command=name,stdout_pin=item["stdout_pin"])
            state["passed_cases"]+=1
        except BaseException as exc:
            row["status"]="incomplete";row["first_error"]=dict(type=type(exc).__name__,message=str(exc)[:2000])
            if not returned:
                try:
                    raw=bio.raw_file(output/(name+".stdout.bin"),deadline,STREAM_CAP)
                    capture(raw,index,row,deadline,complete=False)
                except BaseException as tail:
                    row["partial_scan_error"]=dict(type=type(tail).__name__,message=str(tail)[:2000])
            raise
    bio.require(state["passed_cases"]==8 and len(checks.OBSERVED)==10 and
        all(r["complete"] is True for r in checks.OBSERVED),"compile_list_eight_original_Owners_closed")
    bio.require(sum(r["word_pairs"] for r in state["cases"])==192 and
        len(state["records"])==33,"all_192_word_pairs_and_16_same_thread_samples")
    state["complete"]=True
