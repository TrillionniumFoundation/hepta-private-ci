"""Exact saved B2 checkpoint admission; no selection or forward generation."""
import hashlib
import mm4_restore
import modal_actuators as actuator
import visible_modal_critic as critic
import text_block as text
from mm4_inputs import file_read
from modal_recording import cost

NPZ_SHA = "558bf5238b608f08e05fbf2aba05b0c12e6e8a516c5622c41e4d7bba9ed85bd7"
BASE_ID = "f7b9ffd39ea958fa0addad90127884c603a9997ada709ba9e435130cb544ff66"
KERNEL_ID = "6758321b9a15ac2ecfaf9e1c0bb8227bced3e3d62ca103a204b45e7434810666"
SHARED_ACTUATOR = "815be7fe13d21077ffd1658176b7971f900292243057bd15c4555a1a2bc8ca39"
SHARED_CRITIC = "c4f04109f86426398c5d97973a012570ff0ac81c17d8c0b90350f794825ce625"

def _owners(base,kernel,arrays,metadata):
    if (base.identity!=BASE_ID or kernel.source_id!=KERNEL_ID
        or metadata["original_base_identity"]!=BASE_ID or metadata["kernel_identity"]!=KERNEL_ID):
        raise ValueError("Original base/kernel identities")
    for name,original in mm4_restore.arrays(base).items():
        if original.tobytes()!=arrays["base__"+name].tobytes():
            raise ValueError("Saved base word differs: "+name)
    if (kernel.weight.tobytes()!=arrays["kernel__weight"].tobytes()
        or kernel.bias.tobytes()!=arrays["kernel__bias"].tobytes()):
        raise ValueError("Original kernel words")
    owners,critics={},{}
    for phase in ("baseline","shared","direct"):
        meta=metadata["owners"][phase]
        p,beta=phase+"__",float.fromhex(meta["beta_hex"])
        source=meta["actuator_source_manifest_sha256"]
        t=text.make_owner(base,arrays[p+"T_weight"],arrays[p+"T_bias"],
                          beta=beta,source_manifest_sha256=source)
        o=actuator.make_owner(base,t,tuple(arrays[p+m+"_weight"] for m in ("I","A","V")),
            tuple(arrays[p+m+"_bias"] for m in ("I","A","V")),arrays[p+"modal_drive"],
            source_manifest_sha256=source,beta=beta)
        c=critic.make_owner(base,o,arrays[p+"critic_weight"],arrays[p+"critic_bias"])
        if (o.identity!=meta["actuator"] or c.identity!=meta["critic"]
            or t.identity!=meta["text_owner"]):
            raise ValueError("Every saved owner identity")
        owners[phase],critics[phase]=o,c
    if owners["shared"].identity!=SHARED_ACTUATOR or critics["shared"].identity!=SHARED_CRITIC:
        raise ValueError("Preselected actual B2 shared owner")
    return {"owners":owners,"critics":critics,"selected_phase":"shared",
            "actuator":owners["shared"],"critic":critics["shared"],"new_forwards":0}


def load(base,kernel,metadata,*,recorder):
    if (metadata["bytes"]!=7039982 or metadata["sha256"]!=NPZ_SHA
        or len(metadata["arrays"])!=58
        or set(metadata["owners"])!={"baseline","shared","direct"} or recorder.rows):
        raise ValueError("Exact complete 58-array saved B2 archive and fresh ledger")
    binding={k:metadata[k] for k in ("path","bytes","sha256")}
    raw=recorder.call("saved_checkpoint.original_npz_read",cost(),file_read,binding,8<<20)
    parts=recorder.call("saved_checkpoint.complete_member_admission",cost(),
                       mm4_restore._members,raw,tuple(metadata["arrays"]),58)
    arrays={}
    for name,pin in metadata["arrays"].items():
        value=recorder.call("saved_checkpoint.exact_F64_array",cost(),
                           mm4_restore._array,parts[name],tuple(pin["shape"]))
        words=value.tobytes(order="C")
        if (value.dtype.str!=pin["dtype"]
            or {"bytes":len(words),"sha256":hashlib.sha256(words).hexdigest()}!=pin["raw_words"]):
            raise ValueError("Saved parameter raw SHA: "+name)
        arrays[name]=value
    result=recorder.call("saved_checkpoint.restore_all_owners",cost(),_owners,base,kernel,arrays,metadata)
    if len(recorder.rows)!=61 or recorder.failed:
        raise ValueError("Complete saved checkpoint 61-call admission")
    recorder.snapshot("complete_saved_shared_checkpoint_admission",
        {"metadata":metadata,"returned":result,"selected_phase":"shared",
         "actual_all_58_word_arrays":True,"new_initialization":False})
    return result["actuator"],result["critic"]

def frozen_words(base,kernel):
    return {"base_identity":base.identity,"kernel_identity":kernel.source_id,
        "base":{n:v.tobytes() for n,v in mm4_restore.arrays(base).items()},
        "kernel_weight":kernel.weight.tobytes(),"kernel_bias":kernel.bias.tobytes()}

def require_frozen(base,kernel,before):
    if frozen_words(base,kernel)!=before:
        raise ValueError("Original 23 blocks/kernel changed")
