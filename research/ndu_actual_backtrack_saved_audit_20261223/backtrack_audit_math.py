"""Independent three-step word replay and all24 original-codec trees.

Only saved arrays and payloads are read. No producer, model, ODE, autograd,
encoder, or selection implementation is imported.
"""
from fractions import Fraction as F
import math
import struct
from types import SimpleNamespace
from audit_words import need,fields,same,parse,sha,rational,pair,ce_value,unpack,ACTIVE,MODES
from audit_originals import identity
from audit_parameters import FULL,read_arrays,reduction_match
from audit_generation import verify_generation
from audit_scores import verify_scores,charge,joint_quality
from backtrack_audit_inputs import CONTEXTS,LABELS

STEPS=(1/32,1/128,1/512)
FACTORS=(1/4,1/16,1/64)
MARGIN=F(1,1000000)
EXACT_KEYS=("modal_quality","joint_quality","fee","net_reward","all_payloads_valid_probability",
            "text_valid_nonempty_probability","explicit_STOP_probability","refinement_depth")


def word(v):
    need(type(v) is float and math.isfinite(v),"Finite represented F64")
    return {"value":v,"hex_le":struct.pack("<d",v).hex(),"represented_exact":pair(F.from_float(v))}


def replay_proposal(science,inputs,index):
    label=LABELS[index];prefix="candidates/"+label
    blocks,_,info=read_arrays(science,prefix+"/parameters",FULL)
    r=science.json(prefix+"/PROPOSAL.json")
    fields(r,("schema","label","original_norm_metadata","original_step_f64","factor_f64","step_f64",
              "blocks","full_blocks","active_blocks","active_coordinates","unused_coordinates",
              "before_identity","gradient_identity","arithmetic","interpolation_of_old_after",
              "new_gradient_or_norm","previous_candidate_as_start"),"Exact fixed proposal schema")
    constant={"schema":"actual-backtrack-independent-fixed-proposal-v1","label":label,
        "original_norm_metadata":inputs.original_proposal["global_gradient_l2"],
        "original_step_f64":word(.125),"factor_f64":word(FACTORS[index]),"step_f64":word(STEPS[index]),
        "full_blocks":22,"active_blocks":18,"active_coordinates":825228,"unused_coordinates":1968,
        "before_identity":{"bytes":inputs.before_info["words_bytes"],"sha256":inputs.before_info["words_sha256"]},
        "gradient_identity":{"bytes":inputs.gradient_info["words_bytes"],"sha256":inputs.gradient_info["words_sha256"]},
        "arithmetic":"Separate eager F64 gradient multiplication, addition, box clamp, cast to original dtype",
        "interpolation_of_old_after":False,"new_gradient_or_norm":False,"previous_candidate_as_start":False}
    for k,v in constant.items():same(r[k],v,"Proposal field "+k)
    need(type(r["blocks"]) is list and len(r["blocks"])==22,"All complete proposal block records")
    rows=[];total_changed=total_clipped=active_coordinates=unused_coordinates=0
    for (name,shape,dtype),observed in zip(FULL,r["blocks"]):
        before=inputs.before[name];after=blocks[name]
        if name not in inputs.gradient:
            same(after,before,"Every unused flow word stays original")
            expected={"name":name,"active":False,"clipped_coordinates":0,"word_changes":0}
            same(observed,expected,"Inactive block record");unused_coordinates+=math.prod(shape)
            rows.append({**expected,"before":identity(before),"after":identity(after)})
            continue
        old=unpack(before,dtype,shape);grad=unpack(inputs.gradient[name],dtype,shape)
        new=unpack(after,dtype,shape);width=4 if dtype=="<f4" else 8;code="<f" if width==4 else "<d"
        bound=1 if name in ("phase.U_0","phase.U_1","projection.weight") else 4
        expected_bytes=bytearray();clipped_count=changes=0;delta_squares=[]
        for j,(o,g,a) in enumerate(zip(old,grad,new)):
            product=g*STEPS[index]
            trial=o+product
            need(math.isfinite(product) and math.isfinite(trial),"Finite separate F64 mul then add")
            clipped=max(-bound,min(bound,trial));clipped_count+=int(clipped!=trial)
            out=struct.pack(code,clipped)
            need(out==after[j*width:(j+1)*width],"Every independently replayed serialized candidate word")
            expected_bytes.extend(out);changes+=int(out!=before[j*width:(j+1)*width])
            need(abs(a)<=bound,"Every saved candidate in its original box")
            delta_squares.append((a-o)*(a-o))
        need(bytes(expected_bytes)==after,"Complete proposal block extent")
        fields(observed,("name","active","box","clipped_coordinates","word_changes","actual_delta_l2"),
               "Complete active block metadata")
        for k,v in {"name":name,"active":True,"box":bound,
                    "clipped_coordinates":clipped_count,"word_changes":changes}.items():
            same(observed[k],v,"Independent proposal metadata")
        l2=math.sqrt(math.fsum(delta_squares))
        reduction=reduction_match(observed["actual_delta_l2"],l2,len(old),name+" saved delta L2")
        rows.append({"name":name,"dtype":dtype,"shape":list(shape),"active":True,"box":bound,
            "before":identity(before),"gradient":identity(inputs.gradient[name]),"after":identity(after),
            "clipped_coordinates":clipped_count,"word_changes":changes,
            "independent_delta_l2":l2,"reduction_consistency":reduction})
        total_changed+=changes;total_clipped+=clipped_count;active_coordinates+=len(old)
    need(active_coordinates==825228 and unused_coordinates==1968,"Every active/inactive coordinate accounted")
    return blocks,{"schema":"backtrack-independent-proposal-words-v1","label":label,"checkpoint":info,
        "step":word(STEPS[index]),"full_blocks":22,"active_blocks":18,"active_coordinates":active_coordinates,
        "unused_coordinates":unused_coordinates,"blocks":rows,"changed_words":total_changed,
        "clipped_coordinates":total_clipped,"update_words_recomputed":True,
        "gradient_or_global_norm_recomputed":False,"live_storage_or_requires_grad_revalidated":False}


