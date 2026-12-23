"""SOURCE-ONLY persistence and exact post-generation scoring for actual F64 trees.

No old tree schema, Q32 enclosure, new target read or numerical test is run here.
File durability/create-only semantics belong to the explicitly supplied writer.
"""
from dataclasses import dataclass
from fractions import Fraction as F
import math
import struct
import neural_media_codecs as codec
from stateful_recursive import FixedPathPrices, TerminalCache
from stateful_actual import ActualTree, PROFILE, need, sha, canonical

EXTENSIONS = ("txt","png","wav","avi")


def pair(value):
    need(type(value) is F, "Exact Fraction required")
    return [str(value.numerator),str(value.denominator)]


def payload_name(index,mode):
    return "payloads/%03d.%s" % (index,EXTENSIONS[mode])


def identity_record(identity):
    return {"source_profile_sha256":identity.source_profile_sha256,
            "physical_profile":identity.physical_profile,
            "physical_signature":identity.physical_signature,
            "sha256":identity.sha256,
            "parameters":[{"name":r.name,"dtype":r.dtype,"shape":list(r.shape),
                "bytes":r.bytes,"sha256":r.sha256,"requires_grad":r.requires_grad}
                for r in identity.parameters]}


def state_record(state):
    return {"physical_shape":[1,2,4,2],"physical_f64_le_hex":state.physical_f64.hex(),
            "readout_f32_le_hex":state.readout_f32.hex(),"mask_f32_le_hex":state.mask_f32.hex(),
            "remaining":state.remaining,"stopped":state.stopped,
            "physical_macro_steps":state.macro_steps,"payload_cache":list(state.cache),
            "observed_history":[{"action":a,"payload":p} for a,p in state.history],
            "public_key_sha256":state.public_key_sha256}


def generation_record(tree):
    need(type(tree) is ActualTree, "New actual generated tree required")
    need((len(tree.payloads),len(tree.nodes),len(tree.leaves),len(tree.edges),
          len(tree.continuations))==(76,9,73,81,8), "Complete actual namespace")
    need(tree.identity==tree.identity_after,"Unchanged active model")
    payloads=[]
    for i,p in enumerate(tree.payloads):
        payloads.append({"index":i,"mode":codec.MODES[p.mode],"mode_index":p.mode,
            "source_node":p.source_node,"private_innovation":p.private_innovation,
            "original_file":payload_name(i,p.mode),"bytes":len(p.raw),"sha256":sha(p.raw),
            "decoded_valid":p.decoded[0],"decode_status":p.decoded[2],
            "decoded_value_count":len(p.decoded[1]),"feedback_f64_le_hex":p.feedback_f64.hex(),
            "head_shape":list(p.head_shape),"head_f32_bytes":p.head_bytes,
            "head_f32_sha256":p.head_f32_sha256})
    nodes=[{"index":i,"state":state_record(n.state),"policy_f32_le_hex":n.policy_f32.hex(),
            "normalized_represented_probabilities":[pair(q) for q in n.normalized_probabilities],
            "integer_counts":list(n.counts)} for i,n in enumerate(tree.nodes)]
    leaves=[{"index":i,"state":state_record(leaf.state),"depth":leaf.depth,
             "private_path":list(leaf.private_path),"count":leaf.count,
             "probability":pair(leaf.probability)} for i,leaf in enumerate(tree.leaves)]
    edges=[{"source_node":e.source_node,"action":e.action,"kernel_index":e.kernel_index,
            "kernel_denominator":e.kernel_denominator,"action_count":e.action_count,
            "child_node":e.child_node,"terminal_leaf":e.terminal_leaf,
            "conditional_probability":pair(e.conditional_probability)} for e in tree.edges]
    need(sum(l.count for l in tree.leaves)==1024,"Exact count total")
    return {"schema":"stateful-f64-actual-generation-v1","profile":PROFILE,
        "model_before":identity_record(tree.identity),"model_after":identity_record(tree.identity_after),
        "model_identity_scope":"Active base12/body4/projection2; unused old flow is excluded. Full checkpoint bytes are an external required retention input.",
        "input":{"embedding_shape":[4,768],"embedding_f32_le_hex":tree.input_embedding_f32.hex(),
                 "mask_f32_le_hex":tree.input_mask_f32.hex(),
                 "embedding_sha256":sha(tree.input_embedding_f32),"mask_sha256":sha(tree.input_mask_f32)},
        "input_after_sha256":{"embedding":tree.input_after_sha256[0],"mask":tree.input_after_sha256[1]},
        "payloads":payloads,"policy_nodes":nodes,"leaves":leaves,"edges":edges,
        "continuations":[{"source_node":s.source_node,"child_node":s.child_node,"payload":s.payload,
              "features_f64_le_hex":s.features_f64.hex(),"held_input_f64_le_hex":s.held_input_f64.hex()}
              for s in tree.continuations],
        "counts":{"policy_nodes":9,"head_outputs":76,"payload_decodes":76,"terminal_caches":73,
                  "physical_edges":81,"initial_carry_calls":1,"live_continuation_carry_calls":8,
                  "last_output_observations_without_carry":64,"integer_total":1024},
        "public_key_scope":"Model identity plus complete F64 initial/current state, mask, initial/current actual cache and ordered action/actual-payload history; no occurrence index, context ID or innovation label.",
        "raw_head_words_retained":False,"all_actual_payload_bytes_required":True,
        "decoder_and_feedback_replay_possible_from_retained_payloads":True,
        "head_inference_or_raw_head_serialization_independently_replayed":False,
        "targets_read_during_generation":0,"quality_calls_during_generation":0,
        "rng_calls":0,"optimizer_calls":0,"Q32_or_CE_evaluation":False,
        "old_tree_or_reader_qualification_inherited":False}


