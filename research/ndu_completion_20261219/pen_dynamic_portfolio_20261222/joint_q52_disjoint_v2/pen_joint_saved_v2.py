"""Thin saved-data V2 consumer. Original Reader/Epoch belongs to the outer.
No filesystem/process, model, HEADS prediction, exp/log or UJI/test access.
The allowed label projection is a source input containing historical B and CAL;
only disjoint B labels enter fitting. CALIBRATION bytes are read after internal pass.
"""
import math
import struct
from fractions import Fraction
import numpy as np
import pen_dynamic_joint_v2 as core
import pen_dynamic_two_stage as original
import pen_stop_readout as heads
from pen_pair_verify import point, words
from pen_backoff_saved_inputs import loads
from pen_constrained_backoff import canonical, pin, gate

need=core.need
STAGE_ORDER=("J_STAGE64.bin","J_STAGE46.bin","J_STAGE44.bin","JOINT_DYNAMIC.bin")
OUTPUT_CAPS={"FAMILY.json":16384,"PROJECTION.json":131072,
    "J_STAGE64.bin":18152,"J_STAGE46.bin":18152,"J_STAGE44.bin":18152,
    "JOINT_DYNAMIC.bin":54112,"FIT.json":4194304,"INTERNAL_VALIDATION.json":524288,
    "CALIBRATION.json":2097152,"ADOPTION.json":65536}
PROJECTION_PIN=dict(bytes=62100,sha256="098562723c37a5dc0a139a274d9528a9670dd4a95d8604d098d2e42d52931375")
PARENT_PINS={
    "parent/FIT.json":dict(bytes=479347,sha256="9b342118586a19b4416895e4c206f944b36cf8b5081bd166b4802256f2dfed7d"),
    "parent/CALIBRATION.json":dict(bytes=385838,sha256="e0616a4a1e0ef198cfcc3c88e30a3f1b9270a2dc8001b9b44eabecf3d98d213e"),
    "parent/RESULT.json":dict(bytes=1272356,sha256="a5c9c046e14133f42d8955edaf34ebfd98cb5b8c70e235b6f271bd1e11eb2877")}
EXPECTED_ATOMS=[
    dict(argument=[-5,2],interval=dict(denominator_power=160,
        lo="119967359889133002047987415323700652923298582896",
        hi="119967359889133002047987415323700652923298587032")),
    dict(argument=[-5,1],interval=dict(denominator_power=160,
        lo="9847520571412253989342363964672451682879684652",
        hi="9847520571412253989342363964672451682879684995"))]

def write(write_once,name,value,work,checkpoint,binary=False):
    need(name in OUTPUT_CAPS and not any(x["name"]==name for x in work["writes"]),
         "one_fixed_joint_output")
    raw=value if binary else canonical(value)
    need(type(raw) is bytes and 0<len(raw)<=OUTPUT_CAPS[name],"joint_output_cap:"+name)
    r=dict(name=name,pin=pin(raw),returned=False);work["writes"].append(r);checkpoint()
    need(write_once(name,raw,OUTPUT_CAPS[name])==r["pin"],"joint_durable_full_readback:"+name)
    r["returned"]=True;checkpoint();return dict(r["pin"])

def array_pin(value):
    need(type(value) is np.ndarray and value.flags.c_contiguous,"C_projection")
    return dict(shape=list(value.shape),dtype=value.dtype.str,payload=pin(value.tobytes()))

def head_classes(records,n,old,work):
    """Recheck saved ten-score argmax; never evaluate a new head."""
    need(type(records) is list and len(records)==4*n,"all_saved_hybrid_head_records")
    table={}
    for r in records:
        k=(r["pair"],r["side"],r["stop"])
        need(k not in table and type(k[0]) is int and 0<=k[0]<n
             and k[1] in (0,1) and k[2] in (4,6)
             and type(r["score_words"]) is list and len(r["score_words"])==10,
             "unique_saved_head_key")
        values=[]
        for w in r["score_words"]:
            need(type(w) is str and len(w)==16 and set(w)<=set("0123456789abcdef"),
                 "saved_head_F64_word")
            v=struct.unpack("<d",bytes.fromhex(w))[0]
            need(math.isfinite(v),"finite_saved_head_word")
            values.append(v);work["head_score_words"]+=1
        best=0
        for j in range(1,10):
            work["head_argmax_comparisons"]+=1
            if values[j]>values[best]:best=j
        need(type(r["selected"]) is int and best==r["selected"],"saved_head_argmax_exact")
        table[k]=best
    out=np.empty((n,3,2),dtype="u1")
    for i in range(n):
        for a,(l,r) in enumerate(((8,4),(6,6),(4,8))):
            for side,stop in enumerate((l,r)):
                out[i,a,side]=old[i,side,2] if stop==8 else table[(i,side,stop)]
    return out