def baseline_rows(inputs):
    """Fixed prior audited scores: recheck algebra/fees/CE, not absent payloads."""
    result=[]
    for context,s in zip(CONTEXTS,inputs.baseline_scores):
        need(s["schema"]=="stateful-f64-actual-post-generation-score-v1" and len(s["leaves"])==73,
             "Complete fixed prior score record")
        ps=[];rewards=[];qrows=[];gs=[];fees=[];valid=[];nonempty=[];stops=[];depths=[]
        for i,row in enumerate(s["leaves"]):
            same(row["index"],i,"Fixed baseline terminal order")
            p=rational(row["probability"]);q=tuple(rational(x) for x in row["modal_quality"])
            need(p>0 and (p*1024).denominator==1,"Baseline positive count/1024 law")
            g=joint_quality(q)
            if i==0:path=(4,);depth=0
            else:
                branch,k=divmod(i-1,9);a,sign_index=divmod(branch,2)
                sign=-1 if sign_index==0 else 1
                if k==0:path=(a,sign,4);depth=1
                else:
                    b,e=divmod(k-1,2);path=(a,sign,b,-1 if e==0 else 1);depth=2
            v,fee=charge(SimpleNamespace(path=path,depth=depth,stopped=depth<2))
            same(row["charge_f64_le_hex"],struct.pack("<d",v).hex(),"Every fixed baseline price word")
            need(rational(row["fee"])==fee and rational(row["joint_quality"])==g
                 and rational(row["net_reward"])==g-fee,"Baseline exact leaf reward algebra")
            need(type(row["all_payloads_valid"]) is bool and type(row["text_valid_nonempty"]) is bool,
                 "Inherited separately audited validity flags")
            ps.append(p);qrows.append(q);gs.append(g);fees.append(fee);rewards.append(g-fee)
            valid.append(F(int(row["all_payloads_valid"])));nonempty.append(F(int(row["text_valid_nonempty"])))
            stops.append(F(int(depth<2)));depths.append(F(depth))
        need(sum(ps,F(0))==1,"Complete baseline mass")
        mean=lambda values:sum((p*v for p,v in zip(ps,values)),F(0))
        expected={"modal_quality":[pair(mean([r[m] for r in qrows])) for m in range(4)]}
        for key,values in zip(EXACT_KEYS[1:],(gs,fees,rewards,valid,nonempty,stops,depths)):
            expected[key]=pair(mean(values))
        same(s["expected"],expected,"Baseline complete exact expectation")
        result.append({"context":context,"expected":expected,"probabilities":tuple(ps),
            "rewards":tuple(rewards),"generation_sha256":s["generation_sha256"]})
    return tuple(result)


