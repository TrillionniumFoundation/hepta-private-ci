"""Read successful qualification C originals; never rederive its initial owner.

Only data decoding, exact-word admission and existing read-only validators.
No input/head/QVI forward, C0 solve, codec or bank/target read is performed.
"""
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import numpy as np
import natural400_input as inp
import natural400_heads as heads
import natural400_core as core
import natural400_bank as bank
import natural400_media as media
import natural400_readout as readout
import memory_codec as memory
from natural400_kernel import FrozenInnovationKernel
from natural400_common import checked, owned
from natural400_retained_words import ClassWords, class_fields, unpack
from n4_return_pack import FILE, RecordReader, scan_log
from n4_return_reader import _expand_capture
from outer_support import record, checked_manifest
from ntrain_parameters import from_owner, identity as parameter_identity

SOURCE_COMMIT="2f9a47404ce8076a1ac7924a3a02bbf9fb8a98e7"
SOURCE_MANIFEST="700b399fcf9d99fb59ea0511bba01151e2c8014869a3c1c7495e08627997caec"
EXECUTOR_MANIFEST="5284b2fd715114c20720469e7ef63d9fd0435313fcb7ca2957800b3ff7d51ed5"

@dataclass(frozen=True)
class FrozenCInitial:
    owner:object
    kernel:object
    observations:object
    parameter_words:dict
    root_state:dict
    root_features:np.ndarray
    root_head_outputs:tuple
    input_output:np.ndarray
    emissions:dict
    score_tree:dict
    objective_record:dict
    historical_ce:float
    historical_ndu:float
    provenance:dict

def same(a,b,label):
    if (type(a) is not np.ndarray or type(b) is not np.ndarray or a.dtype!=b.dtype
        or a.shape!=b.shape or a.tobytes(order="C")!=b.tobytes(order="C")):
        raise ValueError("Retained word mismatch: "+label)

def restore_owner(value):
    f=class_fields(value,"natural400_core.Owner",
        ("input_weights","head_owner",*core.SHAPES,"identity"))
    iw=class_fields(f["input_weights"],"natural400_input.Weights",(*inp.SHAPES,"identity"))
    hw=class_fields(f["head_owner"],"natural400_heads.HeadOwner",("weights","biases","identity"))
    i=inp.weights(*(iw[name] for name in inp.SHAPES))
    h=heads.make_owner(hw["weights"],hw["biases"])
    result=core.make_owner(i,h,*(f[name] for name in core.SHAPES))
    if (i.identity!=iw["identity"] or h.identity!=hw["identity"] or result.identity!=f["identity"]):
        raise ValueError("Restored owner differs from original identity")
    for name,a in result.arrays():same(a,f[name],name)
    for name,a in i.arrays():same(a,iw[name],name)
    for a,b in zip((*h.weights,*h.biases),(*hw["weights"],*hw["biases"])):same(a,b,"head")
    return result

def restore_kernel(value):
    f=class_fields(value,"natural400_kernel.FrozenInnovationKernel",("weight","bias","source_id"))
    result=FrozenInnovationKernel(f["weight"],f["bias"])
    if result.source_id!=f["source_id"]:raise ValueError("Frozen innovation source differs")
    same(result.weight,f["weight"],"kernel weight");same(result.bias,f["bias"],"kernel bias")
    result.check();return result

def restore_observations(value):
    f=class_fields(value,"natural400_bank.Observations",
        ("indices","split","groups","packets","embedding","missing","identity"))
    packets=[]
    for item in f["packets"]:
        p=class_fields(item,"natural400_media.ObservedPacket",("memories","identity"))
        memories=[]
        for value in p["memories"]:
            w=class_fields(value,"memory_codec.Memory",("mode","raw","values","missing","sha256"))
            memories.append(memory.Memory(**w))
        packet=media.ObservedPacket(tuple(memories),p["identity"]);media.validate_packet(packet)
        packets.append(packet)
    result=bank.Observations(f["indices"],f["split"],f["groups"],tuple(packets),
                            f["embedding"],f["missing"],f["identity"])
    result.validate();return result

