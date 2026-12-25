"""Closed fixed/dynamic proof registry, with actual saved reward keys and integer-MAC rows."""
PROOF=dict(array_node_bindings=144384,table_consistency_checks=144384,
    endpoint_laws=1024,leaf_numerators=327680,reward_score_attempts=327680,
    new_reward_evaluations=327680,new_qplus_CE_interval_calls=1024,
    mac_integer_identity_rows=512,mac_integer_prefix_terms=5120)
DYNAMIC="new_reward_exp_keys"


def compare(actual,result,count,cache):
    stored=result["actual_work"]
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
        new_reverse_API_calls=0,upstream_reverse_API_calls=4608,pair_rows=count*512,volumes=count*16).items():
        check(key,stored.get(key),value)
    check("proof.keys",sorted(stored["proof"]),sorted(set(PROOF)|{DYNAMIC}))
    for key,unit in PROOF.items():
        check("proof."+key,stored["proof"].get(key),count*unit)
    check("cache.complete",cache["complete"],True)
    check("cache.pair_rows",cache["pair_rows"],count*512)
    check("cache.volumes",len(cache["volumes"]),count*16)
    check("cache.total_keys.domain",type(cache["total_keys"]) is int
          and count*512<=cache["total_keys"]<=count*512*640,True)
    check("proof."+DYNAMIC,stored["proof"].get(DYNAMIC),cache["total_keys"])
    check("all_witnesses_compared",result["all_witnesses_compared"],count*10)
    return dict(schema="hepta.hard-mac.saved-work-comparison.v1",checks=checks,
        differences=[row for row in checks if not row["equal"]],
        all_checks_pass=all(row["equal"] for row in checks),
        registered_fixed_proof_fields=sorted(PROOF),registered_dynamic_proof_fields=[DYNAMIC],
        unknown_phases_totals_and_proof_fields_rejected=True,
        saved_array_count_and_reward_key_scope=cache["scope"])
