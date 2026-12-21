"""Data checks inside existing full endpoint forwards, never an added quality gate."""
import hashlib
import struct
from fractions import Fraction as F

MODALITY_NAMES = ("text","image","audio","video")
FIRST = tuple(4+9*n for n in range(8))


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pair(q):
    return [str(q.numerator),str(q.denominator)]


def compare_context(context, actual, record, origin):
    need(0 <= context < 8 and len(actual["payloads"]) == len(origin["payloads"]) == 76
         and len(record["policy_nodes"]) == len(origin["nodes"]) == 9,"full fixed context")
    payload_rows,first_rows,node_rows = [],[],[]
    for i,(new,old,saved) in enumerate(zip(actual["payloads"],origin["payloads"],record["payloads"])):
        mode = new["mode"]
        need(mode == old["mode"] == MODALITY_NAMES.index(saved["mode"]),"same complete payload index")
        quality = F(new["quality"])
        before = F(*map(int,old["quality_pair"]))
        payload_rows.append({"index":i,"modality":mode,"modality_name":MODALITY_NAMES[mode],
            "before_sha256":sha(old["raw"]),"after_sha256":sha(new["raw"]),
            "complete_bytes_equal":new["raw"] == old["raw"],
            "before_quality":pair(before),"after_quality":pair(quality),"exact_quality_equal":quality == before,
            "head_sha256_equal":old["head_sha256"] == saved["head_f32_sha256"],
            "head_full_words_compared":False})
    for branch,index in enumerate(FIRST):
        new = bytes.fromhex(record["payloads"][index]["feedback_f64_hex"])
        old = struct.pack("<16d",*origin["payloads"][index]["feedback"])
        need(len(new) == len(old) == 128,"complete feedback vectors")
        new32 = struct.pack("<16f",*struct.unpack("<16d",new))
        old32 = struct.pack("<16f",*struct.unpack("<16d",old))
        first_rows.append({"branch":branch,"payload_index":index,"modality":branch//2,
            "modality_name":MODALITY_NAMES[branch//2],"before_f64_hex":old.hex(),"after_f64_hex":new.hex(),
            "before_RNE32_hex":old32.hex(),"after_RNE32_hex":new32.hex(),
            "feedback_f64_bytes_equal":old == new,"feedback_RNE32_bytes_equal":old32 == new32,
            "first_payload_bytes_equal":payload_rows[index]["complete_bytes_equal"],
            "RNE32_is_explicit_conversion_not_a_saved_hidden_model_argument":True})
    for i,(old,new) in enumerate(zip(origin["nodes"],record["policy_nodes"])):
        node_rows.append({"node":i,"state_f32_words_equal":old["state_f32_hex"] == new["state_f32_hex"],
            "policy_f32_words_equal":old["policy_f32_hex"] == new["policy_f32_hex"],
            "Hamilton_counts_equal":old["integer_counts"] == new["integer_counts"],
            "legal_actions_equal":old["legal_actions"] == new["legal_actions"],
            "before_state_f32_hex":old["state_f32_hex"],"after_state_f32_hex":new["state_f32_hex"],
            "before_policy_f32_hex":old["policy_f32_hex"],"after_policy_f32_hex":new["policy_f32_hex"]})

    other = [r for r in payload_rows if r["modality"] != 3]
    need(len(other) == 57 and len([r for r in first_rows if r["modality"] == 3]) == 2,
         "57 nonvideo and two first-video positions")
    return {"context":context,"payloads":payload_rows,"first_feedback":first_rows,"nodes":node_rows,
        "all57_nonvideo_bytes_equal":all(r["complete_bytes_equal"] for r in other),
        "all57_nonvideo_quality_equal":all(r["exact_quality_equal"] for r in other),
        "all8_first_feedback_RNE32_equal":all(r["feedback_RNE32_bytes_equal"] for r in first_rows),
        "all2_first_video_bytes_equal":all(r["first_payload_bytes_equal"] for r in first_rows if r["modality"] == 3),
        "all9_actual_states_equal":all(r["state_f32_words_equal"] for r in node_rows),
        "all9_actual_actors_equal":all(r["policy_f32_words_equal"] for r in node_rows),
        "all9_Hamilton_counts_equal":all(r["Hamilton_counts_equal"] for r in node_rows),
        "no_extra_model_or_codec_calls":True}


def finish(label, cohort, actual_assessment, origin_assessment):
    need(len(cohort) == 8,"complete endpoint cohort")
    contexts = [item["video_invariance"] for item in cohort]
    need([r["context"] for r in contexts] == list(range(8)),"all eight context records")
    law_rows = []
    for law in ("continuous_q","fine64_q","legacy_hamilton16"):
        new,old = actual_assessment["laws"][law],origin_assessment["laws"][law]
        available = new["available"] is True and old["available"] is True
        before,after = old.get("leaf_probabilities"),new.get("leaf_probabilities")
        complete = (available and isinstance(before,list) and isinstance(after,list)
                    and len(before) == len(after) == 8
                    and all(len(row) == 73 for row in before+after))
        rows = None if not complete else [[before[c][i] == after[c][i] for i in range(73)] for c in range(8)]
        law_rows.append({"law":law,"complete":bool(complete),"all_leaf_masses_equal":
            bool(complete and all(all(row) for row in rows)),"leaf_equalities":rows})
    conditions = {
        "first_feedback":all(r["all8_first_feedback_RNE32_equal"] for r in contexts),
        "state":all(r["all9_actual_states_equal"] for r in contexts),
        "actor":all(r["all9_actual_actors_equal"] for r in contexts),
        "Hamilton_counts":all(r["all9_Hamilton_counts_equal"] for r in contexts),
        "nonvideo_bytes":all(r["all57_nonvideo_bytes_equal"] for r in contexts),
        "nonvideo_quality":all(r["all57_nonvideo_quality_equal"] for r in contexts),
        "all_three_physical_laws":all(r["all_leaf_masses_equal"] for r in law_rows)}
    return {"schema":"actual-sparse-video-route-invariance.v1","label":label,
        "modality_names":list(MODALITY_NAMES),"contexts":contexts,"laws":law_rows,
        "actual_conditions":conditions,"all_conditional_invariance_checks_pass":all(conditions.values()),
        "conditional_proof_applicable_only_when_checks_pass":True,
        "not_an_added_original_quality_gate":True,"original96_and_quarter_filter_still_required":True,
        "actual_point_check_is_not_a_uniform_segment_bound":True,
        "extra_model_or_codec_or_VJP_calls":0}