def aggregate(rows):
    need(len(rows)==8 and tuple(r["context"] for r in rows)==CONTEXTS,"Complete fixed context order")
    exact={}
    for key in EXACT_KEYS:
        if key=="modal_quality":
            exact[key]=[pair(sum((rational(r["expected"][key][m]) for r in rows),F(0))/8) for m in range(4)]
        else:exact[key]=pair(sum((rational(r["expected"][key]) for r in rows),F(0))/8)
    conditional=[];pooled_rewards=[];pooled_mass=[]
    for r in rows:
        ce=ce_value(r["rewards"],r["probabilities"])
        conditional.append({"context":r["context"],"CE":word(ce["value_f64"]),
                            "expected":r["expected"],"generation_sha256":r["generation_sha256"]})
        pooled_rewards.extend(r["rewards"]);pooled_mass.extend(p/8 for p in r["probabilities"])
    pooled=ce_value(tuple(pooled_rewards),tuple(pooled_mass))
    return {"schema":"actual-backtrack-fixed-eight-aggregate-v1","contexts":list(CONTEXTS),"exact":exact,
        "conditional":conditional,"mean_conditional_CE":word(math.fsum(r["CE"]["value"] for r in conditional)/8),
        "pooled_CE":word(pooled["value_f64"]),"original_codec_metrics":True,"paired_contrast_measured":False,
        "CE_is_stable_F64_not_an_outward_interval":True}


def candidate(science,inputs,label,blocks,cfg):
    prefix="candidates/"+label;registry={};rows=[];details=[];count_histogram={}
    parameters={name:blocks[name] for name,_,_ in ACTIVE}
    price_text=(cfg["prices"]["units"],cfg["prices"]["description"])
    for position,context in enumerate(CONTEXTS):
        p=prefix+"/context_%02d/"%context
        tree=verify_generation(science.read(p+"GENERATION.json"),lambda name,p=p:science.read(p+name),
            parameters=parameters,physical_signature=inputs.physical_signature,
            embedding=inputs.embeddings[position],mask=inputs.masks[position],registry=registry)
        score_raw=science.read(p+"SCORES.json")
        same(parse(score_raw)["prices"],inputs.baseline_scores[position]["prices"],"Same baseline price semantics")
        s=verify_scores(score_raw,tree,target_bytes=inputs.target_bytes[position],
                        targets=inputs.targets[position],expected_price_text=price_text)
        row={"context":context,"expected":s.expected,"probabilities":tuple(l.probability for l in tree.leaves),
             "rewards":s.rewards,"generation_sha256":tree.generation_sha256}
        rows.append(row)
        for node in tree.nodes:
            key=tuple(node["counts"]);count_histogram[key]=count_histogram.get(key,0)+1
        details.append({"context":context,"generation_sha256":tree.generation_sha256,
            "scores_sha256":sha(score_raw),"model_sha256":tree.model_sha256,"expected":s.expected,
            "CE":s.ce,"policy_counts":[list(n["counts"]) for n in tree.nodes],
            "physical_range":list(tree.physical_range),"held_record_consistency":list(tree.held_comparisons),
            "leaves":[{"index":i,"count":l.count,"probability":pair(l.probability),"path":list(l.path),
                "modal_quality":[pair(v) for v in s.modal[i]],"joint_quality":pair(s.joint[i]),
                "fee":pair(s.fees[i]),"reward":pair(s.rewards[i]),"all_valid":s.valid[i],
                "text_valid_nonempty":s.nonempty[i]} for i,l in enumerate(tree.leaves)]})
    observed=aggregate(tuple(rows))
    same(science.json(prefix+"/AGGREGATE.json"),observed,"Complete independent candidate aggregate and F64 words")
    return observed,{"schema":"backtrack-full-eight-tree-audit-v1","label":label,"contexts":details,
        "complete_actual_trees":8,"payloads_decoded":608,"terminal_quality_records":584,
        "physical_edges":648,"policy_nodes":72,"cross_target_pairs":0,
        "public_registry_groups":len(registry),
        "policy_counts_histogram":[{"counts":list(k),"nodes":v} for k,v in sorted(count_histogram.items())],
        "source_bound_original_codec_recomputed":True,
        "model_ODE_head_or_gradient_replayed":False,
        "held_dot_tanh_check":"Unchanged saved-record allowance, not an independently recomputed phase trajectory."}