def write_generation(tree,put):
    """Write 76 original media plus GENERATION.json through a create-only writer.

    A callback exception propagates; already written prefixes must be retained.
    This function does not supply a process/file-system completion certificate.
    """
    need(callable(put),"Explicit private byte writer required")
    record=generation_record(tree);raw=canonical(record)
    need(len(raw)<=1048576,"Bounded generation metadata record")
    for i,p in enumerate(tree.payloads):
        put(payload_name(i,p.mode),p.raw)
    put("GENERATION.json",raw)
    return {"bytes":len(raw),"sha256":sha(raw),"payload_files":76}


@dataclass(frozen=True)
class ActualEvaluation:
    generation_sha256: str
    target_identities: tuple
    prices: FixedPathPrices
    payload_qualities: tuple
    modal_by_leaf: tuple
    joint_by_leaf: tuple
    charge_f64_by_leaf: tuple
    fee_by_leaf: tuple
    reward_by_leaf: tuple
    all_valid_by_leaf: tuple
    text_nonempty_by_leaf: tuple


def score_actual_tree(tree,target_payloads,prices):
    """Exact saved-codec scoring after complete target-free generation.

    The score is the original joint-quality definition. Targets are only decoded
    here. Prices are the original FixedPathPrices terminal-equivalent contract,
    summed by that source in binary64, then represented exactly as Fractions.
    No reward clipping/Q32/CE, preference fitting or target-informed action occurs.
    """
    need(type(tree) is ActualTree and type(prices) is FixedPathPrices,
         "Exact generated tree and explicit fixed path prices required")
    prices.check()
    need(type(target_payloads) is tuple and len(target_payloads)==4
         and all(type(raw) is bytes and len(raw)<=codec.PAYLOAD_CAP for raw in target_payloads),
         "Four complete original target byte payloads required")
    generated_raw=canonical(generation_record(tree))
    targets=tuple(codec.decode(m,raw) for m,raw in enumerate(target_payloads))
    need(all(t[0] for t in targets),"All fixed targets must decode validly")
    target_ids=tuple((m,len(raw),sha(raw)) for m,raw in enumerate(target_payloads))
    qualities=tuple(codec.quality(p.mode,p.decoded,targets[p.mode]) for p in tree.payloads)
    modal,joint,charges,fees,rewards,valid,text_nonempty=[],[],[],[],[],[],[]
    for leaf in tree.leaves:
        q=tuple(qualities[i] for i in leaf.state.cache)
        g=codec.joint_quality(q)
        terminal=TerminalCache(leaf.state.cache,leaf.depth,leaf.private_path)
        charged=prices.charge(terminal)
        need(type(charged) is float and math.isfinite(charged),"Finite represented path charge")
        fee=F.from_float(charged)
        modal.append(q);joint.append(g);charges.append(charged);fees.append(fee);rewards.append(g-fee)
        decoded=tuple(tree.payloads[i].decoded for i in leaf.state.cache)
        valid.append(all(x[0] for x in decoded))
        text_nonempty.append(decoded[0][0] and bool(decoded[0][1]))
    return ActualEvaluation(sha(generated_raw),target_ids,prices,qualities,tuple(modal),
        tuple(joint),tuple(charges),tuple(fees),tuple(rewards),tuple(valid),tuple(text_nonempty))