def extract(split,values,gate):
    """Strictly consume original static snapshots, never construct a new Tree."""
    obs=restore_observations(values["observations"])
    if obs.split!=split:raise ValueError("Wrong original split")
    t=class_fields(values["actual_static_tree"],"natural400_core.Tree",
        ("owner","input_tape","packets","kernel","static","nodes","ledger","profile","offsets","identity"))
    if t["static"] is not True or t["profile"]!=core.PROFILE or set(t["nodes"])!={()}:
        raise ValueError("Original C singleton static tree required")
    owner=restore_owner(t["owner"]);kernel=restore_kernel(t["kernel"])
    original_packets=tuple(class_fields(p,"natural400_media.ObservedPacket",("memories","identity"))["identity"]
                           for p in t["packets"])
    if original_packets!=tuple(p.identity for p in obs.packets):
        raise ValueError("Original C tree observation binding differs")
    it=class_fields(t["input_tape"],"natural400_input.Tape",
        ("owner","embedding","missing","stem_raw","stem","joined","fusion_raw","output","identity"))
    if class_fields(it["owner"],"natural400_input.Weights")["identity"]!=owner.input_weights.identity:
        raise ValueError("Original C input owner differs")
    same(it["embedding"],obs.embedding,"input embedding");same(it["missing"],obs.missing,"missing")
    input_tape=inp.Tape(owner.input_weights,*(it[name] for name in
        ("embedding","missing","stem_raw","stem","joined","fusion_raw","output")),it["identity"])
    input_tape.validate()
    n=class_fields(t["nodes"][()],"natural400_core.Node")
    if n["path"]!=() or n["signals"] or n["segments"] or n["segment_inputs"] or n["segment_identities"]:
        raise ValueError("Original C static node has no physical edges")
    state=class_fields(n["state"],"qvi_batch.State",("boundary","active","age","escape"))
    rt=class_fields(n["readout_tape"],"natural400_readout.Tape",("state","output","mass_error","identity"))
    rs=class_fields(rt["state"],"natural400_readout.StateWords",(*state,"identity"))
    for name in state:same(state[name],rs[name],"state/readout "+name)
    state_words=readout.StateWords(*(rs[name] for name in ("boundary","active","age","escape")),rs["identity"])
    tape=readout.Tape(state_words,rt["output"],rt["mass_error"],rt["identity"])
    tape.validate()
    ht=class_fields(n["head_tape"],"natural400_heads.HeadTape",
        ("owner_identity","features","raws","outputs","identity"))
    head_tape=heads.HeadTape(**ht)
    core._validate_head_tape(head_tape,owner.head_owner,tape.output,8)
    if t["ledger"]!={"input_adapter_examples":8,"initial_state_examples":8,
        "controller_examples":0,"terminal_head_examples":32,"readout_examples":8,
        "innovation_kernel_examples":0,"qvi_tick_examples":0,"physical_edges":0,
        "codec_calls":0,"foundation_encoder_calls_in_this_module":0}:
        raise ValueError("Original C static ledger differs")
    emission=values["actual_complete_emissions"];scored=values["actual_hard_scores"]
    if type(emission) is not dict or set(emission)!={()} or len(emission[()])!=8:
        raise ValueError("Eight original static emissions required")
    for p,row in zip(obs.packets,emission[()]):
        if (row["observation_identity"]!=p.identity or row["target_accesses"]!=0
            or row["complete_heads_consumed"]!=4 or type(row["payloads"]) is not tuple
            or len(row["payloads"])!=4 or any(type(b) is not bytes for b in row["payloads"])):
            raise ValueError("Original complete target-free emissions differ")
    obj=class_fields(values["actual_static_objective"],"natural400_objective.Objective")
    binding={"core_tree_identity":t["identity"],"owner_identity":owner.identity,
        "input_identity":it["identity"],"nodes":(((),n["identity"]),)}
    if (obj["scope"]!="actual_hard" or obj["binding"]!=binding or obj["paths"]!=((),)
        or obj["implicit_steps"] or obj["proposal_bars"] or scored["tree_binding"]!=binding
        or set(scored["exact_hard_scores"])!={()} or len(scored["exact_hard_scores"][()])!=8
        or class_fields(obj["tree"],"natural400_core.Tree")["identity"]!=t["identity"]):
        raise ValueError("Original static hard objective/tree provenance differs")
    if (obj["metrics"]["c0_forward_batch_calls"]!=0 or obj["metrics"]["context_count"]!=8
        or obj["recursive_ndu"]!=gate["static_values"][split]["recursive_ndu"]
        or obj["external_ce"]!=gate["static_values"][split]["external_ce"]):
        raise ValueError("Original C reported historical value differs")
    for row,p in zip(scored["exact_hard_scores"][()],obs.packets):
        if row["observation_identity"]!=p.identity or row["proposal_identity"] is not None:
            raise ValueError("Original static hard-score provenance differs")
    # All retained objective arrays stay original; no exponential/logarithm is recomputed.
    objective_record={name:value for name,value in obj.items() if name not in ("tree","adapter")}
    params=from_owner(owner)
    provenance={"split":split,"source_commit":SOURCE_COMMIT,"source_manifest":SOURCE_MANIFEST,
        "owner_identity":owner.identity,"parameter_identity":parameter_identity(params),
        "tree_identity":t["identity"],"input_identity":it["identity"],
        "readout_identity":tape.identity,"head_identity":head_tape.identity,
        "objective_identity":obj["identity"],"observation_identity":obs.identity,
        "kernel_source_id":kernel.source_id,"new_initializers":0,"new_models":0,
        "new_codec_calls":0,"targets_recovered":False,"retained_static_C_not_old885_B":True,
        "gate":gate["identity"]}
    return FrozenCInitial(owner,kernel,obs,params,state,tape.output,head_tape.outputs,
        input_tape.output,emission,scored,objective_record,obj["external_ce"],obj["recursive_ndu"],provenance)

class Recovery:
    """One integrity scan; train-only use expands no eval captures or targets."""
    def __init__(self,binding,*,retain):
        from ntrain_baseline_gate import admit
        self.retain=retain;self.loaded={};self.reader=None
        self.root,self.gate=admit(binding,retain)
        self.index=scan_log(self.root/"science/records"/FILE)
        self.reader=RecordReader(self.index["path"])
    def load(self,split):
        if split not in ("train","eval") or split in self.loaded or self.reader is None:
            raise ValueError("One explicit original split once per recovery")
        labels=("observations","actual_static_tree","actual_complete_emissions",
                "actual_hard_scores","actual_static_objective")
        values={};captures={}
        for label in labels:
            suffix="_"+split+"_"+label
            matches=[name for name in self.index["captures"] if re.fullmatch(r"snapshot_[0-9]{6,}"+re.escape(suffix),name)]
            if len(matches)!=1:raise ValueError("Unique original C snapshot required: "+suffix)
            name=matches[0];target=self.index["captures"][name]
            returned=_expand_capture(target,self.index,self.reader)
            self.retain({"operation":"retained_C_snapshot","split":split,"label":label,"return":returned})
            values[label]=unpack(returned)
            captures[label]={"name":name,"frame":target["frame"],"graph":target["graph"]}
        result=extract(split,values,self.gate)
        result.provenance["captures"]=captures
        self.retain({"operation":"retained_C_restored","split":split,"return":result})
        self.loaded[split]=result;return result
    def close(self):
        if self.reader is not None:self.reader.close();self.reader=None
