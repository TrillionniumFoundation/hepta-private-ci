"""Recompute a bounded evidence projection without model code, text, or neural libraries."""
from hashlib import sha256
from pathlib import Path
from math import isfinite, log
import json

ROOT=Path(__file__).resolve().parent
PIN="b74afc1e5707fc328634744f1e03326b2677cdda9ddcd4e18ba3398294aaa489"


def check(ok,name):
    if not ok:
        raise ValueError(name)


def exposure(lengths,cfg):
    length=cfg["length"]
    draws=cfg["steps"]*cfg["batch"]
    total=sum(lengths)
    check(min(lengths)>=2*length-1,"complete windows")
    slots=sum(v-length+1 for v in lengths)
    # Conditional only. Uniform independent draws of a legal start with replacement.
    # j possible starts cover each edge position twice per chapter, 1 <= j < length.
    # All other positions have length possible starts. Use one integer denominator.
    edge=2*len(lengths)
    denom=slots**draws
    missed=sum(edge*(slots-i)**draws for i in range(1,length))
    missed+=(total-edge*(length-1))*(slots-length)**draws
    distinct=(total*denom-missed)/denom
    check(distinct<=min(total,draws*length),"distinct bound")
    return dict(windows=draws,target_updates=draws*length,legal_starts=slots,
                nominal_updates_per_train_target=round(draws*length/total,9),
                upper_unique_fraction=round(min(1,draws*length/total),9),
                if_iid_uniform_with_replacement=dict(
                    expected_unique=round(distinct,6),
                    expected_unique_fraction=round(distinct/total,9),
                    expected_repeated_target_updates=round(draws*length-distinct,6)))


def steps(x,prefix,records):
    for t in records:
        check(t["exit_code"]==0 and not t["timed_out"] and t["elapsed_seconds"]>0,"step")
        for kind in ("stdout","stderr"):
            path=prefix+"/logs/"+t["name"]+"."+kind+".log"
            check(x["files"][path]["sha256"]==t[kind+"_sha256"],"log identity")


def bigram_or_neural(metric, targets, chunks=None):
    check(metric["target_bytes"]==targets,"target bytes")
    check(abs(metric["nll_nats_per_byte"]/log(2)-metric["bits_per_byte"])<1e-12,"bpb")
    if chunks is not None:
        check(metric["chunks"]==chunks,"chapter chunks")


def source(x):
    files=x["files"]
    check(len(files)==44 and not any(x["publication"].values()),"folder scope")
    a=x["aggregate"]
    r=x["receipt"]
    book=x["book"]
    old,new=x["revision"]["v1"],x["revision"]["v2"]
    check(old["state"]=="plan_failed" and not old["execution_attempted"] and
          not old["scientific_training_completed"],"historical status")
    check(old["loader_sha256"]==files["source_history/text_models_pilot_v1.py"]["sha256"]
          and new["loader_sha256"]==files["text_models.py"]["sha256"]
          and old["loader_sha256"]!=new["loader_sha256"],"loader pins")
    check(new["upstream_model_git_blob"]==x["source_pins"]["model.py"]["blob"],"model blob")
    for k,v in new["other_five_pilot_sources_unchanged"].items():
        check(r["bindings"][k]==v,"other pilot pins")
    check(len(r["bindings"])==8 and len(x["memory"]["bindings"])==9,"science counts")
    for group in (r,x["memory"],x["affine"]):
        for k,v in group["bindings"].items():
            check((x["source_pins"].get(k) or files[k])["sha256"]==v,"science hash")
    for k,v in a["frozen_hcsn_source_sha256"].items():
        check(r["bindings"][k]==new["upstream_"+k[:-3]+"_sha256"]==v,"upstream binding")
    check(r["book_sha256"]==a["config"]["source_sha256"]==book["original_sha256"]
          ==new["raw_text_sha256"]==x["memory"]["source_sha256"]==x["prefix"]["source_sha256"],"book")
    check(book["unique_nonoverlapping_chapter_ranges"] and
          book["repeated_phrases_within_book_not_deduplicated"] and
          book["natural_modalities"]==["text"] and not book["original_E64_recovered"],"scope")
    counts={}
    stop=0
    for i,start,end,n in x["chapter_ranges"]:
        check(i==len(counts)+1 and stop<=start<end<=book["original_bytes"] and end-start==n,"range")
        counts[i]=n-1
        stop=end
    check(sorted(sum(book["splits"].values(),[]))==list(range(1,13))==list(counts),"partition")
    lengths={k:[counts[i] for i in ids] for k,ids in book["splits"].items()}
    check({k:sum(v) for k,v in lengths.items()}==x["independent"]["split_target_counts"],"totals")
    return lengths