def evaluation_record(tree,evaluation):
    need(type(tree) is ActualTree and type(evaluation) is ActualEvaluation,
         "New generation/evaluation pair required")
    need(sha(canonical(generation_record(tree)))==evaluation.generation_sha256,
         "Evaluation belongs to these exact generation records")
    fields=(evaluation.modal_by_leaf,evaluation.joint_by_leaf,evaluation.charge_f64_by_leaf,
            evaluation.fee_by_leaf,evaluation.reward_by_leaf,evaluation.all_valid_by_leaf,
            evaluation.text_nonempty_by_leaf)
    need(len(evaluation.payload_qualities)==76 and all(len(x)==73 for x in fields),
         "All scored payloads and terminals must be retained")
    def mean(values):
        return sum((leaf.probability*v for leaf,v in zip(tree.leaves,values)),F(0))
    def number(value):
        if type(value) is int:
            return {"kind":"integer","value":str(value)}
        need(type(value) is float and math.isfinite(value),"Fixed native price")
        return {"kind":"binary64","hex":struct.pack("<d",value).hex(),
                "exact":pair(F.from_float(value))}
    prices=evaluation.prices
    leaves=[]
    for i,leaf in enumerate(tree.leaves):
        leaves.append({"index":i,"probability":pair(leaf.probability),
            "modal_quality":[pair(q) for q in evaluation.modal_by_leaf[i]],
            "joint_quality":pair(evaluation.joint_by_leaf[i]),
            "charge_f64_le_hex":struct.pack("<d",evaluation.charge_f64_by_leaf[i]).hex(),
            "fee":pair(evaluation.fee_by_leaf[i]),"net_reward":pair(evaluation.reward_by_leaf[i]),
            "all_payloads_valid":evaluation.all_valid_by_leaf[i],
            "text_valid_nonempty":evaluation.text_nonempty_by_leaf[i]})
    return {"schema":"stateful-f64-actual-post-generation-score-v1",
        "generation_sha256":evaluation.generation_sha256,
        "targets":[{"mode":codec.MODES[m],"bytes":n,"sha256":h} for m,n,h in evaluation.target_identities],
        "prices":{"initial":number(prices.initial),"transition":number(prices.transition),
                  "emission":[number(v) for v in prices.emission],"stop":number(prices.stop),
                  "units":prices.units,"description":prices.description,
                  "timing":"terminal-equivalent; not actual running-cost timing",
                  "sum_semantics":"Unmodified FixedPathPrices.charge binary64 additions, then exact Fraction of the resulting word"},
        "payload_qualities":[pair(q) for q in evaluation.payload_qualities],"leaves":leaves,
        "expected":{"modal_quality":[pair(mean([q[m] for q in evaluation.modal_by_leaf])) for m in range(4)],
            "joint_quality":pair(mean(evaluation.joint_by_leaf)),"fee":pair(mean(evaluation.fee_by_leaf)),
            "net_reward":pair(mean(evaluation.reward_by_leaf)),
            "all_payloads_valid_probability":pair(mean([F(int(v)) for v in evaluation.all_valid_by_leaf])),
            "text_valid_nonempty_probability":pair(mean([F(int(v)) for v in evaluation.text_nonempty_by_leaf])),
            "explicit_STOP_probability":pair(mean([F(int(l.state.stopped)) for l in tree.leaves])),
            "refinement_depth":pair(mean([F(l.depth) for l in tree.leaves]))},
        "calls":{"payload_quality":76,"joint_quality":73,"target_decodes":4,
                 "model_or_head_or_policy_or_phase_reexecuted":0},
        "scope":"One fixed input's actual count16 law and original byte-quality definition; no semantic or generalization claim.",
        "Q32_or_CE_value_claimed":False}


def write_evaluation(tree,evaluation,put):
    need(callable(put),"Explicit private score writer required")
    raw=canonical(evaluation_record(tree,evaluation))
    need(len(raw)<=1048576,"Bounded score metadata record")
    put("SCORES.json",raw)
    return {"bytes":len(raw),"sha256":sha(raw)}
