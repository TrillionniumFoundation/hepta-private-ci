"""Independent saved-only full-F64 actual tree verification; no model imports."""
from dataclasses import dataclass
from fractions import Fraction as F
import math
import struct
import frozen_audit_codec as codec
from audit_words import (need,fields,same,parse,canonical,sha,digest,integer,rational,pair,
                         words_hex,model_identity,represented_readout,integer_policy,
                         expected_public_key,held_consistency,PROFILE,MODES,DIMS)

EXT=("txt","png","wav","avi")


@dataclass(frozen=True)
class VerifiedLeaf:
    cache: tuple
    path: tuple
    depth: int
    count: int
    probability: F
    stopped: bool


@dataclass(frozen=True)
class VerifiedTree:
    generation_sha256: str
    model_sha256: str
    payloads: tuple
    decoded: tuple
    feedback: tuple
    nodes: tuple
    leaves: tuple
    physical_range: tuple
    held_comparisons: tuple
    head_identities: tuple


def _payloads(record,read_file):
    need(type(record) is list and len(record)==76,"All76 payload records")
    expected=[(m,0,0) for m in range(4)]
    for branch in range(8):
        action,ei=divmod(branch,2)
        expected.append((action,0,-1 if ei==0 else 1))
        for action2 in range(4):
            for sign in (-1,1):
                expected.append((action2,1+branch,sign))
    raw_rows=[];decoded=[];feedback=[];heads=[]
    names=("index","mode","mode_index","source_node","private_innovation","original_file",
           "bytes","sha256","decoded_valid","decode_status","decoded_value_count",
           "feedback_f64_le_hex","head_shape","head_f32_bytes","head_f32_sha256")
    for i,(p,(mode,node,sign)) in enumerate(zip(record,expected)):
        fields(p,names,"Exact payload record")
        for key,value in (("index",i),("mode",MODES[mode]),("mode_index",mode),
                          ("source_node",node),("private_innovation",sign),
                          ("original_file","payloads/%03d.%s"%(i,EXT[mode]))):
            same(p[key],value,"Payload "+key)
        shape=[64,257] if mode==0 else [DIMS[mode]]
        same(p["head_shape"],shape,"Raw head shape")
        same(p["head_f32_bytes"],4*math.prod(shape),"Raw head byte extent")
        digest(p["head_f32_sha256"])
        raw=read_file(p["original_file"])
        need(type(raw) is bytes and len(raw)<=codec.CAPS[mode],"Bounded original payload")
        same(p["bytes"],len(raw),"Payload extent")
        need(digest(p["sha256"])==sha(raw),"Original payload digest")
        d=codec.decode(mode,raw);f=codec.feedback_words(mode,d)
        same(p["decoded_valid"],d[0],"Actual decoder validity")
        same(p["decode_status"],d[2],"Actual decoder status")
        same(p["decoded_value_count"],len(d[1]),"Decoded sample count")
        need(p["feedback_f64_le_hex"]==f.hex(),"Full independent F64 feedback")
        raw_rows.append((mode,raw));decoded.append(d);feedback.append(f)
        heads.append({"shape":shape,"bytes":p["head_f32_bytes"],"sha256":p["head_f32_sha256"]})
    return tuple(raw_rows),tuple(decoded),tuple(feedback),tuple(heads)


def _state(record,*,cache,history,remaining,stopped,steps,physical,root_physical,
           mask,model_sha,payloads,ranges):
    fields(record,("physical_shape","physical_f64_le_hex","readout_f32_le_hex","mask_f32_le_hex",
                   "remaining","stopped","physical_macro_steps","payload_cache",
                   "observed_history","public_key_sha256"),"Complete explicit state")
    same(record["physical_shape"],[1,2,4,2],"Physical shape")
    raw,x=words_hex(record["physical_f64_le_hex"],"d",16)
    if physical is not None:
        need(raw==physical,"Terminal or carried occurrence keeps full F64 state")
    readout64,readout32=represented_readout(raw)
    need(record["readout_f32_le_hex"]==readout32.hex(),"Exact represented F64-to-F32 readout")
    need(record["mask_f32_le_hex"]==mask.hex(),"Complete fixed mask words")
    same(record["remaining"],remaining,"Remaining public budget")
    same(record["stopped"],stopped,"Explicit STOP flag")
    same(record["physical_macro_steps"],steps,"No unused terminal phase schedule")
    same(record["payload_cache"],list(cache),"Complete actual four-output cache")
    same(record["observed_history"],[{"action":a,"payload":p} for a,p in history],
         "Ordered actual observed history")
    expected=expected_public_key(model_sha,root_physical,mask,payloads[:4],raw,remaining,stopped,
                                 tuple(payloads[p] for p in cache),
                                 tuple((a,payloads[p][1]) for a,p in history))
    need(digest(record["public_key_sha256"])==expected,"Complete public key without hidden labels")
    ranges.extend(x)
    return {"physical":raw,"readout_f32":readout32,"readout64":readout64,"public_key":expected,
            "cache":tuple(cache),"history":tuple(history),
            "cache_raw":tuple(payloads[p] for p in cache),
            "history_raw":tuple((a,payloads[p][1]) for a,p in history)}


