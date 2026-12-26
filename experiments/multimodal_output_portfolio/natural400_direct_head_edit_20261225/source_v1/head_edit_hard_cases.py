"""Small synthetic payload acceptance using unchanged original head/codecs.

The two declared synthetic feature rows do not establish a real full400
generator pair or a natural-data CE gate.
"""
from fractions import Fraction as Q
import numpy as np
import natural400_heads as heads
import natural400_media as media
import memory_codec as memory
import neural_media_codecs as codec
from head_edit_materialize import apply_single_feature_edits
from head_edit_math_cases import ROW,DIAGONAL,GUARD,MARGIN
from head_quantization import text_alignment


def run_hard(store,bank,budget):
    observed=(tuple(b"A_"),(128,)*3072,(0,)*16000,(128,)*12288)
    targets=[list(tuple(b"AB")),list(observed[1]),list(observed[2]),list(observed[3])]
    targets[1][792],targets[2][4000],targets[3][3072]=255,1,127
    raw_observed=tuple(store.call("observed_encode_"+str(m),
        lambda m=m:memory.serialize_integers(m,observed[m])) for m in range(4))
    packet=store.call("observed_packet",lambda:media.admit_packet(raw_observed))
    raw_targets=tuple(store.call("target_encode_"+str(m),
        lambda m=m:memory.serialize_integers(m,tuple(targets[m]))) for m in range(4))
    decoded_targets=tuple(store.call("target_decode_"+str(m),
        lambda m=m:codec.decode(m,raw_targets[m])) for m in range(4))
    aligned=store.call("text_offline_alignment",lambda:text_alignment(
        raw_observed[0],packet.memories[0].missing,raw_targets[0]))
    if aligned!=((1,66),):raise AssertionError("Synthetic observed-byte alignment")
    weights=tuple(np.zeros((d,16),dtype="<f8") for d in heads.DIMENSIONS)
    biases=tuple(np.zeros(d,dtype="<f8") for d in heads.DIMENSIONS)
    weights[0][0,0]=-0.0;biases[0][-1]=-0.0
    owner=store.call("original_full_head_owner",lambda:heads.make_owner(weights,biases))
    numeric=tuple({"mode":m,"offset":offset,"target":target,"guard":GUARD,
                   "diagonal":DIAGONAL,"solution":bank[(m,target)]["solution"]}
                  for m,offset,target in ((1,792,255),(2,4000,1),(3,3072,127)))
    text=({"position":1,"target":66,"margin":MARGIN,"diagonal":(Q(1),)*(94*17),
           "solution":bank["text"]["solution"]},)
    edited=store.call("materialize_four_selected_blocks",lambda:
        apply_single_feature_edits(owner,ROW,packet,numeric,text,budget))
    features=np.zeros((2,16),dtype="<f8")
    features[0]=np.frombuffer(ROW.words,dtype="<f8")
    store.capture("synthetic_feature_rows",features)
    tapes=tuple(store.call(name,lambda candidate=candidate:heads.forward(candidate,features))
                for name,candidate in (("old_head_forward",owner),
                                       ("new_head_forward",edited["owner"])))
    emitted,scores={},{}
    for generation,tape in zip(("old","new"),tapes):
        for k,label in enumerate(("selected_query_row","static_fixture_row")):
            name=generation+"_"+label
            payload=store.call(name+"_compose",lambda k=k,tape=tape:media.compose(
                packet,tuple(tape.outputs[m][k] for m in range(4))))
            result=store.call(name+"_hard_score",lambda payload=payload:
                              media.exact_reward(packet,payload,decoded_targets))
            emitted[name],scores[name]=payload,result
    store.event("hard_outputs_before_assert",{
        "new_query":emitted["new_selected_query_row"],"old_query":emitted["old_selected_query_row"],
        "scores":scores,"edited_owner":edited["owner"].identity})
    actual=emitted["new_selected_query_row"]
    if actual["payloads"]!=raw_targets or scores["new_selected_query_row"]["joint"]!=1:
        raise AssertionError("Original hard composer does not emit every fixed target byte")
    if emitted["old_selected_query_row"]["payloads"][0]!=b"A!":
        raise AssertionError("Original smallest-ASCII tie rule differs")
    if edited["total_words"]!=812736 or edited["unchanged_words"]+edited["changed_words"]!=812736:
        raise AssertionError("Complete original head word accounting")
    if any(x["target_accesses"]!=0 for x in emitted.values()):
        raise AssertionError("Target-free compose contract")
    result={"passed":True,"scope":"synthetic selected-output acceptance only",
        "head_forward_calls":2,"complete_feature_rows_evaluated":4,
        "compose_calls":4,"score_calls":4,"actual_hard_payloads":16,
        "original_owner":owner.identity,"edited_owner":edited["owner"].identity,
        "fixed_original_baseline_score":scores["old_static_fixture_row"],
        "same_edited_head_static_score":scores["new_static_fixture_row"],
        "edited_query_score":scores["new_selected_query_row"],
        "same_candidate_owner_used_for_both_new_feature_rows":True,
        "feature_pair_is_a_real_generator_pair":False,
        "complete_C0_or_policy_CE_acceptance_performed":False,
        "one_atom_fee_illustration":{
            "price":Q(1,2000),"static_work":15,"one_refinement_dynamic_work":34,
            "same_new_head_static":scores["new_static_fixture_row"]["joint"]-Q(15,2000),
            "new_query":scores["new_selected_query_row"]["joint"]-Q(34,2000),
            "not_a_floor_policy_evaluation":True},
        "all_visible_original_words_preserved":True,"edited_parameter_words":edited["changed_words"],
        "static_payload_sha256":tuple(x["sha256"] for x in emitted["new_static_fixture_row"]["visible"])}
    store.capture("hard_acceptance_complete",result)
    store.passed("original_hard_payload_and_same_head_static")
    return {"owner":owner,"packet":packet,"numeric":numeric,"text":text},result
