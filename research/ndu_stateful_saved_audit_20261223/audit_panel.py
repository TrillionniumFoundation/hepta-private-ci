"""Independent before/after actual-law panels and policy-count diagnostics."""
from dataclasses import dataclass
from fractions import Fraction as F
from collections import Counter
import math
import struct
from audit_words import need,fields,same,parse,sha,pair,rational,ce_value,MODES
from audit_generation import verify_generation
from audit_scores import (verify_scores,target_quality,pairing_summary,stage_aggregate,_mean)


@dataclass(frozen=True)
class StageAudit:
    stage: str
    nodes: tuple
    probabilities: tuple
    rewards: tuple
    result: dict


def verify_pair_record(raw,tree,source_context,target_context,target_bytes,targets):
    r=parse(raw)
    _,modal,joint=target_quality(tree,targets)
    expected={"schema":"stateful-actual-original-codec-cross-target-v1",
        "source_context":source_context,"target_context":target_context,
        "generation_sha256":tree.generation_sha256,
        "targets":[{"mode_index":m,"bytes":len(v),"sha256":sha(v)} for m,v in enumerate(target_bytes)],
        "leaves":[{"index":i,"probability":pair(leaf.probability),
              "modal_quality":[pair(q) for q in modal[i]],"joint_quality":pair(joint[i])}
              for i,leaf in enumerate(tree.leaves)],
        "expected":{"modal_quality":[pair(_mean(tree,[q[m] for q in modal])) for m in range(4)],
                    "joint_quality":pair(_mean(tree,joint))},
        "raw_original_codec_quality":True,"normalized_training_proxy":False,
        "fee_in_content_pairing":False,"new_model_calls_during_rescoring":0}
    same(r,expected,"Every full cross-target raw-codec ledger cell/leaf")
    return tuple(_mean(tree,[q[m] for q in modal]) for m in range(4))+(_mean(tree,joint),)


