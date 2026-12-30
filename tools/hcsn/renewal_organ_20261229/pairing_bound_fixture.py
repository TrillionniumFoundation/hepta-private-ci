"""Reproduce frozen decisions and a label-blind ambiguity gate.

Fixture labels pair repeated takes offline. The policy receives predictions
and fresh evidence only for the side it requested, never truth or costs.
"""
import json
from pathlib import Path
import numpy as np
import cross_organ as c
import cross_organ_recheck as repeat


def decide(first, image_votes, audio_votes, ask_image, ask_audio):
    # First-round batch marginals (ten observations per side) are available.
    # No future take may influence which channel to request.
    if first==c.HOLD:
        return c.HOLD,0,0
    vi=int(np.count_nonzero(image_votes==first)>1)
    va=int(np.count_nonzero(audio_votes==first)>1)
    new_i=ask_image() if vi else first
    new_a=ask_audio() if va else first
    return (first if first==new_i==new_a else c.HOLD),vi,va


def gate(first, image_votes, audio_votes, fresh_image, fresh_audio):
    active=np.full_like(first,c.HOLD)
    ask=np.zeros((2,*first.shape),dtype=np.int8)
    consumed=np.zeros(2,dtype=int)
    for b,i,j in np.ndindex(first.shape):
        def image():
            consumed[0]+=1
            return int(fresh_image[b,i])
        def audio():
            consumed[1]+=1
            return int(fresh_audio[b,j])
        d=int(first[b,i,j])
        ans,vi,va=decide(d,image_votes[b],audio_votes[b],image,audio)
        active[b,i,j]=ans
        ask[:,b,i,j]=vi,va
    c.check(np.array_equal(ask.sum(axis=(1,2,3)),consumed),"future evidence dispatch")
    c.check(not ((active!=c.HOLD)&(active!=first)).any(),"invented new proposal")
    return active,ask


def collect(args):
    base=c.HERE
    original=json.loads((base/"cross_organ.json").read_text())
    recheck=json.loads((base/"cross_organ_recheck.json").read_text())
    c.check(c.forge.sha(base/"cross_organ_protocol.json")==c.PROTOCOL,"original protocol")
    c.check(c.forge.sha(Path(c.__file__))==original["source_sha256"]["cross_organ.py"],"prior script")
    c.check(c.forge.sha(Path(repeat.__file__))==recheck["runner_sha256"],"prior followup")
    arms=json.loads((base/"cross_organ_protocol.json").read_text())["arms"]
    w=c.load_weights(args.weights)
    blind,truth=c.assemble(args)
    links=repeat.align_for_repeat(truth)
    out,checks=c.infer(args,blind,w,arms)
    c.check(checks==original["checks"],"frozen decisions did not reproduce")
    # Use distinct item streams. There is no access to labels or to the
    # per-pair matching itself in the mark-for-review rule.
    image=out["image_only"][:,:,0]
    audio=out["voice_only"][:,0,:]
    c.check((out["image_only"]==image[:,:,None]).all(),"image marginal")
    c.check((out["voice_only"]==audio[:,None,:]).all(),"audio marginal")
    first=out["primary"][::2]
    fresh_image=np.stack([image[2*b+1,I] for b,(I,J) in enumerate(links)])
    fresh_audio=np.stack([audio[2*b+1,J] for b,(I,J) in enumerate(links)])
    active,ask=gate(first,image[::2],audio[::2],fresh_image,fresh_audio)
    # Replace all future readings. The request masks must not change.
    _,alternate=gate(first,image[::2],audio[::2],(fresh_image+1)%10,(fresh_audio+1)%10)
    c.check((ask==alternate).all(),"lookahead changed requests")
    routes,prior_checks=repeat.review(out,links,w)
    c.check(prior_checks==recheck["stats"] and all(c.arr_sha(y)==recheck["result_sha256"][k]
           for k,y in routes.items()),"recheck mismatch")
    c.check((routes["both_fresh"]==np.where(
        (first==fresh_image[:,:,None])&(first==fresh_audio[:,None,:]),first,c.HOLD)).all(),
        "different interpretation of repeat")
    # The active rule has been fully applied before truth enters evaluation.
    return dict(primary=out["primary"],image=image,audio=audio,active=active,ask=ask,
                both=routes["both_fresh"],vision_truth=truth[0],voice_truth=truth[1])
