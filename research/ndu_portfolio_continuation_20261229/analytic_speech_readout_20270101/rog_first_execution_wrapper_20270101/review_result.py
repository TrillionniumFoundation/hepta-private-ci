"""Read the frozen run's evidence after quiescence; no model or inverse solves."""
import math
from runner_common import regular,decode,identity,FREEZE_SHA,INPUT_SHA

NAMES = {"original","silence","ridge_1e-06","ridge_0.001","ridge_1.0","ridge_1000.0"}
ALLOWED = {"COMPLETED","COMPLETED_NO_ELIGIBLE_CANDIDATE","COMPLETED_REJECTED_ACTUAL_GATE"}


def finite(x):
    if type(x) not in (int,float) or not math.isfinite(x):
        raise ValueError("finite scientific scalar")
    return x


def retained(x,c):
    return finite(x) <= finite(c)+2e-12+2e-10*abs(c)


def validate_rows(rows):
    if type(rows) is not list or len(rows) != 6 or {r["name"] for r in rows} != NAMES:
        raise ValueError("all six original candidates retained")
    by_name = {r["name"]:r for r in rows}
    for row in rows:
        for split in ("train","validation"):
            item = row[split]
            loss = finite(item["speech_mean_mse"])
            if not 0 <= loss <= 4 or not -4 <= finite(item["common_ndu"]["value"]) <= 0:
                raise ValueError("candidate loss and common-NDU domain")
            per_case = item["per_example_mse"]
            if type(per_case) is not list or len(per_case) != 64 or any(not 0 <= finite(x) <= 4 for x in per_case):
                raise ValueError("64 retained per-example PCM losses")
            ceiling = min(by_name[x][split]["speech_mean_mse"] for x in ("original","silence"))
            if row[split+"_ceiling"] != ceiling or type(row[split+"_retained"]) is not bool:
                raise ValueError("original/zero development ceiling")
            if row[split+"_retained"] != retained(loss,ceiling):
                raise ValueError("fixed candidate retention gate")
    eligible = [r for r in rows if r["train_retained"] and r["validation_retained"]]
    selected = min(eligible,key=lambda r:(-r["validation"]["common_ndu"]["value"],r["name"]))["name"] if eligible else None
    return selected


def event_work(events, selection, selection_pin):
    c = dict(model_batches_attempted=0,model_batches_completed=0,
        model_forward_dense_macs_attempted=0,head_rows_attempted=0,head_dense_macs_attempted=0,
        ridge_solves_attempted=0,ridge_solves_completed=0,ridge_dense_products_macs_attempted=0,
        folded_bias_dense_macs_attempted=0,backward_calls=0)
    committed = False
    pending_model = pending_ridge = None
    test_events, completed_events, previous_time = [],[],0.0
    if not 1 <= len(events) <= 2049:
        raise ValueError("bounded complete event stream")
    for i,event in enumerate(events):
        if type(event["sequence"]) is not int or event["sequence"] != i:
            raise ValueError("contiguous original event sequence")
        elapsed = finite(event["elapsed_seconds"])
        if elapsed < previous_time:
            raise ValueError("monotonic evidence time")
        previous_time = elapsed
        kind, d = event["kind"], event["detail"]
        if d.get("split") == "test":
            if not committed or selection["selected"] is None:
                raise ValueError("test model/head work preceded sealed selection")
            test_events.append(i)
        if kind == "selection.committed":
            if committed or d != {"selected":selection["selected"],"identity":selection_pin}:
                raise ValueError("one original sealed selection receipt")
            committed = True
        elif kind == "model.begin":
            if pending_model is not None or d["kind"] not in ("image","speech"):
                raise ValueError("sequential declared model call")
            expected = 312832 if d["kind"] == "image" else 925696
            if d["rows"] != 8 or d["macs_per_row"] != expected:
                raise ValueError("original batch-eight dense MAC quote")
            pending_model = d
            c["model_batches_attempted"] += 1
            c["model_forward_dense_macs_attempted"] += 8*expected
        elif kind == "model.end":
            if pending_model != d:
                raise ValueError("matched completed model event")
            pending_model = None
            c["model_batches_completed"] += 1
        elif kind == "head.begin":
            if d["candidate"] not in NAMES-{"original","silence"} or d["rows"] != 64:
                raise ValueError("bounded cached-head event")
            c["head_rows_attempted"] += 64
            c["head_dense_macs_attempted"] += 64*64*4096
        elif kind == "ridge.solve.begin":
            if pending_ridge is not None or d["rows"] != 64 or d["dimension"] != 65 or not 1 <= d["columns"] <= 4096:
                raise ValueError("original grouped 65-dimensional solve")
            pending_ridge = (d["ridge"],d["group"])
            n,dim,k = d["rows"],d["dimension"],d["columns"]
            c["ridge_solves_attempted"] += 1
            c["ridge_dense_products_macs_attempted"] += n*dim*dim+n*dim*k+dim*dim*k
        elif kind == "ridge.solve.end":
            if pending_ridge != (d["ridge"],d["group"]) or not 0 <= finite(d["residual"]) <= 1e-10:
                raise ValueError("completed fixed-tolerance ridge solve")
            pending_ridge = None
            c["ridge_solves_completed"] += 1
        elif kind == "ridge.fold.begin":
            if (d["rows"],d["columns"]) != (64,4096):
                raise ValueError("original folded bias product")
            c["folded_bias_dense_macs_attempted"] += 64*4096
        elif kind == "run.completed":
            completed_events.append(d)
        else:
            raise ValueError("unknown frozen event kind")
    if (not committed or pending_model is not None or pending_ridge is not None
            or c["model_batches_attempted"] > 72 or c["head_rows_attempted"] > 576
            or c["ridge_solves_attempted"] > 260):
        raise ValueError("complete bounded work and selection stream")
    return c,test_events,completed_events


