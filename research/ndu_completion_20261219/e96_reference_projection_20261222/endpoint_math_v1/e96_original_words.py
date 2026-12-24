"""Extract only original bias words from already bounded, pinned NPZ arrays.
Caller performs the existing NPZ byte/ZIP bounds; this function performs no IO.
"""
import hashlib
import json
import numpy as np


def need(ok,label):
    if not ok:
        raise ValueError(label)


def extract(checkpoint,reservation,actual_checkpoint_pin):
    need(type(checkpoint) is dict and type(reservation) is dict,"saved_checkpoint_and_reservation")
    seed=reservation["seed"]
    need(type(seed) is int and seed in (7103,8207,9301),"fixed_original_seed")
    fixed=reservation["fixed_weight_binding"]
    need(type(actual_checkpoint_pin) is dict and set(actual_checkpoint_pin)=={"bytes","sha256"}
         and actual_checkpoint_pin==fixed["STEP600"],"same_whole_STEP600_bytes")
    raw=checkpoint["metadata"]
    need(type(raw) is np.ndarray and not raw.dtype.hasobject and raw.ndim<=8
         and raw.nbytes<=65536,"bounded_original_metadata_array")
    def unique(pairs):
        value={}
        for key,item in pairs:
            need(key not in value,"unique_original_metadata_keys")
            value[key]=item
        return value
    meta=json.loads(raw.tobytes().decode("utf-8"),object_pairs_hook=unique)
    need(meta["schema"]=="hepta.ndu.selected-checkpoint.v1"
         and type(meta["seed"]) is type(meta["step"]) is int
         and meta["seed"]==seed and meta["step"]==600,"original_STEP600_metadata")
    roles=fixed["full_model_identity"]
    need(type(roles) is dict and len(roles)==21,"saved_full_model_role_identity")
    answer=dict(seed=seed,original_checkpoint_pin=dict(actual_checkpoint_pin),
                new_model_calls=0,parameter_changes=0)
    for block,width in (("2",64),("0",32)):
        name="theta.image_refiner__"+block+"__bias"
        value=checkpoint["parameter::model."+name]
        role=roles["parameter::"+name]
        need(type(value) is np.ndarray and value.shape==(width,)
             and value.dtype.str=="<f8" and np.isfinite(value).all(),"original_finite_bias_words")
        data=np.ascontiguousarray(value).tobytes()
        need(role==dict(shape=[width],dtype="torch.float64",
                        sha256=hashlib.sha256(data).hexdigest()),"same_saved_bias_role")
        answer["old_bias_hex" if width==64 else "new_bias_hex"]=[float(v).hex() for v in value]
        answer["old_role" if width==64 else "new_role"]=dict(role)
    return answer
