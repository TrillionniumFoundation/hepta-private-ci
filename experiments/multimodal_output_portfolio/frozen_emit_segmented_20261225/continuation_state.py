"""JSON and explicit F64 arrays at completed-iteration boundaries; no pickle."""
import copy
import hashlib
import json
import re
from pathlib import Path
from types import SimpleNamespace
import numpy as np
from anchor import parameters_digest,array_identity,validate_observed
from assessment import Evaluator
from recording import write_json,identity

class FlatStateWords:
    """Only the saved comparison words; never used as a physical step state."""
    def __init__(self,words):
        self.words=words
    def flat(self):
        return self.words

def input_identity(observed):
    return hashlib.sha256(observed.tobytes(order="C")).hexdigest()

def cache_words(evaluator):
    return {"observed":evaluator.observed.copy(),
            "emit_state":evaluator.emit.state.flat().copy(),
            "emit_encoded":evaluator.emit.prepared.encoded.copy(),
            "emit_outputs":evaluator.emit.outputs.copy()}

def check_history(state,anchor):
    history=state["history"]
    if state["optimizer_status"] not in ("pending","completed","search_exhausted","zero_representable_projected_step"):
        raise ValueError("Unknown optimizer status")
    if [r["iteration"] for r in history]!=list(range(1,state["iterations"]+1)):
        raise ValueError("Completed iteration history is not contiguous")
    current=anchor.parameter_id
    accepted=0
    for row in history:
        if row["before_parameters_sha256"]!=current:
            raise ValueError("Parameter history was spliced")
        if row["status"]=="accepted":
            current=row["after_parameters_sha256"];accepted+=1
        elif row is not history[-1]:
            raise ValueError("A terminated optimizer was continued")
    if (accepted!=state["updates"] or current!=state["current_metrics"]["parameters_sha256"]
            or state["next_trial"]!=0 or state["pending_model_call"]):
        raise ValueError("A checkpoint is not at a completed search boundary")
    if state["next_iteration"]!=state["iterations"]+1:
        raise ValueError("The next iteration was reset")
    operations=state["operations"]
    if (len(operations)!=state["assessment_sequence"]
            or [r["assessment_id"] for r in operations]!=list(range(len(operations)))
            or any(r["status"]!="completed" for r in operations)):
        raise ValueError("The completed assessment sequence is inconsistent")
    current_id=state["current_metrics"]["assessment_id"]
    if (type(current_id) is not int or not 0<=current_id<len(operations)
            or operations[current_id].get("parameters_sha256")!=state["current_metrics"]["parameters_sha256"]):
        raise ValueError("Current metrics do not identify a completed assessment at the saved parameters")

def save_checkpoint(root,state,evaluator,anchor):
    check_history(state,anchor)
    arrays=cache_words(evaluator)
    parameters=anchor.parameters_at(state["vector"])
    arrays.update({"parameter_"+k:v for k,v in parameters.items()})
    arrays["free_vector"]=state["vector"]
    np.savez_compressed(Path(root)/"CONTINUATION_ARRAYS.npz",**arrays)
    value={k:copy.deepcopy(v) for k,v in state.items() if k!="vector"}
    value.update(arrays=identity(Path(root)/"CONTINUATION_ARRAYS.npz"),
        parameters_sha256=parameters_digest(parameters),
        input_f64_sha256=input_identity(evaluator.observed),
        emit_law_content_digest=evaluator.emit.law.content_digest,
        emit_metrics=evaluator.emit.metrics,
        array_words={k:{"dtype":v.dtype.str,"shape":list(v.shape),
                      "sha256":hashlib.sha256(v.tobytes(order="C")).hexdigest()} for k,v in arrays.items()})
    write_json(Path(root)/"CONTINUATION_STATE.json",value)
    return {"json":identity(Path(root)/"CONTINUATION_STATE.json"),"arrays":value["arrays"]}

def restore_checkpoint(root,expected_binding,anchor,reference,evaluator_class=Evaluator):
    root=Path(root)
    value=json.loads((root/"CONTINUATION_STATE.json").read_bytes())
    if value["binding"]!=expected_binding:
        raise ValueError("Continuation belongs to another source/environment/anchor")
    if identity(root/"CONTINUATION_ARRAYS.npz")!=value["arrays"]:
        raise ValueError("Complete continuation arrays changed")
    with np.load(root/"CONTINUATION_ARRAYS.npz",allow_pickle=False) as z:
        arrays={name:z[name] for name in z.files}
    expected_arrays={"observed","emit_state","emit_encoded","emit_outputs","free_vector"}|{"parameter_"+k for k in anchor.parameters}
    if set(arrays)!=expected_arrays or set(arrays)!=set(value["array_words"]):
        raise ValueError("Continuation array members changed")
    for name,v in arrays.items():
        row={"dtype":v.dtype.str,"shape":list(v.shape),
             "sha256":hashlib.sha256(v.tobytes(order="C")).hexdigest()}
        if (v.dtype!=np.dtype("float64") or not np.isfinite(v).all()
                or row!=value["array_words"][name]):
            raise ValueError("Continuation F64 words changed: "+name)
    parameters={k:arrays["parameter_"+k] for k in anchor.parameters}
    anchor.validate(parameters)
    vector=arrays["free_vector"]
    if (array_identity(vector)!=array_identity(anchor.free_vector(parameters))
            or parameters_digest(parameters)!=value["parameters_sha256"]
            or value["current_metrics"]["parameters_sha256"]!=value["parameters_sha256"]):
        raise ValueError("Current parameters and carried metrics disagree")
    observed=arrays["observed"];validate_observed(observed,reference)
    n=len(observed)
    if (not isinstance(value["emit_law_content_digest"],str)
            or re.fullmatch("[0-9a-f]{64}",value["emit_law_content_digest"]) is None
            or input_identity(observed)!=value["input_f64_sha256"]
            or input_identity(observed)!=value["split"]["input_f64_sha256"]
            or value["split"]["count"]!=n
            or arrays["emit_state"].shape!=(n,400)
            or arrays["emit_encoded"].shape!=(n,5)
            or arrays["emit_outputs"].shape!=(n,42)):
        raise ValueError("The saved input or Emit comparison cache has another shape")
    for v in arrays.values():v.flags.writeable=False
    evaluator=object.__new__(evaluator_class)
    evaluator.anchor,evaluator.reference=anchor,reference
    evaluator.observed=observed
    evaluator.assessment_sequence=value["assessment_sequence"]
    evaluator.operation_records=copy.deepcopy(value["operations"])
    evaluator.emit=SimpleNamespace(
        state=FlatStateWords(arrays["emit_state"]),
        prepared=SimpleNamespace(encoded=arrays["emit_encoded"]),
        outputs=arrays["emit_outputs"],
        law=SimpleNamespace(content_digest=value["emit_law_content_digest"]),
        metrics=copy.deepcopy(value["emit_metrics"]))
    state={k:copy.deepcopy(v) for k,v in value.items() if k not in
           ("arrays","array_words","parameters_sha256","input_f64_sha256",
            "emit_law_content_digest","emit_metrics")}
    state["vector"]=vector.copy()
    check_history(state,anchor)
    return state,evaluator