def _node(record,index,state_kwargs,registry):
    fields(record,("index","state","policy_f32_le_hex","normalized_represented_probabilities",
                   "integer_counts"),"Complete policy-node record")
    same(record["index"],index,"Occurrence node index")
    state=_state(record["state"],**state_kwargs)
    raw,_=words_hex(record["policy_f32_le_hex"],"f",5)
    normalized,counts,floors,remainder,left=integer_policy(raw)
    need(type(record["normalized_represented_probabilities"]) is list
         and len(record["normalized_represented_probabilities"])==5,
         "Five represented normalized probabilities")
    need(tuple(rational(v) for v in record["normalized_represented_probabilities"])==normalized,
         "Independent exact normalization")
    same(record["integer_counts"],list(counts),"Independent largest-remainder count16")
    fingerprint=(state["physical"],state["readout_f32"],raw,counts)
    previous=registry.setdefault(state["public_key"],fingerprint)
    need(previous==fingerprint,"Same complete public history has the same recorded actor")
    state.update(policy_f32=raw,normalized=normalized,counts=counts,
                 floors=floors,remainder=remainder,left=left)
    return state

def verify_generation(raw,read_file,*,parameters,physical_signature,embedding,mask,registry):
    g=parse(raw)
    names=("schema","profile","model_before","model_after","model_identity_scope","input",
           "input_after_sha256","payloads","policy_nodes","leaves","edges","continuations","counts",
           "public_key_scope","raw_head_words_retained","all_actual_payload_bytes_required",
           "decoder_and_feedback_replay_possible_from_retained_payloads",
           "head_inference_or_raw_head_serialization_independently_replayed",
           "targets_read_during_generation","quality_calls_during_generation","rng_calls",
           "optimizer_calls","Q32_or_CE_evaluation","old_tree_or_reader_qualification_inherited")
    fields(g,names,"Exact new-generation schema")
    same(g["schema"],"stateful-f64-actual-generation-v1","New schema only")
    same(g["profile"],PROFILE,"Actual physical/count profile")
    for key,value in (("raw_head_words_retained",False),("all_actual_payload_bytes_required",True),
        ("decoder_and_feedback_replay_possible_from_retained_payloads",True),
        ("head_inference_or_raw_head_serialization_independently_replayed",False),
        ("targets_read_during_generation",0),("quality_calls_during_generation",0),("rng_calls",0),
        ("optimizer_calls",0),("Q32_or_CE_evaluation",False),
        ("old_tree_or_reader_qualification_inherited",False)):
        same(g[key],value,"Generation scope "+key)
    need(type(g["model_identity_scope"]) is str and type(g["public_key_scope"]) is str,
         "Explicit saved-record scope")
    same(g["model_before"],g["model_after"],"Source/model before-after identity")
    parameter_values=model_identity(g["model_before"],parameters,physical_signature)
    model_sha=g["model_before"]["sha256"]
    need(type(embedding) is bytes and len(embedding)==12288 and type(mask) is bytes and len(mask)==16,
         "Original complete input words")
    _,emb=words_hex(embedding.hex(),"f",3072)
    _,mask_values=words_hex(mask.hex(),"f",4)
    need(all(v in (0.,1.) for v in mask_values) and sum(mask_values)>0,"Nonempty fixed binary mask")
    expected_input={"embedding_shape":[4,768],"embedding_f32_le_hex":embedding.hex(),
                    "mask_f32_le_hex":mask.hex(),"embedding_sha256":sha(embedding),"mask_sha256":sha(mask)}
    same(g["input"],expected_input,"Full original model inputs")
    same(g["input_after_sha256"],{"embedding":sha(embedding),"mask":sha(mask)},
         "Full after-input identities")
    same(g["counts"],{"policy_nodes":9,"head_outputs":76,"payload_decodes":76,"terminal_caches":73,
         "physical_edges":81,"initial_carry_calls":1,"live_continuation_carry_calls":8,
         "last_output_observations_without_carry":64,"integer_total":1024},"Declared fixed topology")
    need(type(g["policy_nodes"]) is list and len(g["policy_nodes"])==9
         and type(g["leaves"]) is list and len(g["leaves"])==73
         and type(g["edges"]) is list and len(g["edges"])==81
         and type(g["continuations"]) is list and len(g["continuations"])==8,
         "Every fixed original node/terminal/edge/continuation")
    payloads,decoded,feedback,heads=_payloads(g["payloads"],read_file)
    root_physical,_=words_hex(g["policy_nodes"][0]["state"]["physical_f64_le_hex"],"d",16)
    ranges=[]
    common={"root_physical":root_physical,"mask":mask,"model_sha":model_sha,
            "payloads":payloads,"ranges":ranges}
    root=_node(g["policy_nodes"][0],0,dict(common,cache=(0,1,2,3),history=(),
                     remaining=2,stopped=False,steps=4,physical=root_physical),registry)
    nodes=[root];leaves=[];expected_edges=[];held_reports=[]

    def edge(source,action,ki,kd,count,child,terminal):
        expected_edges.append({"source_node":source,"action":action,"kernel_index":ki,
             "kernel_denominator":kd,"action_count":count,"child_node":child,
             "terminal_leaf":terminal,"conditional_probability":pair(F(count,16*kd))})

    def leaf(index,state,cache,history,depth,path,count,stopped):
        record=g["leaves"][index]
        fields(record,("index","state","depth","private_path","count","probability"),
               "Complete terminal record")
        for key,value in (("index",index),("depth",depth),("private_path",list(path)),("count",count)):
            same(record[key],value,"Terminal "+key)
        need(rational(record["probability"])==F(count,1024),"Exact original terminal probability")
        _state(record["state"],**dict(common,cache=cache,history=history,remaining=2-depth,
               stopped=stopped,steps=4 if depth==0 else 8,physical=state["physical"]))
        leaves.append(VerifiedLeaf(cache,path,depth,count,F(count,1024),stopped))

    k=root["counts"]
    leaf(0,root,(0,1,2,3),(),0,(4,),64*k[4],True)
    edge(0,4,0,1,k[4],None,0)
    for branch in range(8):
        action,ei=divmod(branch,2);sign=-1 if ei==0 else 1
        child_id=1+branch;first=4+9*branch
        cache1=list((0,1,2,3));cache1[action]=first;cache1=tuple(cache1)
        history1=((action,first),)
        child=_node(g["policy_nodes"][child_id],child_id,dict(common,cache=cache1,history=history1,
                     remaining=1,stopped=False,steps=8,physical=None),registry)
        nodes.append(child);ell=child["counts"]
        edge(0,action,ei,2,k[action],child_id,None)
        stop_index=1+9*branch
        leaf(stop_index,child,cache1,history1,1,(action,sign,4),2*k[action]*ell[4],True)
        edge(child_id,4,0,1,ell[4],None,stop_index)
        for last in range(4):
            for ej,last_sign in enumerate((-1,1)):
                pid=first+1+2*last+ej;index=stop_index+1+2*last+ej
                cache2=list(cache1);cache2[last]=pid;cache2=tuple(cache2)
                leaf(index,child,cache2,history1+((last,pid),),2,(action,sign,last,last_sign),
                     k[action]*ell[last],False)
                edge(child_id,last,ej,2,ell[last],None,index)
        continuation=g["continuations"][branch]
        fields(continuation,("source_node","child_node","payload","features_f64_le_hex",
                             "held_input_f64_le_hex"),"Complete public continuation")
        for key,value in (("source_node",0),("child_node",child_id),("payload",first)):
            same(continuation[key],value,"Continuation "+key)
        expected_features=(root["readout64"]+tuple(float(i==action) for i in range(5))
            +struct.unpack("<16d",feedback[first])+(0.,1.,0.)+tuple(float(v) for v in mask_values))
        need(len(expected_features)==44,"Complete feature count")
        need(continuation["features_f64_le_hex"]==struct.pack("<44d",*expected_features).hex(),
             "All44 public features from original F64 state/action/decoded feedback/budget/mask")
        _,held=words_hex(continuation["held_input_f64_le_hex"],"d",1)
        held_reports.append(held_consistency(expected_features,parameter_values["projection.weight"],
                                             parameter_values["projection.bias"][0],held[0]))
    same(g["edges"],expected_edges,"Complete ordered actual five-action physical kernel")
    need(len(leaves)==73 and sum(l.count for l in leaves)==1024,"Complete terminal mass")
    # Independent forward accumulation, not the direct common-denominator formula.
    occupancy=[F(0) for _ in nodes];occupancy[0]=F(1)
    terminal_mass=[F(0) for _ in leaves]
    for source in range(9):
        outgoing=[e for e in expected_edges if e["source_node"]==source]
        need(sum((rational(e["conditional_probability"]) for e in outgoing),F(0))==1,
             "Each complete conditional law sums to one")
        for e in outgoing:
            amount=occupancy[source]*rational(e["conditional_probability"])
            if e["child_node"] is None:
                terminal_mass[e["terminal_leaf"]]+=amount
            else:
                need(e["child_node"]>source,"Finite causal node order")
                occupancy[e["child_node"]]+=amount
    need(tuple(terminal_mass)==tuple(l.probability for l in leaves) and sum(terminal_mass,F(0))==1,
         "Independent occurrence flow agrees with every leaf count")
    return VerifiedTree(sha(raw),model_sha,payloads,decoded,feedback,tuple(nodes),tuple(leaves),
                        (min(ranges),max(ranges)),tuple(held_reports),heads)