def audit_stage(bundle,stage,parameters,inputs):
    need(stage in ("before","after"),"Fixed stage")
    prefix="actual/"+stage
    rows=[];scores=[];nodes=[];generation_rows=[];registry={}
    all_rewards=[];all_probabilities=[];inventory={};price_text=None
    def read(name):
        raw=bundle.read(prefix+"/"+name)
        record={"bytes":len(raw),"sha256":sha(raw)}
        if name in inventory:
            need(inventory[name]==record,"Unchanged repeated saved original")
        else:
            inventory[name]=record
        return raw
    model_sha=None
    for position,context in enumerate(range(8,16)):
        folder="context_%02d/"%context
        tree=verify_generation(read(folder+"GENERATION.json"),
             lambda name,folder=folder:read(folder+name),parameters=parameters,
             physical_signature=inputs.physical_signature,embedding=inputs.embeddings[position],
             mask=inputs.masks[position],registry=registry)
        if model_sha is None:
            model_sha=tree.model_sha256
        need(tree.model_sha256==model_sha,"One fixed complete model per eight-input panel")
        score=verify_scores(read(folder+"SCORES.json"),tree,target_bytes=inputs.target_bytes[position],
                            targets=inputs.targets[position],expected_price_text=price_text)
        price_text=score.price_text
        row=[]
        for j,target in enumerate(range(8,16)):
            raw=read("pairing/context_%02d/target_%02d.json"%(context,target))
            need(len(raw)<=131072,"Original pairing record cap")
            row.append(verify_pair_record(raw,tree,context,target,inputs.target_bytes[j],inputs.targets[j]))
        need(tuple(rational(x) for x in score.expected["modal_quality"])+(rational(score.expected["joint_quality"]),)
             ==row[position],"Own-target metrics equal independent pairing diagonal")
        rows.append(tuple(row));scores.append(score);nodes.append(tree.nodes)
        all_rewards.extend(score.rewards)
        all_probabilities.extend(l.probability/8 for l in tree.leaves)
        generation_rows.append({"context":context,"generation_sha256":tree.generation_sha256,
            "model_sha256":tree.model_sha256,"physical_coordinate_range":list(tree.physical_range),
            "exact_expected":score.expected,"conditional_CE":score.ce,
            "held_dot_tanh_checks":list(tree.held_comparisons),
            "head_word_identity_metadata_only":list(tree.head_identities)})
    need(len(inventory)==688,"Every full original tree/media/score/pairing file")
    original_names={n[len(prefix)+1:] for n in bundle.names if n.startswith(prefix+"/")}
    need(original_names==set(inventory)|{"PANEL_SUMMARY.json"},"Exact689-file actual panel, no extras")
    total=sum(v["bytes"] for v in inventory.values())
    summary=parse(bundle.read(prefix+"/PANEL_SUMMARY.json"))
    fields(summary,("schema","stage","contexts","model_identity_sha256","diagonal","pairing","counts",
           "all_eight_trees_precede_target_scoring","CE_computed_here","codec_quality",
           "fees_in_content_pairing","model_selection_or_update","raw_files_before_summary",
           "raw_bytes_before_summary","files_before_summary","scope"),"Exact panel summary schema")
    same(summary["schema"],"stateful-actual-fixed-train-panel-v1","New panel source")
    same(summary["stage"],stage,"Fixed panel stage");same(summary["contexts"],list(range(8,16)),"Train order")
    same(summary["model_identity_sha256"],model_sha,"Single panel model identity")
    same(summary["files_before_summary"],inventory,"Every original panel file SHA and size")
    same(summary["raw_files_before_summary"],688,"Fixed prefix file count")
    same(summary["raw_bytes_before_summary"],total,"Full original raw extent")
    need(total+len(bundle.read(prefix+"/PANEL_SUMMARY.json"))<=33554432,"Frozen original per-stage cap")
    diagonal=[{"context":context,"generation_sha256":row["generation_sha256"],
        "joint_quality":score.expected["joint_quality"],"fee":score.expected["fee"],
        "net_reward":score.expected["net_reward"]}
        for context,row,score in zip(range(8,16),generation_rows,scores)]
    same(summary["diagonal"],diagonal,"All exact original own-target means")
    pairing=pairing_summary(tuple(rows))
    same(summary["pairing"],pairing["metrics"],"All320 exact content-matrix cells and derived means")
    same(summary["counts"],{"trees":8,"policy_nodes":72,"payloads":608,"leaves":584,"physical_edges":648,
        "leaf_target_pairs":4672,"content_matrix_cells":320,"raw_codec_payload_quality_calls":4864,
        "joint_quality_calls":4672,"target_decode_calls":256,"generation_phase_calls":72,
        "head_calls":608,"actor_calls":72},"Recorded prescribed operation counts")
    for key,value in (("all_eight_trees_precede_target_scoring",True),("CE_computed_here",False),
                      ("fees_in_content_pairing",False),("model_selection_or_update",False)):
        same(summary[key],value,"Fixed producer scope "+key)
    aggregate=stage_aggregate(scores)
    aggregate["pooled_uniform_context_CE"]=ce_value(tuple(all_rewards),tuple(all_probabilities))
    aggregate["mean_modal_quality"]=[pair(sum((rational(s.expected["modal_quality"][m]) for s in scores),F(0))/8)
                                      for m in range(4)]
    for key in ("all_payloads_valid_probability","text_valid_nonempty_probability",
                "explicit_STOP_probability","refinement_depth"):
        aggregate["mean_"+key]=pair(sum((rational(s.expected[key]) for s in scores),F(0))/8)
    result={"schema":"stateful-independent-actual-panel-audit-v1","stage":stage,
        "model_sha256":model_sha,"files":689,"original_file_identity_count":689,
        "contexts":generation_rows,"pairing":pairing,"aggregate":aggregate,
        "source_order_claim":"Source-audited all-eight-generations-before-scoring; static output bytes alone cannot establish runtime temporal isolation.",
        "independently_reexecuted":{"model":False,"physics":False,"head":False,"policy":False,
                                   "decoder":True,"feedback":True,"exact_original_quality":True},
        "physical_state_scope":"Full finite F64 words, exact terminal/carry cache inheritance, readout/cast, public feature and key reconstruction; no ODE transition replay.",
        "raw_head_scope":"Actual-generation heads were not retained as tensors: only their source-bound layout/SHA metadata is checked."}
    return StageAudit(stage,tuple(nodes),tuple(all_probabilities),tuple(all_rewards),result)


