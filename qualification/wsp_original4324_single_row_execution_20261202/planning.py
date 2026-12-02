"""One frozen row and one represented beta; no full model or owner calls."""
from pathlib import Path
from fractions import Fraction as F
import copy
import json
import os
import resource
import struct
import sys
import time
import traceback

CPU0=time.process_time()
CHILD0=resource.getrusage(resource.RUSAGE_CHILDREN)
WALL0=time.monotonic()

import numpy as np
import inputs as inp
import plan_math as mathcore
import execution_io as runio

IMPORT_CPU=time.process_time()-CPU0
IMPORT_WALL=time.monotonic()-WALL0
PARTIAL_PROFILE="hepta.original4324.analytic-single-row.partial-research.v1"


class ScientificStop(Exception):
    def __init__(self,status,detail):
        self.status=status;self.detail=detail


def save_arrays(path,**arrays):
    with Path(path).open("xb") as f:
        np.savez_compressed(f,**arrays);f.flush();os.fsync(f.fileno())


def counter_expectation(phase,n):
    result={key:0 for key in ("hidden_dot_requested","hidden_dot_returned","hidden_affine_additions",
        "tanh_requested","tanh_returned","head_dot_requested","head_dot_returned",
        "head_bias_additions","parameter_bias_additions","sigmoid_requested","sigmoid_returned")}
    if phase=="hidden":
        for key in ("hidden_dot_requested","hidden_dot_returned","hidden_affine_additions","tanh_requested","tanh_returned"):
            result[key]=n
    elif phase=="readouts":
        for key in ("head_dot_requested","head_dot_returned","head_bias_additions"):result[key]=8*n
        result["parameter_bias_additions"]=3
        result["sigmoid_requested"]=result["sigmoid_returned"]=2*n
    else:
        assert phase=="bias"
        result["head_bias_additions"]=3*n;result["parameter_bias_additions"]=3
        result["sigmoid_requested"]=result["sigmoid_returned"]=n
    return result


def phase_input(out,label,rows,operation,data,protocol,budget):
    path=out/(label+".input.jsonl")
    import hashlib
    hasher=hashlib.sha256();count=0;size=0
    with path.open("xb") as f:
        for value in rows:
            if count%1024==0:budget.check()
            raw=(json.dumps(value,separators=(",",":"),allow_nan=False)+"\n").encode()
            assert len(raw)<=4096
            f.write(raw);hasher.update(raw);count+=1;size+=len(raw)
        f.flush();os.fsync(f.fileno())
    assert count==59256 and size<=128*1024*1024
    spec={"profile":PARTIAL_PROFILE,
        "expected_implementation_sha256":protocol["runtime"]["binaries"]["partial"]["implementation_sha256"],
        "checkpoint_json":data["checkpoint_raw"].decode(),
        "expected_checkpoint_sha256":inp.sha(data["checkpoint_raw"]),
        "declared_trace_manifest_sha256":data["snapshot"]["manifest"]["sha256"],
        "input_sha256":hasher.hexdigest(),"expected_rows":count,"operation":operation}
    spec_path=out/(label+".spec.json");inp.write_json(spec_path,spec)
    assert spec_path.stat().st_size<=4*1024*1024
    return spec_path,path,spec,{"spec":{"sha256":runio.file_hash(spec_path),"bytes":spec_path.stat().st_size},
        "input":{"sha256":hasher.hexdigest(),"bytes":size}}


def read_phase(path,spec,data,consume,budget):
    n=59256;summary=None;header=None;count=0
    with path.open("rb") as f:
        for line in f:
            assert line.endswith(b"\n") and len(line)<=65536
            value=inp.loads(line)
            if header is None:
                assert value["kind"]=="header";header=value
                for key in ("profile","checkpoint_sha256","declared_trace_manifest_sha256",
                            "input_sha256","expected_rows","operation"):
                    expected=spec["expected_checkpoint_sha256"] if key=="checkpoint_sha256" else spec[key]
                    assert header[key]==expected,key
                assert header["implementation_sha256"]==spec["expected_implementation_sha256"]
                assert header["external_captured_inputs_are_planning_data"] is True
                assert header["causal_state_or_value_authenticated"] is False and header["artifact_or_effect_authority"] is False
                continue
            assert summary is None,"trailing output after summary"
            if value["kind"]=="complete":
                summary=value;continue
            assert count<n and value["key"]==data["keys"][count]
            assert value["kind"]==spec["operation"]["phase"]
            if count%1024==0:budget.check()
            consume(count,value)
            count+=1
    assert count==n and summary is not None
    assert summary["status"] in ("PARTIAL_CALCULATION_COMPLETE","PARTIAL_CALCULATION_COMPLETE_BASELINE_MISMATCH")
    assert summary["rows_requested"]==summary["rows_returned"]==summary["parsed_rows"]==summary["expected_rows"]==n
    assert summary["actual_partial_primitive_counts"]==counter_expectation(spec["operation"]["phase"],n)
    assert all(type(summary[k]) is int and summary[k]>=0 for k in ("baseline_head_word_mismatches","baseline_score_word_mismatches","baseline_action_mismatches"))
    assert summary["full_encoder_calls"]==0 and summary["effect_authority"] is False
    return header,summary


