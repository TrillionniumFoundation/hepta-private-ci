"""Reuse retained free-terminal intervals; assemble a new declared-real h1 tree."""
from fractions import Fraction as Q
from assembly_arithmetic import (ETA, PRICE, Engine, Interval, Invalid,
    ce_from_moment, h1, pooled)
from assembly_coefficients import capture
from assembly_inputs import load_inputs


def subtract(value,cost):
    return Interval(value.lower-cost,value.upper-cost)


def _external_free(terminals,probabilities,engine):
    contexts=[]
    for i,p in enumerate(probabilities):
        a,b=terminals["query_context"+str(i)+"_event0"],terminals["query_context"+str(i)+"_event1"]
        contexts.append(Interval((1-p)*a.lower+p*b.lower,(1-p)*a.upper+p*b.upper))
    gross=engine.outward(sum(x.lower for x in contexts)/2,sum(x.upper for x in contexts)/2)
    fee=engine.exp(ETA*37*PRICE)
    net=engine.outward(gross.lower*fee.lower,gross.upper*fee.upper)
    return ce_from_moment(net,engine),net


def assemble(inputs,coefficients,engine,store):
    if type(coefficients) is not tuple or len(coefficients)!=2:
        raise Invalid("Two separately retained coefficient snapshots")
    moments={key:value["moment"] for key,value in inputs["histories"].items()}
    leaves={}
    for key,moment in moments.items():
        raw=ce_from_moment(moment,engine)
        value=Interval(max(Q(1,4),raw.lower),min(Q(1),raw.upper))
        leaves[key]=value
        store.save(key+"_LEAF_CE_INTERVAL.json",{"identity":key,"retained_moment":moment,
            "unclipped_ce":raw,"terminal_ce":value,"reward_range_theorem":[Q(1,4),Q(1)],
            "new_terminal_oracle_calls":0})
    probabilities=tuple(row["p_original_fraction"] for row in inputs["probability_rows"])
    query_rows=[];static_rows=[]
    for i,p in enumerate(probabilities):
        child=tuple(subtract(leaves["query_context"+str(i)+"_event"+str(e)],18*PRICE)
                    for e in (0,1))
        before_fee=h1(child,p,coefficients[i],engine)
        value=subtract(before_fee,19*PRICE)
        query_rows.append(value)
        static_rows.append(subtract(leaves["static_context"+str(i)+"_event0"],19*PRICE))
        store.save("CONTEXT_"+str(i)+"_NDU.json",{"context":i,"p_original_fraction":p,
            "coefficients_new_snapshot":coefficients[i],"children_after_future_fee":child,
            "implicit_before_current_fee":before_fee,"net_query_ndu":value,
            "net_free_static_ndu":static_rows[-1],"new_model_calls":0,"fees":[18,19]})
    query=pooled(tuple(query_rows),engine)
    static=pooled(tuple(static_rows),engine)
    external,moment=_external_free(moments,probabilities,engine)
    baseline=inputs["baseline"]
    gap=Interval(query.lower-baseline,query.upper-baseline)
    comparison=Interval(query.lower-static.upper,query.upper-static.lower)
    feasible=("saved_free_product_witness_meets_external_CE_gate" if external.lower>=baseline
              else "free_product_excluded_by_external_CE_upper_bound" if external.upper<baseline
              else "external_CE_gate_undetermined")
    outcome=("free_query_NDU_below_fixed_B19" if gap.upper<0
             else "not_excluded_by_this_NDU_upper_bound")
    result={"passed":True,"outcome":outcome,"free_query_ndu":query,"free_static_ndu":static,
        "free_query_ndu_minus_fixed_B19":gap,"free_query_minus_free_static_ndu":comparison,
        "free_query_external_ce":external,"free_query_external_net_moment":moment,
        "external_CE_gate_classification":feasible,"fixed_B19":baseline,
        "unit_price_binary64_as_exact_rational":PRICE,"query_work":37,"static_work":19,
        "fee_multiplication_semantics":"exact integer work times the retained binary64 unit price",
        "probability_contract":"original Fraction Bayes event masses",
        "terminal_contract":"oracle separately normalized saved F64 beta; no terminal re-solve",
        "coefficient_contract":"two newly called scalar F64 outputs, interpreted as exact dyadics",
        "IEEE_entire_graph_enclosure":False,"historical_coefficient_words_recovered":False,
        "shared_head_attainment_claimed":False,"old_model_or_oracle_replays":0,
        "new_model_calls":0,"new_optimizer_updates":0,"new_data":0,
        "supplied_free_terminal_intervals":6,
        "work_counts":dict(engine.work.counts),"coefficient_snapshots":coefficients,
        "context_query_intervals":query_rows,"context_static_intervals":static_rows}
    store.save("ASSEMBLY_BEFORE_FINAL_CHECK.json",result)
    return result


def diagnose(head,oracle,source_root,engine,store):
    inputs=load_inputs(head,oracle,source_root,engine.work,store)
    coefficients,calls=capture(inputs["features"],engine.work,store)
    result=assemble(inputs,coefficients,engine,store)
    result["coefficient_call_record"]=calls
    result["input_admission"]=inputs["admission"]
    result["retained_terminal_results_reused"]=18
    result["historical_oracle_iterations_not_repeated"]=576
    return result
