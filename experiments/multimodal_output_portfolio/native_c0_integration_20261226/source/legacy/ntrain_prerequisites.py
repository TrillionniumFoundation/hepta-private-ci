"""Small original gate receipts only; no numerical imports or old gate rerun."""
from hashlib import sha256
import json
from pathlib import Path
from checked_io import write_bytes,write_json
from outer_support import record

BINDING_SHA="5516586bce8c6c27b1e13f283e8368c931e3500b63fd4b8aa063abe920ec9953"
GATES={
 "finalizer":{
  "path":"/home/qian-qi/work/ndu-natural400-finalizer-29c21622-20261226-v1/first_finalizer_qualification_v1/science/RESULT.json",
  "bytes":43841,"sha256":"6500e85fc5025ad34b6e08e2d87594720024269fdcba3c9a24c4ce8053cd64e7"},
 "numerical_readback":{
  "path":"/home/qian-qi/work/ndu-natural400-fullchain-readback-29c21622-20261226-v1/first_fullchain_readback_v1/science/RESULT.json",
  "bytes":15380,"sha256":"c15a900d4434aeda883d2e36b16b893ccd7aee9b8a80cae4b0a78a2294335cd0"}}

def admit(source,output):
    returns={}
    for name,expected in GATES.items():
        path=Path(expected["path"])
        if path.is_symlink() or not path.is_file() or path.stat().st_size!=expected["bytes"]:
            raise ValueError("Exact original successful gate path/size required")
        raw=path.read_bytes()
        # Preserve whatever was actually returned before comparing identity.
        write_bytes(output/(name+"_RESULT.original.json"),raw)
        actual={"bytes":len(raw),"sha256":sha256(raw).hexdigest()}
        value=json.loads(raw)
        if actual!={k:expected[k] for k in ("bytes","sha256")} or value.get("passed") is not True:
            raise ValueError("Actual gate receipt identity/status differs")
        returns[name]={"file":actual,"passed":True,"source":value.get("published_commit")}
        if name=="finalizer":
            if (value.get("case_groups")!=4 or value.get("original_fullchain_status_remains")!="FAILED"
                or len(value.get("cases",[]))!=4 or any(r.get("passed") is not True for r in value["cases"])):
                raise ValueError("Independent finalizer-only contract differs")
        else:
            if (value.get("original_overall_status")!="FAILED"
                or value.get("original_numerical_subgate_complete") is not True
                or value.get("original_numerical_matrix_replayed") is not False
                or value.get("originals_modified") is not False
                or any(value.get(k)!=0 for k in ("new_model_calls","new_backward_calls","new_codec_calls",
                                                 "new_bank_or_target_reads","new_QP_or_exp_log_calls"))):
                raise ValueError("Retained numeric readback scope differs")
    raw=(source/"FROZEN_C_BINDING.json").read_bytes()
    write_bytes(output/"FROZEN_C_BINDING.original.json",raw)
    if sha256(raw).hexdigest()!=BINDING_SHA:raise ValueError("Actual pretraining-frozen C binding differs")
    binding=json.loads(raw)
    summary={"actual_small_originals":returns,"binding":record(source/"FROZEN_C_BINDING.json"),
        "independent_gates_not_reexecuted":True,"original_fullchain_overall_status":"FAILED",
        "prior_normal_terminals_verified_by_root":True,
        "new_normal_operator_observation_claim":False,
        "47_and_baseline_entire_selected_provenance_admitted_by_Recovery_later":True}
    write_json(output/"PREREQUISITES_RETURN_BEFORE_TRAINING.json",summary)
    return binding
