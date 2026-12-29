"""Fixed j=1 and authenticated actual selected-owner features."""
import struct
from hashlib import sha256
import numpy as np
from ntx_inputs import select_position,bind_rows
from nhp_contract import INDICES
from npe_restore import prior_change

POSITION=1
SELECTED_OWNER="d891bc232a5294c4893e0bc287456efb90b9fe3f1de5fb9c35e45ffdff82f9d3"

def geometry(batch,baseline):
    answer=select_position(batch,baseline)
    if answer["position"]!=POSITION:
        raise ValueError("Pre-frozen j=1 unavailable; no other position")
    return {**answer,"new_rule":"fixed j=1; original input-only minimum checked",
            "target_dependent_position_selection":False}

def bind_features(owner,stage,batch,targets,admitted_geometry,baseline,C_owner):
    data=bind_rows(owner,stage,batch,targets,admitted_geometry)
    if owner.identity!=SELECTED_OWNER or data["geometry"]["position"]!=POSITION:
        raise ValueError("Fixed actually accepted text owner and position")
    lineage=prior_change(C_owner,owner,POSITION)
    node=stage["tree"].nodes[()]
    x=data["all_complete_features"];raw=x.tobytes(order="C")
    saved=baseline.readout_f64le
    if (type(saved) is not bytes or len(saved)!=8*16*8 or x.shape!=(8,16)
            or x.dtype.str!="<f8" or raw!=saved
            or node.head_tape.features.tobytes(order="C")!=saved
            or not lineage["passed"]):
        raise ValueError("Actual readout/HeadTape must equal authenticated saved C words")
    if any(row.current[POSITION]!=105 for row in data["rows"]):
        raise ValueError("Current accepted output must still be ASCII105 at j=1")
    words=tuple(tuple(struct.unpack("<d",saved[8*(16*i+k):8*(16*i+k+1)])[0].hex()
                      for k in range(16)) for i in range(8))
    if not np.all(np.isfinite(x)) or np.any(np.abs(x)>2):
        raise ValueError("Finite actual readout in the explicit proposal domain")
    return {**data,"feature_words":words,"feature_bytes_f64le":saved,
            "feature_sha256":sha256(saved).hexdigest(),
            "saved_feature_source":"original CInitial.readout_f64le",
            "actual_selected_feature_return":"new static8 readout and HeadTape",
            "same_word_checks":True,"original_C_lineage":lineage,
            "same_train_indices":INDICES,"rank_not_yet_computed":True}
