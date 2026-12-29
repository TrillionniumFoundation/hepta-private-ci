"""Fixed candidate identities and complete checkpoint word admission."""
import json
from pathlib import Path
import numpy as np
from anchor import array_identity,parameters_digest,body_words_digest
from recording import write_json,identity
from settings import CHECKPOINT_UPDATES,PROFILE,REFERENCE_MANIFEST


def save_model(root,name,parameters,anchor,updates,iterations):
    directory=Path(root)/name
    directory.mkdir(parents=True,exist_ok=False)
    anchor.validate(parameters)
    np.savez_compressed(directory/"model.npz",**parameters)
    metadata={"profile":PROFILE,"reference_manifest":REFERENCE_MANIFEST,
              "anchor_parameter_id":anchor.parameter_id,"parameters_sha256":parameters_digest(parameters),
              "body76_words_sha256":body_words_digest(parameters),"accepted_updates":updates,
              "completed_iterations":iterations,"model_npz":identity(directory/"model.npz")}
    write_json(directory/"checkpoint.json",metadata)
    return {"directory":name,"model":metadata["model_npz"],"metadata":metadata}


def load_model(root,record,anchor):
    directory=Path(root)/record["directory"]
    if not directory.resolve().is_relative_to(Path(root).resolve()) or directory.is_symlink():
        raise ValueError("Invalid candidate path")
    if identity(directory/"model.npz")!=record["model"]:
        raise ValueError("Complete candidate checkpoint bytes changed")
    metadata=json.loads((directory/"checkpoint.json").read_bytes())
    if metadata!=record["metadata"] or metadata["anchor_parameter_id"]!=anchor.parameter_id:
        raise ValueError("Candidate checkpoint metadata changed")
    with np.load(directory/"model.npz",allow_pickle=False) as saved:
        parameters={name:saved[name] for name in saved.files}
    anchor.validate(parameters)
    if (parameters_digest(parameters)!=metadata["parameters_sha256"]
            or body_words_digest(parameters)!=metadata["body76_words_sha256"]):
        raise ValueError("Candidate parameter word identity changed")
    return parameters


def candidate_order(records):
    candidates=[{"candidate_id":0,"name":"static_emit3","kind":"static_emit_bypass"}]
    order=[("anchor",1)]+[("update"+str(k),i+2) for i,k in enumerate(CHECKPOINT_UPDATES)]+[("early_final",6)]
    missing=[]
    for name,index in order:
        if name in records:
            candidates.append({"candidate_id":index,"name":name,"kind":"sampled_dynamic",
                               "checkpoint":records[name]})
        else:
            missing.append({"candidate_id":index,"name":name,"status":"not_created"})
    return candidates,missing