def acceptance(baseline,value):
    old,new=baseline["exact"],value["exact"]
    d=F.from_float(value["mean_conditional_CE"]["value"])-F.from_float(baseline["mean_conditional_CE"]["value"])
    dq=[rational(n)-rational(o) for n,o in zip(new["modal_quality"],old["modal_quality"])]
    dg=rational(new["joint_quality"])-rational(old["joint_quality"])
    checks={"CE_represented_gain_at_least_margin":d>=MARGIN,"joint_G_nondecreasing":dg>=0,
        "all_payloads_valid_probability_one":rational(new["all_payloads_valid_probability"])==1,
        "text_valid_nonempty_probability_one":rational(new["text_valid_nonempty_probability"])==1}
    checks.update({name+"_quality_nondecreasing":v>=0 for name,v in zip(MODES,dq)})
    return {"passed":all(checks.values()),"checks":checks,"engineering_CE_margin":pair(MARGIN),
        "represented_CE_difference":pair(d),"joint_G_difference":pair(dg),
        "modal_quality_differences":[pair(x) for x in dq],
        "margin_is_not_a_statistical_or_real_rounding_bound":True}


def selection(science,baseline,candidates,inputs):
    need(tuple(candidates)==LABELS,"All three complete audits before first-pass selection")
    rows=[]
    for i,label in enumerate(LABELS):
        raw=science.read("candidates/"+label+"/parameters.words")
        rows.append({"label":label,"step_f64":word(STEPS[i]),
            "checkpoint":{**identity(raw),"science_member":"candidates/"+label+"/parameters.words"},
            "gate":acceptance(baseline,candidates[label])})
    passing=[r["label"] for r in rows if r["gate"]["passed"]]
    chosen=passing[0] if passing else "before"
    expected={"schema":"actual-backtrack-first-passing-selection-v1","all_three_completed":True,
        "fixed_candidate_order":list(LABELS),"candidates":rows,"selected_label":chosen,
        "selection_rule":"First passing candidate in descending fixed step order; otherwise the exact original before.",
        "selection_status":"pending_external_native_exit_and_complete_original_retention",
        "any_incomplete_run_is_not_none_pass":True,"new_steps_or_directions":False,
        "checkpoint_deployed_or_original_overwritten":False,
        "original_before_checkpoint":{"bytes":inputs.before_info["words_bytes"],"sha256":inputs.before_info["words_sha256"]}}
    same(science.json("SELECTION.json"),expected,"Full three-candidate independent first-pass result")
    return {"schema":"backtrack-independent-selection-audit-v1","passed":True,"selection":expected,
        "all_three_candidate_word_and_codec_audits_complete":True,
        "mean_conditional_CE_is_selection_objective":True,"pooled_CE_is_only_a_diagnostic":True,
        "CE_recomputed_as_stable_F64_not_Q32_or_outward":True,
        "baseline_original_payload_quality_inherited_from_prior_audit":True,
        "deployment_or_eval_quality_or_generalization_claimed":False}
