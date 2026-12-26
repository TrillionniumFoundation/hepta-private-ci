"""Authenticate original training reports/weights, then call the unchanged selector."""
from fractions import Fraction as Q
import all_nine_selector as selector
import n4_fraction
from nine_checkpoint_words import inspect_npz,identical,changed_words
from nine_input_admission import ROOT,CHECKPOINTS

CHOICE_KEYS={"rows","training_menu_index","training_trial","training_role",
 "training_owner_identity","training_phase","training_checkpoint_and_deployment_choice_are_separate",
 "selected_menu_index","selected_name","selected_trial","selected_role","selected_owner_identity",
 "modewise_same_generator_comparisons","historical_B_replaced","all_original_targets_used",
 "eval_used_for_choice","matched_static_training_control_run","global_or_constraint_optimality_claimed",
 "parameter_updates","training_changed_words","training_total_changed_words",
 "training_parameter_identity","deployment_parameter_identity","training_checkpoint","deployment_checkpoint"}
CK_SCOPE="Exact weights; this explicit one-round proposal has no Adam state"

def words(value,depth=0):
    if depth>128:raise ValueError("Report depth bound")
    if type(value) is dict:
        if set(value)==n4_fraction.FIELDS:return n4_fraction.decode(value)
        return {k:words(v,depth+1) for k,v in value.items()}
    if type(value) is list:return tuple(words(v,depth+1) for v in value)
    return value

def _trial(index):return None if index<3 else (index-3)//2

def _descriptor(view,actual):
    expected={key:actual[key] for key in ("bytes","sha256","parameter_identity","kernel_source_id",
                                         "parameter_words","frozen_kernel_words","optimizer_state_words")}
    expected["scope"]=CK_SCOPE
    if view!=expected:raise ValueError("Complete original checkpoint descriptor differs")