def main():
    b=(ROOT/"pilot401.json").read_bytes()
    check(sha256(b).hexdigest()==PIN,"projection")
    x=json.loads(b)
    lengths=source(x)
    a=x["aggregate"]
    cfg=a["config"]
    r=x["receipt"]
    review=x["independent"]
    check(a["completed"] and r["all_passed"] and review["passed"] and
          review["new_scientific_model_executions_in_this_review"]==0 and
          not review["private_checkpoint_deserialized_by_this_review"],"completed run, saved review")
    check(cfg=={**{k.replace("-","_"):v for k,v in x["frozen"].items()},"source_sha256":r["book_sha256"]},"spec")
    check(a["environment"]["python"]==r["runtime"]["python"] and a["environment"]["device"]=="cpu","CPU")
    check([p["name"] for p in r["steps"]]==["training","prefix_graph","reload_inference"],"phases")
    steps(x,"pilot_v2",r["steps"])
    check(sum(v["elapsed_seconds"] for v in r["steps"])<=r["elapsed_seconds"]+1e-9,"time")
    # Recreate the entire numeric training stdout, including original field order.
    events=x["log_events"]
    check(events[-1]==dict(event="completed",runs=3,source_sha256=r["book_sha256"]),"final event")
    stream=b""
    for i,e in enumerate(events):
        keys=("event","runs","source_sha256") if i==len(events)-1 else ("event","arm","seed","step","nll","elapsed_seconds")
        stream+=(json.dumps({k:e[k] for k in keys})+"\n").encode()
    check(sha256(stream).hexdigest()==r["steps"][0]["stdout_sha256"],"training log bytes")
    lengths_out={k:dict(targets=sum(v),chunks_if_reset=sum((n+cfg["length"]-1)//cfg["length"] for n in v),
                        tail_targets=[n%cfg["length"] for n in v]) for k,v in lengths.items()}
    counts=lambda key:(lengths_out[key]["targets"],lengths_out[key]["chunks_if_reset"])
    for split,metric in a["baseline_bigram"].items():
        bigram_or_neural(metric,sum(lengths[split]))
        check(metric["train_smoothing"]==0.1,"bigram")
    baseline=a["baseline_bigram"]["test"]["nll_nats_per_byte"]
    check(baseline==review["bigram_test_nll_nats_per_byte"],"bigram review")
    budget=exposure(lengths["train"],cfg)
    arms=x["arms"]
    check([a["arm"] for a in arms]==cfg["arms"].split(",") and len(arms)==len(review["runs"])==3,"arms")
    check(len(events)==1+len(arms)*(cfg["steps"]//cfg["eval_every"]),"validation count")
    rows=[]
    for arm,other in zip(arms,review["runs"]):
        valid=arm["valid"]
        check([e["step"] for e in valid]==list(range(0,cfg["steps"]+1,cfg["eval_every"])),"evaluations")
        for row in valid:
            bigram_or_neural(row,*counts("validation"))
        chosen=min(valid,key=lambda row:row["nll_nats_per_byte"])
        check(chosen["step"]==arm["selected_step"]==other["selected_step"],"selection")
        test=arm["test"]
        bigram_or_neural(test,*counts("test"))
        check(test["risk_beta"]==cfg["beta"] and test["state_reset"]=="each nonoverlapping chunk" and
              test["tail_chunks_in_risk_have_equal_weight"] and
              test["chunk_entropic_risk_nats"]>=test["chunk_mean_nll_nats"],"risk convention")
        check(arm["arm"]==other["arm"] and arm["parameters"]==other["parameters"] and
              arm["elapsed_seconds"]==other["arm_elapsed_seconds"] and
              arm["train_token_updates"]==other["training_target_updates"]==budget["target_updates"] and
              test["bits_per_byte"]==other["test_bits_per_byte"] and
              test["nll_nats_per_byte"]==other["test_nll_nats_per_byte"] and
              test["chunk_entropic_risk_nats"]==other["test_entropic_chunk_risk_nats"],"review")
        seen=[e for e in events[:-1] if e["arm"]==arm["arm"]]
        check([e["nll"] for e in seen]==[e["nll_nats_per_byte"] for e in valid[1:]] and
              [e["step"] for e in seen]==[e["step"] for e in valid[1:]] and
              all(e["seed"]==arm["seed"]==int(cfg["seeds"]) for e in seen),"recorded events")
        check(arm["selected_checkpoint_has_trained_all_three_groups"] and
              not arm["first_update_gradient"]["missing_or_nonfinite"],"training groups")
        for field in ("first_update_gradient","selected_parameter_change"):
            g=arm[field]["squared_l2_by_group"]
            check(set(g)=={"input_embedding","recurrent_body","output_decoder"} and
                  all(isfinite(v) and v>0 for v in g.values()),"three positive values")
        samples=arm["generations"]
        check(len(samples)==2 and all(s["generated_bytes"]==cfg["generate_bytes"] and
              s["recurrent_state_reused_for_every_generated_byte"] for s in samples),"samples")
        rows.append(dict(arm=arm["arm"],parameters=arm["parameters"],seconds=arm["elapsed_seconds"],
                         selected_step=chosen["step"], validation_nll=chosen["nll_nats_per_byte"],
                         test_nll=test["nll_nats_per_byte"], bits_per_byte=test["bits_per_byte"],
                         test_chunk_risk=test["chunk_entropic_risk_nats"],
                         utf8_replacements=[s["utf8_replacement_characters"] for s in samples]))
    h,e,g=rows
    check(h["parameters"]==e["parameters"] and
          arms[0]["valid"][0]==arms[1]["valid"][0],"same initial validation")
    graph,reload,after=x["prefix"],x["reload"],x["after"]
    check(arms[0]["arm"]==after["checkpoint_arm"] and arms[0]["seed"]==after["checkpoint_seed"],"arm")
    check(arms[0]["checkpoint_sha256"]==graph["checkpoint_sha256"]==reload["checkpoint_sha256"],"selected checkpoint")
    check(graph["passed"] and graph["all_derivatives_finite"] and not graph["state_detached"] and
          graph["actual_state_from_prefix_passed_to_same_model"] and
          graph["actual_initial_state_tensor_shapes"]==[[1,cfg["width"]]]*4 and
          graph["prefix_embedding_gradient_squared_l2"]>0 and
          len(graph["actual_initial_state_gradient_squared_l2"])==4 and
          all(q>0 for q in graph["actual_initial_state_gradient_squared_l2"]),"prefix")
    check(reload["generated_bytes"]==after["reload_new_bytes"] and
          reload["sample_seed"]==after["reload_seed"] and reload["loaded_with_weights_only"] and
          reload["recurrent_state_reused_for_every_generated_byte"],"reload")
    m=x["memory"]
    check(m["status"]=="preregistered_before_memory_training" and not m["completed_at_freeze"] and
          not x["publication"]["memory_execution_results_included"] and not m["test_based_configuration_selection"] and
          m["profile_preregistration_sha256"]==x["files"]["LONG_MEMORY_CONFIG.json"]["sha256"] and
          m["basis"]["pilot_run_receipt_sha256"]==x["files"]["pilot_v2/RUN_RECEIPT.json"]["sha256"] and
          m["basis"]["pilot_training_phase_seconds"]==r["steps"][0]["elapsed_seconds"] and
          [v["name"] for v in m["profiles"]]==m["profile_order"],"plan only")
    planned=exposure(lengths["train"],m["configuration"])
    check(planned["target_updates"]==m["train_token_updates_per_profile"] and
          m["probe"]["lag_tokens"]==[0,16,32,64,128,256],"long-run settings")
    grids=x["affine"]["grids"]
    steps(x,"affine_precision",x["affine"]["steps"])
    check(len(grids)==6,"grid count")
    for cell in grids:
        t=cell["tolerance"]
        check(cell["passed"] and cell["minimum_state_corner"]>=-t and cell["maximum_state_corner"]<=1+t
              and cell["signed_row_sum_excess"]<=t and cell["semigroup_composition_max_abs_error"]<=t
              and not cell["universal_floating_point_proof"],"finite grid")
    result=dict(projection_sha256=PIN,commit=x["commit"], environment=a["environment"],
        training_log_bytes=len(stream),splits=lengths_out,budget_per_arm=budget,rows=rows,
        bigram=a["baseline_bigram"]["test"], differences_nats_per_byte={
        "mean_minus_bigram":round(h["test_nll"]-baseline,12),
        "mean_minus_gru":round(h["test_nll"]-g["test_nll"],12),
        "entropic_minus_mean":round(e["test_nll"]-h["test_nll"],12),
        "entropic_minus_mean_chunk_risk":round(e["test_chunk_risk"]-h["test_chunk_risk"],12)},
        timings=dict(phase_seconds=[p["elapsed_seconds"] for p in r["steps"]],
              transport_science_seconds=r["elapsed_seconds"],arm_totals_seconds=round(sum(v["seconds"] for v in rows),10)),
        graph=dict(suffix_nll_abs_difference=abs(graph["full_suffix_nll_nats"]-graph["split_suffix_nll_nats"]),
            checkpoint=reload["checkpoint_sha256"],reload_bytes=reload["generated_bytes"],
            finite_state_gradients=4,prefix=graph["prefix_bytes"],suffix=graph["suffix_target_bytes"]),
        long_memory=dict(results_included=False,profiles=m["profile_order"],lags=m["probe"]["lag_tokens"],
                         planned_per_profile_only=planned),
        grid_cases_not_memory_trials=sum(v["cases"] for v in grids),
        independent_retraining=False,cross_source_evaluation=False,unique_training_targets_observed=None)
    print(json.dumps(result,indent=2,sort_keys=True))


if __name__=="__main__":
    main()