def validate_row(row,index,book):
    need(row["phase"]=="teacher" and row["index"]==index
         and type(row["input"]) is list and len(row["input"])==16
         and all(type(x) is int and 0<=x<=100 for x in row["input"]),
         "selected_original_digit_identity")
    r=row["receipt"]
    need(r["done"] is True and r["first_error"] is None and r["begin_attempts"]==3
         and r["class_comparisons"]==27 and len(r["completed"])==3,
         "selected_three_original_paid_sessions")
    state=[];classes=[];common=None
    for saved,k in zip(r["completed"],(4,6,8)):
        need(saved["stop"]==k,"original_stop_order")
        cw=words(saved["common_four"],96)
        if common is None:common=cw
        need(cw==common,"same_observed_common_four")
        used,cls=point(saved["final_view"],row["input"],k,saved["logits"],book)
        need(cls==saved["predicted_class"],"original_paid_saved_class")
        s=saved["final_view"]["state"]
        current=[v for key in ("voltage","filtered","sum","last") for v in s[key]]
        need(k!=4 or current==common,"paid_stop4_preserves_common_state")
        state.append(current);classes.append(cls)
        book["original_paid_used"]=[a+b for a,b in zip(book["original_paid_used"],used)]
    need(r["current"]==r["completed"][-1]["final_view"],"original_last_session_retained")
    book["selected_rows"]+=1
    return row["input"],state,classes

