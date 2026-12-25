"""Independent physical work for three fixed training ray pairs, with fresh baselines."""
PROOF=dict(array_node_bindings=144384,table_consistency_checks=144384,
    endpoint_laws=1024,leaf_numerators=327680,reward_score_attempts=327680,
    new_reward_evaluations=327680,mac_integer_identity_rows=512,mac_integer_prefix_terms=5120,
    CE_staged_payload_bytes=13107200)
OPTIONAL=dict(new_qplus_CE_interval_calls=1024,CE_rows_completed=512)
DYNAMIC="new_reward_exp_keys"


def compare(actual,result,count,cache,baseline):
    stored=result["actual_work"]
    ce_prefixes={str(t["seed"])+"/k"+str(t["k"])+"/" for t in result["trials"]
                 if t["summary"]["CE_evaluation_status"]=="evaluated"}
    ce_count=len(ce_prefixes)
    actual_keys=sum(v["keys"] for v in cache["volumes"]
                    if "/".join(v["relative"].split("/")[:2])+"/" in ce_prefixes)
    checks=[]
    def check(path,observed,expected):
        checks.append(dict(field=path,observed=observed,expected=expected,
                           equal=type(observed) is type(expected) and observed==expected))
    check("phases.keys",sorted(stored["phases"]),sorted(actual["phases"]))
    for phase,values in actual["phases"].items():
        saved=stored["phases"].get(phase,{})
        check("phases."+phase+".keys",sorted(saved),sorted(values))
        for key,value in values.items():
            check("phases."+phase+"."+key,saved.get(key),value)
    check("totals.keys",sorted(stored["totals"]),sorted(actual["totals"]))
    for key,value in actual["totals"].items():
        check("totals."+key,stored["totals"].get(key),value)
    for key,value in dict(reverse_macs=None,optimizer_steps=0,sampler_draws=0,
        new_reverse_API_calls=0,upstream_reverse_API_calls=9216,pair_rows=count*512,volumes=count*16).items():
        check(key,stored.get(key),value)
    check("upstream_reverse_stages",stored.get("upstream_reverse_stages"),
          dict(original_64_reference=4608,E96_reference=4608))
    check("new_parameter_blocks",stored.get("new_parameter_blocks"),2)
    check("parameter_copy_counts_are_separate_from_forward_MAC",
          stored.get("parameter_copy_counts_are_separate_from_forward_MAC"),True)
    check("proof.keys",sorted(stored["proof"]),sorted(set(PROOF)|set(OPTIONAL)|{DYNAMIC}))
    for key,value in PROOF.items():
        check("proof."+key,stored["proof"].get(key),count*value)
    for key,value in OPTIONAL.items():
        check("proof."+key,stored["proof"].get(key),ce_count*value)
    check("cache.complete",cache["complete"],True)
    check("cache.pair_rows",cache["pair_rows"],count*512)
    check("cache.volumes",len(cache["volumes"]),count*16)
    check("cache.potential_keys.domain",type(cache["total_keys"]) is int
          and count*512<=cache["total_keys"]<=count*512*640,True)
    check("CE.actual_keys.domain",type(actual_keys) is int and ce_count*512<=actual_keys<=ce_count*512*640,True)
    check("proof."+DYNAMIC,stored["proof"].get(DYNAMIC),actual_keys)
    check("interval.exp_interval_calls",result["interval_work"].get("exp_interval_calls",0),actual_keys)
    check("interval.CE_interval_calls",result["interval_work"].get("CE_interval_calls",0),2050*ce_count)
    check("interval.actual_counts.domain",all(type(v) is int and v>=0 for v in result["interval_work"].values()),True)
    reuse=stored.get("baseline_reuse",{})
    started=sorted({t["seed"] for t in result["trials"]})
    hits=(count-len(started))*512
    expected_reuse=dict(origin_seeds=started,cache_hit_attempts=hits,cached_baseline_rows=hits,
        cached_reference_nodes_attempted=141*hits,cached_reference_nodes_returned=141*hits,
        reused_rows_are_not_new_forward_or_compiler_calls=True)
    check("baseline_reuse",reuse,expected_reuse)
    check("baseline_parent.complete",baseline["complete"],True)
    check("three_fixed_pairs",count,3)
    check("baseline_parent.physical_rows",baseline["physical_baseline_rows"],1536)
    check("baseline_parent.origin_rows",baseline["origin_rows"],0)
    check("baseline_parent.hit_rows",baseline["hit_rows"],0)
    check("actual_hits_zero",hits,0)
    check("fixed_training_ray_pairs",stored.get("fixed_training_ray_pairs"),[[7103,0],[8207,0],[9301,0]])
    check("historical_reverse_scope",stored.get("historical_9216_reverse_calls_are_not_new_work"),True)
    check("new_reference_or_optimizer_calls",stored.get("new_reference_or_optimizer_calls"),0)
    check("saved_baseline_physical_arrays_hashed",cache["registered_work"]["baseline_physical_arrays_hashed"],count*512*26)
    check("saved_baseline_physical_bytes_hashed",cache["registered_work"]["baseline_physical_bytes_hashed"],count*512*171952)
    check("all_witnesses_compared",result["all_witnesses_compared"],count*10)
    check("saved_integer_law_products",cache["registered_work"]["saved_law_integer_products"],count*512*2*470)
    check("saved_CE_payloads_checked",cache["registered_work"]["saved_CE_payloads_checked"],count*512*2)
    return dict(schema="ndu.fixed-training-ray.saved-work-comparison.v1",checks=checks,
        differences=[row for row in checks if not row["equal"]],
        all_checks_pass=all(row["equal"] for row in checks),
        registered_fixed_proof_fields=sorted(PROOF),registered_optional_proof_fields=sorted(OPTIONAL),
        registered_dynamic_proof_fields=[DYNAMIC],CE_evaluated_trials=ce_count,
        cheap_rejected_trials=count-ce_count,potential_reward_keys_all_saved_trials=cache["total_keys"],
        actual_evaluated_exp_keys=actual_keys,
        unknown_phases_totals_and_proof_fields_rejected=True,
        saved_array_count_and_reward_key_scope=cache["scope"])