def actual_beta_zero_influence(data,zero_scores,selection,budget):
    limit=F(float(selection["selected_interference_upper"]))
    maximum=F(0);witness=None;violations=0;tested=0
    for s in range(len(zero_scores)):
        if s%128==0:budget.check()
        for i in range(3):
            if not data["legal"][s,i+1]:continue
            tested+=1
            difference=abs(F(float(zero_scores[s,i+1]))-F(float(data["scores"][s,i+1])))
            if difference>maximum:maximum=difference;witness={"state":data["keys"][s],"action":i+1}
            if difference>limit:violations+=1
    return {"pass":violations==0,"violations":violations,"exact_rows":tested,
        "maximum_absolute_difference_exact":str(maximum),"certified_limit_exact":str(limit),
        "maximum_difference_witness":witness,"comparison_arithmetic":"exact Fraction of actual source-bound native F64 words"}


def materialize(data,row,beta,bias_words,out,protocol):
    original=data["original_words"];checkpoint=copy.deepcopy(data["checkpoint"]);net=checkpoint["network"]
    net["w1"][row]=[0.0]*85;net["w1"][row][83]=2.0;net["b1"][row]=-1.0
    net["w2"][3]=[0.0]*48;net["w2"][3][row]=2.0;net["b2"][3]=0.0
    native_bias=inp.values(bias_words,3)
    for head in range(3):
        expected=float(data["checkpoint"]["network"]["b2"][head])+beta
        assert struct.pack("<d",expected)==native_bias[head].tobytes()
        net["b2"][head]=float(native_bias[head])
    words=inp.network_words(checkpoint)
    assert np.all(np.abs(words)<=1e6)
    changed=np.flatnonzero(original.view("<u8")!=words.view("<u8"))
    allowed=set(range(row*85,(row+1)*85))|{4080+row}|set(range(4272,4320))|set(range(4320,4324))
    assert set(changed)<=allowed and len(changed)<=138
    for name in set(checkpoint)-{"network"}:
        assert checkpoint[name]==data["checkpoint"][name]
    norms=inp.loads(inp.pin(Path(data["snapshot"]["norm_root"])/"execution_v1/RESULT.json",
            protocol["norm_screen"]["result_sha256"]))
    partitions={"body":list(range(4128)),"Q":list(range(4128,4272))+list(range(4320,4323)),
                "belief":list(range(4272,4320))+[4323]}
    differences=[F(float(new))-F(float(old)) for old,new in zip(original,words)]
    exact=sum((x*x for x in differences),F(0))
    radius=inp.values(protocol["norm_screen"]["joint_radius_le_hex"],1)[0]
    assert exact<=F(float(radius))**2
    proof={"joint_squared_exact":str(exact),"radius_f64_le_hex":radius.tobytes().hex(),"joint_norm_pass":True,
           "changed_words":len(changed),"maximum_changed_words":138,"layers":{}}
    for name,indices in partitions.items():
        numerator=sum((differences[i]**2 for i in indices),F(0))
        denominator=sum((F(float(original[i]))**2 for i in indices),F(0))
        assert denominator>0
        bound=inp.values(protocol["norm_screen"]["per_layer_relative_upper_le_hex"][name],1)[0]
        assert numerator<=F(float(bound))**2*denominator
        assert norms["family_envelopes"][name+"_relative"]["f64_le_hex"]==bound.tobytes().hex()
        proof["layers"][name]={"difference_squared_exact":str(numerator),"original_squared_exact":str(denominator),
                             "relative_norm_upper_f64_le_hex":bound.tobytes().hex(),"pass":True}
    assert norms["family_envelopes"]["joint_absolute"]["f64_le_hex"]==radius.tobytes().hex()
    patch=[{"index":int(i),"original_word_le_hex":original[i].tobytes().hex(),
            "candidate_word_le_hex":words[i].tobytes().hex()} for i in changed]
    reconstructed=words.copy()
    for item in patch:reconstructed[item["index"]]=inp.values(item["original_word_le_hex"],1)[0]
    assert reconstructed.tobytes()==original.tobytes()
    raw=(json.dumps(checkpoint,separators=(",",":"),allow_nan=False)+"\n").encode()
    assert inp.network_words(inp.loads(raw)).tobytes()==words.tobytes()
    inp.write_bytes(out/"CANDIDATE_CHECKPOINT.private.json",raw)
    inp.write_json(out/"PATCH_AND_EXACT_NORM.private.json",{"proof":proof,"patch":patch,"exact_inverse_words":True})
    save_arrays(out/"PARAMETER_WORDS.private.npz",original=original,candidate=words,inverse=reconstructed)
    return proof,{"path":str(out/"CANDIDATE_CHECKPOINT.private.json"),"bytes":len(raw),"sha256":inp.sha(raw)}