def review(results, environment):
    raw = regular(results/"RESULT.json",cap=1024**2)
    result = decode(raw)
    if (result.get("schema") != "hepta.analytic-speech-readout.v1" or result.get("status") not in ALLOWED
            or result.get("source_freeze_sha256") != FREEZE_SHA
            or result.get("input_manifest_sha256") != INPUT_SHA
            or result.get("production_adoption_authorized") is not False):
        raise ValueError("exact frozen scientific result contract")
    selection_raw = regular(results/"SELECTION.json",cap=1024**2)
    selection_pin, selection = identity(selection_raw),decode(selection_raw)
    if (selection.get("schema") != "hepta.analytic-speech-readout-selection.v1"
            or selection.get("validation_used_for_selection") is not True
            or selection.get("test_used_for_selection") is not False
            or selection.get("selected_before_any_test_forward") is not True
            or result["selection_identity"] != selection_pin
            or result["candidates"] != selection["candidates"]):
        raise ValueError("unaltered pre-test selection and all candidates")
    selected = validate_rows(selection["candidates"])
    if selected != selection["selected"] or selected != result["selected"]:
        raise ValueError("validation-only maximum with original name tie break")
    event_raw = regular(results/"EVENTS.jsonl",cap=20*1024**2)
    events = [decode(line) for line in event_raw.splitlines()]
    counts,test_events,completed_events = event_work(events,selection,selection_pin)
    if result["work"] != counts:
        raise ValueError("reported work differs from complete original event stream")
    env = decode(regular(results/"private"/"ENVIRONMENT.json",cap=65536))
    if (env["python"].split()[0] != environment["python"] or env["torch"] != environment["torch"]
            or env["numpy"] != environment["numpy"] or env["torch_cuda_build"] is not None
            or env["gpu_initialized"] is not False or len(env["affinity"]) != 1
            or (env["threads"],env["interop_threads"]) != (1,1)
            or env["address_space"] != [16*1024**3]*2):
        raise ValueError("actual frozen CPU science environment")
    accepted = quality = False
    rollback = None
    if selected is None:
        if (result["status"] != "COMPLETED_NO_ELIGIBLE_CANDIDATE" or result["test_scored"] is not False
                or result["changed_parameter_names"] != [] or test_events or completed_events
                or (results/"private"/"SELECTED.speech.pt").exists()):
            raise ValueError("valid no-eligible outcome without test or model edit")
    else:
        if not test_events or len(completed_events) != 1:
            raise ValueError("selected candidate's final test and completion evidence")
        for key in ("actual_candidate_accepted","candidate_rejected_and_rolled_back","speech_development_mse_below_silence"):
            if type(result[key]) is not bool:
                raise ValueError("strict scientific outcome boolean")
        gates = {s:retained(result["final"][s]["speech_mean_mse"],min(
            result["baselines"][s][x]["speech_mean_mse"] for x in ("original_summary","silence_summary")))
            for s in ("train","validation")}
        accepted = all(gates.values())
        if result["actual_admission_gates"] != gates or result["actual_candidate_accepted"] != accepted:
            raise ValueError("actual model development retention gates")
        before,after,final = (result[k] for k in ("before_parameter_identities","after_parameter_identities","final_in_memory_parameter_identities"))
        changed = [name for name in before if before[name] != after[name]]
        if (set(before) != set(after) or set(before) != set(final)
                or set(changed) != set(result["changed_parameter_names"])
                or not set(changed) <= {"speech.decoder.2.weight","speech.decoder.2.bias"}
                or result["private_checkpoint_is_candidate"] is not True or result["backward_calls"] != 0):
            raise ValueError("last-decoder-only edit and retained candidate checkpoint")
        rollback = not accepted
        expected_status = "COMPLETED" if accepted else "COMPLETED_REJECTED_ACTUAL_GATE"
        if (result["status"] != expected_status or result["candidate_rejected_and_rolled_back"] != rollback
                or final != (after if accepted else before)):
            raise ValueError("exact actual-gate rejection rollback, never environment failure")
        quality = accepted and selected != "silence" and all(
            result["final"][s]["speech_mean_mse"] < result["baselines"][s]["silence_summary"]["speech_mean_mse"]-2e-12
            for s in ("validation","test"))
        if result["speech_development_mse_below_silence"] != quality or completed_events != [{"selected":selected,"quality":quality}]:
            raise ValueError("quality result is descriptive and distinct from functional completion")
    return dict(schema="hepta.analytic-readout-result-review.v1",passed=True,
        scientific_status=result["status"],selected=selected,actual_candidate_accepted=accepted,
        actual_gate_rollback=rollback,speech_development_mse_below_silence=quality,
        no_eligible_is_valid_functional_outcome=selected is None,production_adoption_authorized=False,
        selected_before_test_verified=True,selection_identity=selection_pin,result_identity=identity(raw),
        event_identity=identity(event_raw),event_count=len(events),work_recomputed=counts,
        original_frozen_source_common_value_calls_derived=16 if selected is None else 24,
        derived_scalar_count_is_not_an_instrumented_counter=True,
        wrapper_new_model_calls=0,wrapper_new_inverse_solves=0,
        private_checkpoint_and_final_arrays_describe_candidate_even_if_rolled_back=selected is not None,
        environment_projection={k:env[k] for k in ("torch","numpy","affinity","threads","interop_threads","address_space")},
        python_version=env["python"].split()[0])