def _median(values):
    values=sorted(values)
    n=len(values)
    return values[n//2] if n%2 else (values[n//2-1]+values[n//2])/2


def compare_policies(before,after):
    need(before.stage=="before" and after.stage=="after" and len(before.nodes)==len(after.nodes)==8,
         "One complete before/after pair")
    count_hist=Counter();changed_hist=Counter();l1_hist=Counter();rows=[];tvs=[];maxchanges=[]
    for position,(old_nodes,new_nodes) in enumerate(zip(before.nodes,after.nodes)):
        need(len(old_nodes)==len(new_nodes)==9,"Every occurrence actor")
        for node,(a,b) in enumerate(zip(old_nodes,new_nodes)):
            raw_a=struct.unpack("<5f",a["policy_f32"]);raw_b=struct.unpack("<5f",b["policy_f32"])
            delta=tuple(v-u for u,v in zip(a["counts"],b["counts"]))
            key=",".join(map(str,delta));count_hist[key]+=1
            changed=sum(d!=0 for d in delta);l1=sum(abs(d) for d in delta)
            changed_hist[str(changed)]+=1;l1_hist[str(l1)]+=1
            differences=tuple(abs(F.from_float(v)-F.from_float(u)) for u,v in zip(raw_a,raw_b))
            tv=sum((abs(v-u) for u,v in zip(a["normalized"],b["normalized"])),F(0))/2
            all_equal=len(set(a["normalized"]))==1
            old_extra=tuple(i for i in range(5) if a["counts"][i]>1+a["floors"][i])
            new_extra=tuple(i for i in range(5) if b["counts"][i]>1+b["floors"][i])
            tie_move=(all_equal and a["floors"]==b["floors"]==(2,2,2,2,2)
                      and a["left"]==b["left"]==1 and old_extra!=new_extra)
            row={"context":8+position,"occurrence":node,
              "before_f32_le_hex":a["policy_f32"].hex(),"after_f32_le_hex":b["policy_f32"].hex(),
              "before_counts":list(a["counts"]),"after_counts":list(b["counts"]),"count_delta":list(delta),
              "count_L1":l1,"count_law_TV":pair(F(l1,32)),
              "max_represented_probability_absolute_change":pair(max(differences)),
              "normalized_represented_policy_TV":pair(tv),"before_uniform":all_equal,
              "before_uniform_count16":a["counts"]==(4,3,3,3,3),
              "uniform_residual_tie_extra_count_reassigned":tie_move,
              "physical_words_changed":a["physical"]!=b["physical"],
              "observed_history_payload_bytes_changed":a["history_raw"]!=b["history_raw"],
              "current_cache_payload_bytes_changed":a["cache_raw"]!=b["cache_raw"]}
            rows.append(row);tvs.append(tv);maxchanges.append(max(differences))
    need(len(rows)==72,"All72 matched structural occurrences")
    return {"schema":"stateful-before-after-count-policy-diagnostic-v1","rows":rows,
       "count_delta_vector_histogram":dict(sorted(count_hist.items())),
       "changed_action_count_histogram":dict(sorted(changed_hist.items())),
       "count_L1_histogram":dict(sorted(l1_hist.items())),
       "nodes_with_count_changes":sum(r["count_L1"]>0 for r in rows),
       "nodes_with_changed_f32_policy":sum(r["before_f32_le_hex"]!=r["after_f32_le_hex"] for r in rows),
       "uniform_tie_extra_count_moves":sum(r["uniform_residual_tie_extra_count_reassigned"] for r in rows),
       "max_normalized_policy_TV":pair(max(tvs)),"mean_normalized_policy_TV":pair(sum(tvs,F(0))/72),
       "median_normalized_policy_TV":pair(_median(tvs)),
       "max_raw_f32_probability_absolute_change":pair(max(maxchanges)),
       "matched_by":"Context and fixed occurrence path, not identical physical state/history after update.",
       "interpretation":"A discontinuous count tie reassignment is not by itself evidence of learned conditional control.",
       "model_or_actor_calls":0}


def compare_stages(before,after):
    a=before.result["aggregate"];b=after.result["aggregate"]
    exact={}
    for name in ("mean_raw_joint_quality","mean_research_fee","mean_net_reward",
                 "mean_all_payloads_valid_probability","mean_text_valid_nonempty_probability",
                 "mean_explicit_STOP_probability","mean_refinement_depth"):
        exact[name]=pair(rational(b[name])-rational(a[name]))
    exact["mean_modal_quality"]=[pair(rational(v)-rational(u))
                                for u,v in zip(a["mean_modal_quality"],b["mean_modal_quality"])]
    matching={}
    for m in MODES+("joint",):
        old=before.result["pairing"]["metrics"][m];new=after.result["pairing"]["metrics"][m]
        matching[m]={key:pair(rational(new[key])-rational(old[key]))
                     for key in ("D_correct","B_off_diagonal","D_minus_B","D_minus_U")}
    return {"schema":"stateful-actual-before-after-summary-v1","exact_after_minus_before":exact,
       "content_pairing_after_minus_before":matching,
       "mean_conditional_CE_after_minus_before_f64":
           b["mean_eight_conditional_CE_f64"]-a["mean_eight_conditional_CE_f64"],
       "pooled_CE_after_minus_before_f64":
           b["pooled_uniform_context_CE"]["value_f64"]-a["pooled_uniform_context_CE"]["value_f64"],
       "CE_is_not_Q32_or_outward_certified":True,
       "separation":"Actual raw codec quality/fee/CE and content matching are reported separately; normalized proxy is not substituted.",
       "selection":"Exactly the fixed before and one after candidate; no selection on these results.",
       "cohort":"Eight reused training contexts; no evaluation or generalization claim."}