def main():
    root=Path(sys.argv[1]).resolve()
    out=root/"planning_v1";out.mkdir(mode=0o700,exist_ok=False);os.umask(0o077)
    protocol=inp.loads((root/"PROTOCOL.json").read_bytes())
    budget=runio.Budget(CPU0,CHILD0,WALL0,protocol["budgets"]["planning_cpu_seconds"],protocol["budgets"]["planning_wall_seconds"])
    invoker=None;captured={};data=None;status="PLANNING_INCOMPLETE";detail=None;phase="source_admission"
    phase_reports=[];candidate=None;selection=None;bias_plan=None;actual=None;error=None;status_before_exception=None
    try:
        seal,captured=runio.source_capture(root,out)
        runtime=runio.runtime_check(protocol)
        inp.write_json(out/"INTENT.json",{"source_commit":seal["git_commit"],"runtime_source_commit":protocol["runtime_source_commit"],
            "maximum_partial_requests":3,"fixed_kappa":2,"row_selections":1,"represented_beta_proposals":1,
            "full_encoder_requests":0,"new_worlds":0,"fresh512":False,"final1024":False,"no_nudge_or_retry":True})
        phase="authenticated_existing_inputs"
        data=inp.load_inputs(protocol,out,budget.check)
        inp.write_json(out/"BASELINE_ARITHMETIC_LEDGER.json",data["baseline_arithmetic_ledger"])
        invoker=runio.Invoker(out,budget,protocol,3)
        binary=protocol["runtime"]["binaries"]["partial"]
        n=59256
        phase="one_actual_common_hidden"
        rows=({"kind":"hidden","key":key,"bank7_f64_le_hex":mathcore.words([bank])}
              for key,bank in zip(data["keys"],data["bank7"]))
        spec_path,input_path,spec,pins=phase_input(out,"HIDDEN",rows,{"phase":"hidden"},data,protocol,budget)
        native=invoker.invoke("HIDDEN",binary,[spec_path,input_path],pins,counter_expectation("hidden",n),65,128*1024**2)
        common=np.empty(n,dtype="<f8")
        def hidden_row(i,value):
            assert value["bank7_f64_le_hex"]==mathcore.words([data["bank7"][i]])
            common[i]=inp.values(value["common_hidden_f64_le_hex"],1)[0]
        _,summary=read_phase(native,spec,data,hidden_row,budget);phase_reports.append(summary)
        save_arrays(out/"COMMON_HIDDEN.private.npz",common_hidden=common)
        phase="one_deterministic_row"
        selected,selection=mathcore.row_interference(data["hidden"],common,data["legal"],data["checkpoint"]["network"],budget.check)
        inp.write_json(out/"ROW_SELECTION.private.json",selection)
        phase="one_actual_complete_readout"
        rows=({"kind":"readouts","key":data["keys"][i],"baseline_hidden49_f64_le_hex":mathcore.words(data["hidden"][i]),
            "common_hidden_f64_le_hex":mathcore.words([common[i]]),
            "expected_base_heads_f64_le_hex":mathcore.words(data["heads"][i]),
            "expected_base_scores_f64_le_hex":mathcore.words(data["scores"][i]),
            "legal":data["legal"][i].tolist()} for i in range(n))
        spec_path,input_path,spec,pins=phase_input(out,"READOUTS",rows,{"phase":"readouts","selected_row":selected},data,protocol,budget)
        native=invoker.invoke("READOUTS",binary,[spec_path,input_path],pins,counter_expectation("readouts",n),65,128*1024**2)
        dots=np.empty((n,4),dtype="<f8");zero_heads=np.empty((n,4),dtype="<f8");zero_scores=np.empty((n,6),dtype="<f8")
        def readout_row(i,value):
            assert value["selected_row"]==selected
            baseline_heads=inp.values(value["baseline_heads_f64_le_hex"],4)
            baseline_scores=inp.values(value["baseline_scores_f64_le_hex"],6)
            assert value["baseline_head_word_mismatches"]==int(np.count_nonzero(baseline_heads.view("<u8")!=data["heads"][i].view("<u8")))
            assert value["baseline_score_word_mismatches"]==int(np.count_nonzero(baseline_scores.view("<u8")!=data["scores"][i].view("<u8")))
            assert value["expected_baseline_action"]==int(data["old_actions"][i])
            assert value["baseline_action"]==mathcore.choose(baseline_scores,data["legal"][i])
            dots[i]=inp.values(value["candidate_dots_f64_le_hex"],4)
            zero_heads[i]=inp.values(value["candidate_heads_beta_zero_f64_le_hex"],4)
            zero_scores[i]=inp.values(value["candidate_scores_beta_zero_f64_le_hex"],6)
            assert mathcore.choose(zero_scores[i],data["legal"][i])==value["candidate_action_beta_zero"]
        _,summary=read_phase(native,spec,data,readout_row,budget);phase_reports.append(summary)
        if summary["status"]!="PARTIAL_CALCULATION_COMPLETE":
            raise ScientificStop("PARTIAL_BASELINE_WORD_OR_ACTION_MISMATCH",summary)
        assert summary["baseline_head_word_mismatches"]==summary["baseline_score_word_mismatches"]==summary["baseline_action_mismatches"]==0
        influence=actual_beta_zero_influence(data,zero_scores,selection,budget)
        inp.write_json(out/"ACTUAL_BETA_ZERO_INFLUENCE.private.json",influence)
        save_arrays(out/"BETA_ZERO_READOUTS.private.npz",dots=dots,heads=zero_heads,scores=zero_scores)
        if not influence["pass"]:raise ScientificStop("MATHEMATICAL_CONSISTENCY_FAILURE",influence)
        phase="complete_exact_beta_interval"
        bias_plan,possible_top=mathcore.propose_bias(dots[:,:3],zero_scores,data["scores"],data["legal"],
            data["possible"],data["certified"],data["old_actions"],data["keys"],data["checkpoint"]["network"],budget.check)
        inp.write_json(out/"BIAS_PLAN.private.json",bias_plan)
        if bias_plan["candidate_beta"] is None:raise ScientificStop(bias_plan["status"],bias_plan)
        phase="one_actual_bias_point"
        beta=bias_plan["candidate_beta"]
        rows=({"kind":"bias","key":data["keys"][i],"candidate_q_dots_f64_le_hex":mathcore.words(dots[i,:3]),
               "candidate_belief_logit_f64_le_hex":mathcore.words([zero_heads[i,3]]),
               "legal":data["legal"][i].tolist()} for i in range(n))
        operation={"phase":"bias","selected_row":selected,"beta_f64_le_hex":bias_plan["beta_f64_le_hex"]}
        spec_path,input_path,spec,pins=phase_input(out,"BIAS",rows,operation,data,protocol,budget)
        native=invoker.invoke("BIAS",binary,[spec_path,input_path],pins,counter_expectation("bias",n),65,128*1024**2)
        candidate_heads=np.empty((n,4),dtype="<f8");candidate_scores=np.empty((n,6),dtype="<f8")
        def bias_row(i,value):
            assert value["selected_row"]==selected
            candidate_heads[i]=inp.values(value["candidate_heads_f64_le_hex"],4)
            candidate_scores[i]=inp.values(value["candidate_scores_f64_le_hex"],6)
            assert mathcore.choose(candidate_scores[i],data["legal"][i])==value["candidate_action"]
        header,summary=read_phase(native,spec,data,bias_row,budget);phase_reports.append(summary)
        actions,actual=mathcore.verify_actual_point(bias_plan,candidate_scores,data["scores"],data["legal"],
            data["certified"],data["possible"],possible_top,selection["selected_interference_upper"],zero_scores)
        inp.write_json(out/"ACTUAL_POINT_GATES.private.json",actual)
        if actual["mathematical_consistency_failure"]:raise ScientificStop("MATHEMATICAL_CONSISTENCY_FAILURE",actual)
        if not actual["actual_Q_score_bound_passed"]:raise ScientificStop("ONE_POINT_FAILED_FUNCTIONAL_Q_CAP",actual)
        phase="exact_serialized_candidate_and_inverse"
        norm,candidate=materialize(data,selected,beta,header["candidate_q_bias_f64_le_hex"],out,protocol)
        save_arrays(out/"PLANNED_NATIVE_WORDS.private.npz",common_hidden=common,heads=candidate_heads,scores=candidate_scores,
            actions=actions,possible_local_safe=data["possible"],certified_local_safe=data["certified"],possible_top=possible_top,
            public_sha256=np.asarray([x["public_sha256"] for x in data["keys"]],dtype="S64"),
            state_sha256=np.asarray([x["state_sha256"] for x in data["keys"]],dtype="S64"))
        inp.write_json(out/"WORLD_LINEAGE.private.json",data["worlds"])
        budget.check()
        status="ONE_CANDIDATE_READY_FOR_FULL_NATIVE_QUALIFICATION"
    except ScientificStop as stop:
        status=stop.status;detail=stop.detail
    except BaseException as exception:
        status_before_exception=status;status="PLANNING_FAILED_OR_INCOMPLETE"
        error=repr(exception);detail=traceback.format_exc()
    finally:
        if invoker is not None:invoker.persist()
        status_before_final_checks=status
        records={} if data is None else {item["absolute_path"]:item for item in data["initial_input_pins"]}
        changes,runtime_changes,input_changes,resource_gate=runio.final_checks(root,out,captured,protocol,records,budget)
        if changes or runtime_changes or input_changes:
            status="SOURCE_RUNTIME_OR_INPUT_CHANGED"
        if not resource_gate["passed"]:status="RESOURCE_BUDGET_OR_CLEANUP_FAILURE"
        result={"schema":"hepta.original4324.single-row.planning-result.v1","status":status,"phase":phase,"error":error,
            "status_before_exception":status_before_exception,"status_before_final_checks":status_before_final_checks,
            "detail":detail,"selected_row":None if selection is None else selection["selected_row"],
            "bias_plan_status":None if bias_plan is None else bias_plan["status"],
            "candidate":candidate,"phase_reports":phase_reports,"actual_requests":0 if invoker is None else len(invoker.attempts),
            "full_body_forwards":0,"partial_neural_work_is_counted":True,
            "source_changes":changes,"runtime_changes":runtime_changes,"input_changes":input_changes,
            "source_seal_sha256":captured.get("SOURCE_SEAL.json",{}).get("sha256"),"process_cleanup_unresolved":budget.cleanup_unresolved,
            "final_resource_gate":resource_gate,"cpu_seconds":resource_gate["cpu_seconds"],"wall_seconds":resource_gate["wall_seconds"],
            "imports_cpu_seconds":IMPORT_CPU,"imports_wall_seconds":IMPORT_WALL,
            "cost_scope":"self+native children from before NumPy/helper imports through final checks; final serialization excluded; outer supervisor retained separately",
            "new_worlds":0,"gradient_calls":0,"optimizer_calls":0,"fresh512_accessed":False,"final1024_accessed":False,
            "NDU_status":"Unpriced","neural_counts_on_failed_prefix":"known logged counters or UNKNOWN up to reserved counts; never assumed zero"}
        inp.write_json(out/"RESULT.json",result);runio.final_manifest(out)
        print(json.dumps({"status":status,"phase":phase,"requests":result["actual_requests"],
                          "cpu_seconds":result["cpu_seconds"],"wall_seconds":result["wall_seconds"]}),flush=True)
    return 0 if error is None and not changes and not runtime_changes and not input_changes and resource_gate["passed"] else 1

if __name__=="__main__":sys.exit(main())

