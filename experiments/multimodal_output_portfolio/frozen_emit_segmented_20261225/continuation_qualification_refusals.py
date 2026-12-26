"""Sixteen complete-state refusals, with physical-call spies."""
import copy
import hashlib
import json
from pathlib import Path
import shutil
import numpy as np
from recording import write_json,identity
from continuation_state import restore_checkpoint

def run_refusals(store,checkpoint,binding,anchor,reference):
    cases=["source","environment","anchor","pending","trial","next_iteration","iterations","updates",
           "current_metrics","operation_order","operation_failure","input_identity",
           "state_shape","encoded_dtype","archive_bytes","law_digest"]
    rows=[];attempted=[]
    old_prepare,old_forward=reference.dep.physical.prepare,reference.core.forward
    def forbidden(*args,**kwargs):
        attempted.append("physical")
        raise AssertionError("Invalid continuation reached physical computation")
    reference.dep.physical.prepare=forbidden;reference.core.forward=forbidden
    try:
        for name in cases:
            store.journal("before_continuation_refusal",name=name)
            root=store.root/("refusal_"+name);root.mkdir()
            for filename in ("CONTINUATION_STATE.json","CONTINUATION_ARRAYS.npz"):
                shutil.copyfile(Path(checkpoint)/filename,root/filename)
            path=root/"CONTINUATION_STATE.json"
            value=json.loads(path.read_bytes())
            if name=="source":value["binding"]["execution_source_manifest_sha256"]="0"*64
            elif name=="environment":value["binding"]["environment"]["host"]="another-host"
            elif name=="anchor":value["binding"]["anchor_parameter_id"]="0"*64
            elif name=="pending":value["pending_model_call"]=True
            elif name=="trial":value["next_trial"]=1
            elif name=="next_iteration":value["next_iteration"]+=1
            elif name=="iterations":value["iterations"]+=1
            elif name=="updates":value["updates"]+=1
            elif name=="current_metrics":value["current_metrics"]["parameters_sha256"]="0"*64
            elif name=="operation_order":value["operations"][0]["assessment_id"]=999
            elif name=="operation_failure":value["operations"][0]["status"]="failed"
            elif name=="input_identity":value["split"]["input_f64_sha256"]="0"*64
            elif name=="law_digest":value["emit_law_content_digest"]="invalid"
            elif name=="archive_bytes":
                with (root/"CONTINUATION_ARRAYS.npz").open("ab") as stream:stream.write(b"X")
            else:
                with np.load(root/"CONTINUATION_ARRAYS.npz",allow_pickle=False) as z:
                    arrays={k:z[k] for k in z.files}
                key="emit_state" if name=="state_shape" else "emit_encoded"
                arrays[key]=arrays[key][:,:399] if name=="state_shape" else arrays[key].astype(np.float32)
                np.savez_compressed(root/"CONTINUATION_ARRAYS.npz",**arrays)
                value["arrays"]=identity(root/"CONTINUATION_ARRAYS.npz")
                v=arrays[key]
                value["array_words"][key]={"dtype":v.dtype.str,"shape":list(v.shape),
                    "sha256":hashlib.sha256(v.tobytes(order="C")).hexdigest()}
            path.write_text(json.dumps(value,sort_keys=True,indent=2)+"\n")
            before=len(attempted)
            try:
                restore_checkpoint(root,binding,anchor,reference)
            except ValueError as error:
                rows.append({"case":name,"status":"rejected","error":repr(error)})
            else:
                raise AssertionError("Invalid continuation was accepted: "+name)
            if len(attempted)!=before:
                raise AssertionError("A refusal occurred after physical computation")
    finally:
        reference.dep.physical.prepare=old_prepare;reference.core.forward=old_forward
    result={"refusals":rows,"count":len(rows),"physical_calls":len(attempted)}
    write_json(store.root/"CONTINUATION_REFUSALS.json",result)
    return result
