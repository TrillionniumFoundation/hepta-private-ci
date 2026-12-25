"""New exact finite-context postanalysis; fixed contamination set, no additional exp/log."""
from exact_cost import need,record

N=512
WEIGHT_DENOMINATOR=262144


def endpoints(value):
    need(type(value) is dict and set(value)=={"lo","hi","denominator_power"}
         and type(value["denominator_power"]) is int and value["denominator_power"]==160,
         "same_160_bit_moment_record")
    parts=[]
    for key in ("lo","hi"):
        text=value[key]
        need(type(text) is str and 0<len(text)<=1300,"bounded_moment_decimal")
        integer=int(text)
        need(str(integer)==text and abs(integer).bit_length()<=4096,"canonical_bounded_moment_integer")
        parts.append(integer)
    need(0<parts[0]<=parts[1],"strict_positive_moment_lower")
    return tuple(parts)


def analyze(seed,k,ids,moments,cheap_rows,arithmetic,checkpoint):
    a=arithmetic
    need(len(ids)==len(set(ids))==len(moments)==len(cheap_rows)==N,"complete_robust_context_set")
    b_low=[];c_high=[];signed={name:[] for name in ("negative_quality_delta","pixel_delta","MAC_delta")}
    zero,one=a.ratio(0),a.ratio(1)
    for i,(m,row) in enumerate(zip(moments,cheap_rows,strict=True)):
        if i%32==0:checkpoint()
        need(m["input_index"]==row["input_index"]==i and m["identifier"]==row["identifier"]==ids[i]
             and row["seed"]==seed and row["k"]==k,"robust_same_saved_context_and_candidate")
        bl,_=endpoints(m["baseline"]);_,cu=endpoints(m["candidate"])
        b_low.append(bl);c_high.append(cu)
        signed["negative_quality_delta"].append(a.sub(zero,a.saved(row["delta"]["quality"])))
        signed["pixel_delta"].append(a.saved(row["delta"]["pixel_error"]))
        signed["MAC_delta"].append(a.saved(row["delta"]["macs"]))
    B,C=sum(b_low),sum(c_high)
    ratios=[]
    for i in range(N):
        if i%32==0:checkpoint()
        numerator=511*C+512*c_high[i];denominator=511*B+512*b_low[i]
        need(numerator>0 and denominator>0 and max(numerator.bit_length(),denominator.bit_length())<=4115,
             "complete_positive_robust_vertex_ratio")
        ratios.append(a.ratio(numerator,denominator))
    maximum=max(ratios)
    lower=a.div(a.sub(one,maximum),5)
    supports={};hard={}
    for name,values in signed.items():
        total=a.ratio(0)
        for value in values:total=a.add(total,value)
        largest=max(values)
        bound=a.div(a.add(a.mul(total,511),a.mul(largest,512)),WEIGHT_DENOMINATOR)
        hard[name]=bound<=0
        supports[name]=dict(sum=record(total),maximum=record(largest),support=record(bound),
            maximizing_input_indices=[i for i,v in enumerate(values) if v==largest],
            all_signed_deltas=[record(v) for v in values],nonincrease_certified=hard[name])
    return dict(schema="hepta.new-NPZ.fixed-contamination-diagnostic.v1",seed=seed,k=k,N=N,input_ids=ids,
        epsilon=dict(numerator_hex="0x1",denominator_hex="0x200"),
        context_set="(511/512)*uniform_512+(1/512)*simplex_512",
        TV_ball_substitution=False,eta=5,moment_denominator_power=160,
        vertex_ratio_upper_bounds=[record(r) for r in ratios],maximum_ratio_upper=record(maximum),
        maximizing_root_input_indices=[i for i,r in enumerate(ratios) if r==maximum],
        root_gain_lower_bound_without_new_log=record(lower),
        root_strict_gate=True if maximum<1 else None,
        root_envelope_status="certified_strict" if maximum<1 else "not_certified_by_this_envelope",
        hard_supports=supports,all_four_robust_conditions_certified=maximum<1 and all(hard.values()),
        additional_exp_log_calls=0,new_Fraction_work=True,original_trace_restored=False,
        old_acceptance_or_selection_changed=False,proposal_adopted=False,new_holdout_claimed=False,
        contract_commit="ab396d8e09be57bf529614f8ae3ae4ffc690695a")