def project_range(start,count,read_file,cache,checkpoint,work,source_rows=None):
    need((start,count) in ((512,512),(1024,256)),"only_B_or_CAL_digits")
    work.update(selected_rows=0,JSON_rows=0,saved_class_comparisons=0,
        original_paid_used=[0]*15,rows=[],feature_work=original.fresh_work())
    raw=np.empty((count,16),dtype="u1");states=np.empty((count,3,96),dtype="<u4")
    old=np.empty((count,3),dtype="u1")
    for shard in range(start//80,(start+count-1)//80+1):
        name=f"science/teacher_{shard:02}.jsonl"
        payload=cache.pop(name,None)
        if payload is None:payload=read_file(name)
        lines=payload.splitlines(keepends=True)
        need(len(lines)==80 and all(s.endswith(b"\n") and 0<len(s)<=16384 for s in lines),
             "original_full80_line_shard")
        if start==512 and shard==12:cache[name]=payload
        lo=max(start,80*shard);hi=min(start+count,80*(shard+1))
        for index in range(lo,hi):
            checkpoint();line=lines[index-80*shard];work["JSON_rows"]+=1
            row=loads(line);i=index-start
            x,s,c=validate_row(row,index,work);raw[i]=x;states[i]=s;old[i]=c
            row_pin=pin(line)
            if source_rows is not None:
                p=source_rows[i]
                need(p["name"]==name and p["row"]==index-80*shard
                     and p["raw_line_including_LF"]==row_pin,"Root_CAL_row_projection_join")
            work["rows"].append(dict(index=index,shard=name,row=index-80*shard,pin=row_pin))
    n=count//2
    raw=raw.reshape(n,2,16);states=states.reshape(n,2,3,96);old=old.reshape(n,2,3)
    features={}
    for stage in core.STAGES:
        checkpoint()
        features[stage]=np.ascontiguousarray(
            [original._features(raw[i],states[i],stage,work["feature_work"]) for i in range(n)],
            dtype="<f8")
    need(work["selected_rows"]==work["JSON_rows"]==count,"all_selected_rows_once")
    return raw,states,old,features

def labels_from(rows,start,n):
    need(type(rows) is list and len(rows)==n and
         all(r["global_pair"]==start+i and type(r["labels"]) is list and len(r["labels"])==2
             and all(type(x) is int and 0<=x<=9 for x in r["labels"]) for i,r in enumerate(rows)),
         "allowed_label_global_pair_domain")
    return np.ascontiguousarray([r["labels"] for r in rows],dtype="u1")

def evaluate_cal(features,classes,read_labels,bundle,lower,upper,checkpoint,work):
    work.update(completed=False,arithmetic=core.fresh_work(),predictions=[],
        quality=dict(vertex_rows=0,coefficient_terms=0,error_terms=0),static_gates=[],label_calls=0)
    need(set(features)==set(core.STAGES),"all_three_CAL_feature_views")
    for stage in core.STAGES:heads.array(features[stage],(128,224),"<f8")
    heads.array(classes,(128,3,2),"u1");weights=core.Dynamic(bundle,work["arithmetic"]);arms=[]
    for i in range(128):
        checkpoint();row=weights.decide_saved(features,i,work["arithmetic"])
        arms.append(row["arm"]);work["predictions"].append(row)
    work["label_calls"]+=1;labels=read_labels();heads.array(labels,(128,2),"u1")
    need(bool((labels<=9).all()) and bool((classes<=9).all()),"CAL_digit_range")
    def errors(a):
        return [[int(classes[i,k,j]!=labels[i,j]) for j in range(2)] for i,k in enumerate(a)]
    static={a:errors([a]*128) for a in range(3)};eligible=[2]
    for a in (0,1):
        q=gate(static[2],static[a],lower,upper,checkpoint,work["quality"])
        work["static_gates"].append(dict(arm=a,gate=q))
        if q["errors_nonincrease"]:eligible.append(a)
    def upper_moment(a):
        values=[upper[2-sum(e)] for e in static[a]]
        return (511*sum(values)+128*max(values))/(512*128)
    comparator=min(eligible,key=lambda a:(upper_moment(a),a))
    actual=errors(arms)
    qs=gate(static[comparator],actual,lower,upper,checkpoint,work["quality"])
    qa=gate(static[2],actual,lower,upper,checkpoint,work["quality"])
    need(work["arithmetic"]["predictions"]==work["arithmetic"]["prediction_returns"]==256,
         "one_fixed_CAL_two_stage_routing")
    work["completed"]=True
    return dict(schema="hepta.pen-dynamic.joint-disjoint-CAL.v2",candidate=pin(bundle),
        candidate_arms=arms,static_comparator=comparator,eligible_static=sorted(eligible),
        candidate_vs_static=qs,candidate_vs_anchor48=qa,adopted=qs["quality_passed"] and qa["quality_passed"],
        original_static_and_gate_unchanged=True,candidate_count=1,threshold_search=False,
        historical_CAL_exposed=True,statistical_confidence=None,native_actual=None,UJI_actual=None)

def run_saved_joint(read_saved,write_once,*,input_pins,allowed_projection_raw,head_raw,
                    checkpoint,work):
    need(type(work) is dict and not work and callable(read_saved) and callable(write_once)
         and callable(checkpoint),"one_fresh_saved_joint_run")
    work.update(phase="family",completed=False,first_error=None,writes=[],reads=[],
        B_projection={},CAL_projection={},head_words=dict(head_score_words=0,head_argmax_comparisons=0),
        fit_work={},internal_work={},cal_work={},new_model_calls=0,new_head_calls=0,new_Owner_calls=0,
        new_exp_calls=0,new_log_calls=0,test_reads=0,UJI_reads=0)
    report=dict(schema="hepta.pen-dynamic.joint-saved-result.v2",status="started",
        original_dynamic_cal_adopted=False,original_science_H_exit1_preserved=True,
        calibration_adopted=None,internal_passed=None,fit=None,internal=None,calibration=None,
        adoption=None,population_confidence=None,complete_physical_cost_passed=None,UJI_evaluation=None)
    work["report_prefix"]=report
    def read(name):
        need(name in input_pins and not any(r["name"]==name for r in work["reads"])
             and len(work["reads"])<13,"one_fixed_saved_payload_read")
        p=input_pins[name];r=dict(name=name,pin=p,returned=False);work["reads"].append(r);checkpoint()
        raw,obs=read_saved(name,p,p["bytes"])
        need(type(raw) is bytes and pin(raw)==p,"whole_saved_joint_input:"+name)
        r.update(returned=True,observation=obs);checkpoint();return raw
    def freeze(name,raw):
        if name in STAGE_ORDER:
            prior=[r for r in work["writes"] if r["name"] in STAGE_ORDER]
            need(len(prior)<4 and name==STAGE_ORDER[len(prior)] and all(r["returned"] for r in prior),
                 "only_durable_preceding_stages")
        return write(write_once,name,raw,work,checkpoint,True)
    try:
        need(pin(allowed_projection_raw)==PROJECTION_PIN
             and pin(head_raw)==dict(bytes=14168,sha256=core.HEAD_SHA),"fixed_allowed_projection_and_HEADS")
        heads.StopHeads(head_raw,core.DATA_SHA) # full parameter validation, zero predictions
        allowed=loads(allowed_projection_raw)
        need(allowed["schema"]=="hepta.root.pen-dynamic.diagnostic-allowed-projection.v1"
             and allowed["source_actual_commit"]=="302516f78b3cc9cb4deabade12fa734b3e8a6047"
             and len(allowed["B"])==256 and len(allowed["cal"])==128,"Root_allowed_B_CAL_projection")
        need(all(input_pins[n]==p for n,p in PARENT_PINS.items()),"original_parent_exact_inputs")
        write(write_once,"FAMILY.json",dict(contract_sha256=core.CONTRACT_SHA,
            selected_profile="exact-F64-Fraction-simplex-Hamilton-Q52",suffix=[256,384],
            root=[384,448],internal=[448,512],one_CAL_if_internal_pass=True,
            head=pin(head_raw),allowed_projection=PROJECTION_PIN,
            labels_physically_in_source=True,labels_used_in_fit_only_B_first192=True,
            original_failure_preserved=True,UJI_actual=None),work,checkpoint)
        work["phase"]="accepted_parent_inputs"
        parent_result=loads(read("parent/RESULT.json"));fit=loads(read("parent/FIT.json"))
        need(parent_result["schema"]=="hepta.pen-dynamic.saved-execution-result.v1"
             and parent_result["execution_passed"] is True and parent_result["first_error"] is None
             and not parent_result["cleanup_errors"]
             and parent_result["consumer"]["status"]=="cal_rejected_parked"
             and parent_result["consumer"]["calibration_adopted"] is False
             and parent_result["consumer"]["fit"]==PARENT_PINS["parent/FIT.json"]
             and parent_result["consumer"]["calibration"]==PARENT_PINS["parent/CALIBRATION.json"],
             "original_H0_negative_CAL_preserved")
        c=parent_result["consumer"]
        need(c["inherited_exp_atoms"]==EXPECTED_ATOMS and c["inherited_exp_work"]["completed"] is True
             and c["inherited_exp_work"]["reward_moment_exp_returned"]==2,"two_actual_exp160_atoms")
        lower=[Fraction(1)]+[Fraction(int(a["interval"]["lo"]),1<<160) for a in EXPECTED_ATOMS]
        upper=[Fraction(1)]+[Fraction(int(a["interval"]["hi"]),1<<160) for a in EXPECTED_ATOMS]
        report["inherited_exp_atoms"]=EXPECTED_ATOMS;report["parent_RESULT"]=PARENT_PINS["parent/RESULT.json"]
        need(fit["schema"]=="hepta.pen-dynamic.fit-bundle.v1" and fit["global_pair_offset"]==256
             and fit["global_digit_offset"]==512 and fit["HEADS"]==pin(head_raw)
             and fit["fit"]["target_words"]==list(core.TARGET_WORDS)
             and fit["work"]["completed"] is True,"same_final_HEADS_original_B")
        work["phase"]="fixed_B_saved_projection";cache={}
        raw,states,old,features=project_range(512,512,read,cache,checkpoint,work["B_projection"])
        need(pin(raw.tobytes())==fit["fit"]["raw_inputs_payload"]
             and pin(states.tobytes())==fit["fit"]["states_payload"],"complete_original_B_state_identity")
        classes=head_classes(fit["work"]["head_records"],256,old,work["head_words"])
        need(classes.tolist()==fit["fit"]["classes"],"saved_hybrid_classes_to_actual_FIT")
        core.check_features(features)
        labels=labels_from(allowed["B"],256,256)
        need(pin(labels.tobytes())==fit["fit"]["labels_payload"],"whole_B_labels_to_actual_FIT")
        projection=dict(B=dict(raw=array_pin(raw),states=array_pin(states),classes=array_pin(classes),
                               features={str(k):array_pin(v) for k,v in features.items()}),
            selected_digits=[512,1024],full_shards=[6,7,8,9,10,11,12],
            unselected_rows_not_used=True,source_label_projection_contains_historical_CAL=True,
            no_post_Emit_restore=True,new_HEADS_predictions=0)
        report["projection"]=write(write_once,"PROJECTION.json",projection,work,checkpoint)
        work["phase"]="three_disjoint_fits"
        bundle,fit_report=core.fit_once(features,classes[:192].copy(order="C"),
            labels[:192].copy(order="C"),checkpoint,freeze,work["fit_work"])
        report["fit"]=write(write_once,"FIT.json",dict(fit=fit_report,work=work["fit_work"]),work,checkpoint)
        work["phase"]="internal64"
        internal=core.screen_internal(features,classes[192:].copy(order="C"),
            lambda:labels[192:].copy(order="C"),bundle,pin(bundle),lower,upper,
            checkpoint,freeze,work["internal_work"])
        report["internal"]=[r["pin"] for r in work["writes"] if r["name"]=="INTERNAL_VALIDATION.json"][0]
        report["internal_passed"]=internal["passed"]
        if internal["passed"]:
            work["phase"]="one_historical_CAL_admission"
            cal=loads(read("parent/CALIBRATION.json"))
            need(cal["schema"]=="hepta.pen-dynamic.cal-bundle.v1" and cal["calibration"]["adopted"] is False
                 and cal["work"]["completed"] is True,"preserved_original_negative_CAL")
            source_rows=[r for pair in allowed["cal"] for r in pair["source_rows"]]
            cr,cs,co,cf=project_range(1024,256,read,cache,checkpoint,work["CAL_projection"],source_rows)
            need(co[:,:,2].tolist()==[r["old_stop8_classes"] for r in allowed["cal"]],
                 "Root_original_CAL_stop8_classes")
            cc=head_classes(cal["work"]["head_records"],128,co,work["head_words"])
            work["phase"]="frozen_one_CAL_evaluation"
            q=evaluate_cal(cf,cc,lambda:labels_from(allowed["cal"],512,128),bundle,
                           lower,upper,checkpoint,work["cal_work"])
            report["calibration"]=write(write_once,"CALIBRATION.json",
                dict(calibration=q,work=work["cal_work"]),work,checkpoint)
            report["calibration_adopted"]=q["adopted"]
            report["status"]="CAL_adopted_native_pending" if q["adopted"] else "CAL_rejected_parked"
        else:
            report["status"]="internal_rejected_parked"
            need(not any(r["name"]=="parent/CALIBRATION.json" or r["name"] in
                 [f"science/teacher_{k:02}.jsonl" for k in (13,14,15)] for r in work["reads"]),
                 "internal_rejection_stops_additional_CAL_file_reads")
        report["adoption"]=write(write_once,"ADOPTION.json",dict(candidate=pin(bundle),
            internal_passed=report["internal_passed"],calibration_adopted=report["calibration_adopted"],
            status=report["status"],candidate_count=1,refit=False,new_native_format_required=True,
            UJI_actual=None,original_negative_CAL_unchanged=True),work,checkpoint)
        expected=13 if internal["passed"] else 9
        need(len(work["reads"])==expected and all(r["returned"] for r in work["reads"])
             and len(work["fit_work"]["fits"])==3 and all(x["ridge"]["completed"] for x in work["fit_work"]["fits"])
             and work["fit_work"]["arithmetic"]["predictions"]==128
             and work["internal_work"]["arithmetic"]["predictions"]==128,
             "exact_finite_saved_joint_completion")
        report["core_completed"]=True;work["completed"]=True;return report
    except BaseException as exc:
        if work["first_error"] is None:
            work["first_error"]=dict(phase=work["phase"],type=type(exc).__name__,message=str(exc)[:2000])
        report["status"]="failed";raise
