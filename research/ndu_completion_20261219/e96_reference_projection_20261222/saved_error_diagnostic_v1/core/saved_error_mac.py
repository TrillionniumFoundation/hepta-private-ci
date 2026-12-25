"""Paired actor2 quantization using saved integer weights; never sum unrelated denominators."""
from saved_error_budget import GRID,need,record,pair_record

Q=1<<52
FAMILIES={"physical_p0":(1,10),"physical_pt":(10,10),"physical_pit":(10,10),
          "actor_0":(10,3),"actor_1":(100,3),"actor_2":(10,3)}
UPSTREAM=("physical_p0","physical_pt","actor_0","actor_1")


def tables(endpoint,w):
    need(type(endpoint) is dict and type(endpoint["nodes"]) is list and len(endpoint["nodes"])==141,
         "all_saved_actual_node_records")
    found={name:[None]*shape[0] for name,shape in FAMILIES.items()}
    for node in endpoint["nodes"]:
        name,index=node["family"],node["position"]
        need(name in FAMILIES and type(index) is int and 0<=index<FAMILIES[name][0]
             and found[name][index] is None and node["returned"] is True,"unique_saved_actual_node")
        item=node["compiled"];raw=item["counts"]
        need(type(raw) is list and len(raw)==FAMILIES[name][1] and item["grid_size"]==Q,
             "same_integer_qplus_grid_and_width")
        counts=[w.integer(v,53) for v in raw]
        need(all(0<=v<=Q for v in counts) and w.isum(counts)==Q,"complete_saved_count_mass")
        found[name][index]=(counts,item)
    need(all(all(v is not None for v in rows) for rows in found.values()),"all_node_positions_present")
    need(all(v[0][1]==0 for v in found["actor_1"]) and all(v[0][2]==0 for v in found["actor_2"]),
         "unchanged_legal_actor_support")
    return found


def actor_probability(item,w):
    raw=item["weights"]
    need(type(raw) is list and len(raw)==3,"saved_actor2_weight_shape")
    weights=[w.integer(v,1088) for v in raw]
    total=w.integer(item["total_weight"],1088)
    exponent=w.integer(item["common_denominator_exponent"],11)
    need(0<=exponent<=1074,"finite_binary64_common_denominator")
    denominator=w.iop("shl",1,exponent)
    need(all(0<=v<=denominator for v in weights) and weights[2]==0
         and w.isum(weights)==total>0,"same_actual_binary64_positive_weight_mass")
    error=w.iop("sub",total,denominator)
    need(w.iop("mul",abs(error),5000000000000)<=denominator,"original_probability_mass_tolerance")
    need(all((a>0)==(b>0) for a,b in zip(weights,item["counts"],strict=True)),
         "same_positive_weight_and_qplus_support")
    return weights[1],total


def paired(before,after,expected_delta,w):
    old,new=tables(before,w),tables(after,w)
    for name in UPSTREAM:
        need([v[0] for v in old[name]]==[v[0] for v in new[name]],
             "exact_same_upstream_count_family:"+name)
        need([v[1]["input_hex"] for v in old[name]]==[v[1]["input_hex"] for v in new[name]],
             "exact_same_upstream_input_words:"+name)
    zero=w.ratio(0);weights_sum=zero;actual=zero;lo=hi=0;proof=[]
    node_limit=w.ratio(3,2*Q)
    for i in range(10):
        p0,first=old["physical_p0"][0][0][i],old["actor_0"][i][0][2]
        weight=w.ratio(w.iop("mul",p0,first),Q*Q)
        weights_sum=w.add(weights_sum,weight)
        pairs=[actor_probability(role["actor_2"][i][1],w) for role in (old,new)]
        pi=[w.ratio(n,d) for n,d in pairs]
        count=[role["actor_2"][i][0][1] for role in (old,new)]
        q=[w.ratio(n,Q) for n in count]
        for j in (0,1):
            need(w.absolute(w.sub(q[j],pi[j]))<=node_limit,"actual_saved_two_class_quantization_bound")
        physical=w.mul(w.mul(weight,w.sub(q[1],q[0])),3200)
        normalized=w.mul(w.mul(weight,w.sub(pi[1],pi[0])),3200)
        actual=w.add(actual,physical)
        lower,upper=w.project(normalized)
        lo=w.iop("add",lo,lower);hi=w.iop("add",hi,upper)
        proof.append({"prefix":i,"p0_count":p0,"actor0_I_count":first,
            "actor2_T_count":count,
            "actor2_T_weight_and_total_hex":[[hex(n),hex(d)] for n,d in pairs]})
    need(actual==expected_delta,"paired_MAC_equals_full_saved_cheap_expectation")
    bound=w.div(w.mul(weights_sum,9600),Q)
    interval=(w.ratio(lo,GRID),w.ratio(hi,GRID))
    residual=(w.sub(actual,interval[1]),w.sub(actual,interval[0]))
    negative=w.sub(zero,bound)
    intersection=(max(residual[0],negative),min(residual[1],bound))
    need(intersection[0]<=intersection[1],"paired_quantization_enclosure_nonempty")
    return {"prefix_sources":proof,"actual_MAC_delta":record(actual),
        "normalized_saved_actor2_delta":pair_record(interval),
        "normalized_sum_rounding_width":record(w.sub(interval[1],interval[0])),
        "paired_quantization_residual_raw":pair_record(residual),
        "paired_quantization_residual":pair_record(intersection),
        "paired_quantization_absolute_bound":record(bound),
        "upstream_weight_sum":record(weights_sum),
        "new_projection_denominator_power":160,"normalized_sum_is_exact":lo==hi,
        "reference_curvature_or_AD_error_identified":False}