def integrate(binding,values,admission,reader,retain):
    choice=words(values["science/CHOICE_BEFORE_EVAL.json"])
    if type(choice) is not dict or set(choice)!=CHOICE_KEYS:
        raise ValueError("Exact pre-evaluation original choice layout")
    if (choice["eval_used_for_choice"] is not False or choice["historical_B_replaced"] is not False
        or choice["matched_static_training_control_run"] is not False
        or choice["global_or_constraint_optimality_claimed"] is not False
        or choice["training_checkpoint_and_deployment_choice_are_separate"] is not True
        or type(choice["all_original_targets_used"]) is not int
        or choice["all_original_targets_used"]!=8):
        raise ValueError("Original train-only finite-menu contract")
    rows=choice["rows"]
    if type(rows) is not tuple or len(rows)!=9:raise ValueError("Complete nine original reports")
    reports=[];owners=[]
    row_fields={"name","trial","role","report","accepted","historical_feasible","gate","in_final_generator_menu"}
    for i,row in enumerate(rows):
        if (type(row) is not dict or set(row)!=row_fields or row["name"]!=selector.NAMES[i]
            or row["role"]!=selector.ROLES[i] or row["trial"]!=_trial(i)
            or (row["trial"] is not None and type(row["trial"]) is not int)
            or any(type(row[k]) is not bool for k in ("accepted","historical_feasible","in_final_generator_menu"))
            or type(row["report"]) is not dict):
            raise ValueError("Original nine-row order and modes")
        reports.append(row["report"]);owners.append(row["report"].get("generator_identity"))
    reports=tuple(reports);owners=tuple(owners)
    observed={};arrays={}
    for name in CHECKPOINTS:
        rel="science/checkpoints/"+name+".npz"
        raw=reader.take(ROOT+"/"+rel,binding["files"][rel],rel,json_value=False)
        retain("checkpoint_words_request",{"name":name,"bytes":len(raw),"expected":binding["files"][rel]})
        info,data=inspect_npz(raw)
        retain("checkpoint_words_return_before_assert",{"name":name,"return":info})
        observed[name]=info;arrays[name]=data
    initial=observed["initial_checkpoint"]
    mapping=("initial_checkpoint","initial_checkpoint","initial_checkpoint",
             "trial_checkpoint0","trial_checkpoint0","trial_checkpoint1","trial_checkpoint1",
             "trial_checkpoint2","trial_checkpoint2")
    for i,name in enumerate(mapping):
        if (owners[i]!=observed[name]["owner_identity"]
            or reports[i].get("kernel_source_id")!=initial["kernel_source_id"]):
            raise ValueError("Real complete checkpoint/owner/kernel and report mismatch")
    for name in CHECKPOINTS:
        if (observed[name]["kernel_source_id"]!=initial["kernel_source_id"]
            or arrays[name]["kernel_weight"]!=arrays["initial_checkpoint"]["kernel_weight"]
            or arrays[name]["kernel_bias"]!=arrays["initial_checkpoint"]["kernel_bias"]):
            raise ValueError("Frozen original kernel words changed")
    # This published original C baseline word is fixed; no metric is reestimated.
    if reports[0].get("ce")!=(Q.from_float(0.7343182470373938),)*2:
        raise ValueError("Original qualification-C historical B word differs")
    ti=choice["training_menu_index"];old=choice["selected_menu_index"]
    if type(ti) is not int or not 0<=ti<9 or type(old) is not int or not 0<=old<9:
        raise ValueError("Original menu indices")
    for prefix,index,ck in (("training",ti,"accepted_training_checkpoint"),
                            ("deployment",old,"deployment_checkpoint")):
        actual=observed[ck];parent=observed[mapping[index]]
        if not identical(arrays[ck],arrays[mapping[index]]):
            raise ValueError("Original committed checkpoint must equal its full saved candidate")
        if choice[prefix+"_parameter_identity"]!=actual["parameter_identity"]:
            raise ValueError("Original parameter digest")
        _descriptor(choice[prefix+"_checkpoint"],actual)
        owner_key="training_owner_identity" if prefix=="training" else "selected_owner_identity"
        if choice[owner_key]!=parent["owner_identity"]:
            raise ValueError("Original committed owner")
    changes=changed_words(arrays["initial_checkpoint"],arrays["accepted_training_checkpoint"])
    retain("checkpoint_difference_return_before_assert",{"changed_words":changes,"total":sum(changes.values())})
    if (choice["training_changed_words"]!=changes or
        type(choice["training_total_changed_words"]) is not int or
        choice["training_total_changed_words"]!=sum(changes.values()) or
        type(choice["parameter_updates"]) is not int or
        choice["parameter_updates"]!=int(sum(changes.values())>0)):
        raise ValueError("Original checkpoint word-change accounting")
    checkpoint=(ti,choice["training_owner_identity"])
    retain("selector_request",{"reports":reports,"owners":owners,"training_checkpoint":checkpoint})
    result=selector.select_all_nine(reports,owners,checkpoint)
    retain("selector_return_before_assert",result)
    if (result["original_training_menu_index"]!=ti or result["old_submenu_selected_index"]!=old
        or choice["training_trial"]!=_trial(ti) or choice["training_role"]!=selector.ROLES[ti]
        or choice["selected_trial"]!=_trial(old) or choice["selected_role"]!=selector.ROLES[old]
        or choice["selected_name"]!=selector.NAMES[old]
        or choice["training_phase"]!=("restore" if reports[2]["ce"][0]<reports[0]["ce"][0] else "feasible")):
        raise ValueError("Original training/old-menu choice must reproduce exactly")
    old_allowed={0,1,2}
    if ti>=3:
        left=3+2*((ti-3)//2);old_allowed.update((left,left+1))
    for i,row in enumerate(rows):
        if (row["accepted"]!=result["mode_gate_accepted"][i]
            or row["historical_feasible"]!=result["historical_feasible"][i]
            or row["gate"]!=result["gate_returns"][i]
            or row["in_final_generator_menu"]!=(i in old_allowed)):
            raise ValueError("Original saved mode gate/allowed set differs")
    if (result["ndu_delta_from_old_submenu"]<0 or not result["exact_reported_F64_CE_feasible"]):
        raise ValueError("Qualified finite-menu inclusion conclusion failed")
    selected=result["selected_index"]
    return {"schema":"natural400.actual-train-only-all-nine-readback.v1",
        "passed":True,"authentication":admission,"unchanged_selector_return":result,
        "choice_input":binding["files"]["science/CHOICE_BEFORE_EVAL.json"],
        "original_training_checkpoint":observed["accepted_training_checkpoint"],
        "original_deployment_checkpoint":observed["deployment_checkpoint"],
        "new_selected_saved_checkpoint_name":mapping[selected],
        "new_selected_saved_checkpoint":observed[mapping[selected]],
        "checkpoint_reports":observed,"input_reads":tuple(reader.reads),
        "new_selector_calls":1,"original_mode_gate_rechecks":6,
        "full_checkpoint_word_admissions":6,"model_or_codec_calls":0,
        "bank_reads":0,"new_target_reads":0,"eval_metrics_or_payload_reads":0,
        "new_actual_deployment_or_forward":False,"new_parameter_words_written":False,
        "original_NPZ_modified":False,"original_RESULT_modified":False,
        "original_v1_failed_status_modified":False,
        "payload_validation_inherited_from_successful_original":True,
        "payload_bytes_rehashed_here":False,
        "scope":"New train-only selection among original mode-gate-accepted CE-feasible nine reports; not a new model result"}
