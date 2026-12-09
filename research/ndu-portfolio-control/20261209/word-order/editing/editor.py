"""Ordered two-slot editing. Only the stopped Hepta state reaches the learned gate."""
from dataclasses import replace
import hashlib
import math
import numpy as np
import torch
from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import tensor_digest
from proper_joint_data_v1.frozen.observable_codec_v3 import validate_observation


def slot_view(frames, audio, mask, tokens):
    video=torch.from_numpy(frames.astype("float64")/255)[None]
    waveform=torch.from_numpy(np.asarray(audio,dtype="float64").copy())[None]
    image=video[:,0]
    return {"image":image,"image_mask":torch.ones_like(image),"video":video,"video_mask":torch.ones_like(video),
            "audio":waveform,"audio_mask":torch.from_numpy(mask.astype("float64"))[None],
            "tokens":torch.tensor([tokens],dtype=torch.int64)}


def encode_memory(frames, audio):
    if frames.shape!=(4,3,16,16) or frames.dtype!=np.uint8 or audio.shape!=(1024,) or np.max(np.abs(audio))>1:
        raise ValueError("Source slot violates registered media range or shape")
    pcm=np.rint(32767*audio.astype("float64")).astype("<i2")
    err=float(np.max(np.abs(pcm.astype(float)/32767-audio)))
    if err>0.5/32767+2e-16:
        raise ValueError("PCM quantization error exceeded declared bound")
    return (frames.copy(),pcm),err


def compose(memories, choice):
    if choice not in (0,1):
        raise ValueError("Unknown composition action")
    first,second=(memories[0],memories[1]) if choice==0 else (memories[1],memories[0])
    return validate_observation({"image":first[0][0].copy(),"video":np.concatenate([first[0][:2],second[0][:2]]),
             "audio":np.concatenate([first[1][:512],second[1][:512]]),"text":np.asarray([2,3] if choice==0 else [3,2])})


def stream(role, clip, rep, depth):
    address=f"hepta.grid.two-slot.edit.v1|{role}|{clip}|{rep}|{depth}"
    return int.from_bytes(hashlib.sha256(address.encode()).digest()[:8],"big")>>1


def encode_and_stop(model, left, right, role, clip, rep):
    """The outer two-slot state owner checks both tokens and both immutable inputs."""
    if not torch.equal(left["tokens"],right["tokens"]):
        raise ValueError("Two-slot command mismatch")
    lp,rp=tensor_digest(left),tensor_digest(right)
    s0,s1=model.encode(left),model.encode(right)
    c=(s0.context+2*s1.context)/3
    state=replace(s0,context=c,shared=c,slots=model.initial_slots(c).tanh().reshape(1,4,model.width),
                  core=model.core.initial_state(1,content=c))
    model.validate_state(state)
    traces=[]
    for depth,name in enumerate(("shared","text")):
        assert (tensor_digest(left),tensor_digest(right))==(lp,rp)
        owned=stream(role,clip,rep,depth)
        state,aux=model.advance(state,name,left,core_generator=torch.Generator(device="cpu").manual_seed(owned))
        rec=aux["sampled_receipt"]
        assert rec["sampled_core_executed"] and rec["core_transition_count"]==depth+1
        assert tensor_digest(aux["trace"])==rec["complete_core_trace_sha256"]
        traces.append({"seed":owned,"action":name,"trace_sha":rec["complete_core_trace_sha256"],
                       "innovation_sha":rec["innovation_sha256"],"state_sha":tensor_digest(state.tensors())})
    state,_=model.advance(state,"stop",left)
    assert state.stopped and state.core_transition_count==2 and (tensor_digest(left),tensor_digest(right))==(lp,rp)
    return np.stack([s0.context[0].numpy(),s1.context[0].numpy(),c[0].numpy(),state.shared[0].numpy()]),{
        "left_sha":lp,"right_sha":rp,"stopped_sha":tensor_digest(state.tensors()),"transitions":traces}


def public_grammar(tokens):
    seq=tuple(int(x) for x in tokens)
    if seq==(27,93):
        return 0
    if seq==(93,27):
        return 1
    raise ValueError("Command is outside the two registered production rules")


def test_action(stopped, fitted):
    kind=fitted["selected"]["kind"]
    if kind=="constant":
        return fitted["selected"]["value"]
    score=float((stopped-np.asarray(fitted["midpoint"]))@np.asarray(fitted["direction"]))
    return int(score<fitted["selected"]["threshold"])


def fit_fixed(harmonic_rows):
    if harmonic_rows.shape!=(60,2):
        raise ValueError("A full fold of both action payoffs is required")
    candidates=[{"kind":"constant","value":k,"moment":math.fsum(harmonic_rows[:,k])/60} for k in (0,1)]
    best=min(range(2),key=lambda k:candidates[k]["moment"])
    return {"registered_candidates":candidates,"selected":candidates[best],"selected_index":best,"samples":60}


def fit(terminal, answers, harmonic_rows):
    """Fit data carry external labels/payoffs; neither is required at inference."""
    if terminal.shape!=(60,32) or harmonic_rows.shape!=(60,2) or list(np.bincount(answers))!=[30,30]:
        raise ValueError("Fit requires ten complete balanced held-in clips")
    midpoint=(terminal[answers==0].mean(0)+terminal[answers==1].mean(0))/2
    diff=terminal[answers==0].mean(0)-terminal[answers==1].mean(0)
    centered=np.empty_like(terminal)
    for k in (0,1):
        centered[answers==k]=terminal[answers==k]-terminal[answers==k].mean(0)
    w=np.linalg.solve(centered.T@centered/60+.01*np.eye(32),diff)
    # Per-row dot uses the exact same operation as the deployed gate.
    s=np.asarray([float((z-midpoint)@w) for z in terminal])
    candidates=[{"kind":"constant","value":0},{"kind":"constant","value":1}]
    unique=np.unique(s)
    cuts=[0.]+[float((x+y)/2) for x,y in zip(unique[:-1],unique[1:],strict=True)]
    candidates.extend({"kind":"threshold","threshold":t} for t in dict.fromkeys(cuts))
    for c in candidates:
        a=np.full(60,c["value"],dtype=int) if c["kind"]=="constant" else (s<c["threshold"]).astype(int)
        c["moment"]=math.fsum(float(z) for z in harmonic_rows[np.arange(60),a])/60
    best=min(range(len(candidates)),key=lambda j:candidates[j]["moment"])
    return {"midpoint":midpoint.tolist(),"direction":w.tolist(),"registered_candidates":candidates,
            "selected_index":best,"selected":candidates[best],"samples":len(answers)}
