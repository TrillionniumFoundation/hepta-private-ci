"""Nine hand-valued algebra oracles, no exp/log; synthetic basis intervals, not model rewards."""
from exact_cost import need
from moment_budget import Integers
from moment_coefficients import D,S,NAMES,coefficients,contract,combine_global,vertex

EXPECTED=[
 ("identical",None),("reward_only",None),("law_only",None),("mixed_opposing_terms",None),
 ("same_key_interval_cancellation",None),("negative_signed_interval",None),
 ("root_key_cancellation_and_same_mu_vertex",None),
 ("changed_upstream_mass","unchanged_STOP_T_TI_leaf_masses"),
 ("changed_I_group_mass","unchanged_each_11_leaf_I_IT_group_mass")]


def run(checkpoint,state):
    work=Integers(checkpoint,250000,1000000);events=[]
    state["events"]=events;state["work"]=work.report
    def one(name):
        n0=[0]*320;n1=[0]*320;n0[210]=n1[210]=D
        k0=["a"]*320;k1=["a"]*320
        cache={"a":(S,S)}
        expected={key:[0,0] for key in NAMES}
        unit=2*D*S
        if name=="reward_only":
            k1[210]="b";cache["b"]=(2*S,2*S)
            expected["reward"]=expected["moment_delta"]=[unit,unit]
        elif name=="law_only":
            n1[210]=0;n1[220]=D;k0[220]=k1[220]="b";cache["b"]=(2*S,2*S)
            expected["law"]=expected["moment_delta"]=[unit,unit]
        elif name=="mixed_opposing_terms":
            n1[210]=0;n1[220]=D;k0[220]=k1[220]="b";k1[210]="c"
            cache.update(b=(2*S,2*S),c=(4*S,4*S))
            expected=dict(reward=[3*D*S,3*D*S],law=[-D*S,-D*S],moment_delta=[unit,unit])
        elif name=="same_key_interval_cancellation":
            n0[210]=n0[220]=n1[210]=n1[220]=D//2
            k0[220]="b";k1[210]="b";cache={"a":(S,S+3),"b":(2*S,2*S+5)}
        elif name=="negative_signed_interval":
            k0[210]="b";cache={"a":(S,S+3),"b":(2*S,2*S+5)}
            expected["reward"]=expected["moment_delta"]=[2*D*(-S-5),2*D*(-S+3)]
        elif name=="changed_upstream_mass":
            n0[210]=0;n0[0]=D
        elif name=="changed_I_group_mass":
            n1[210]=0;n1[211]=D
        table,_=coefficients(tuple(n0),tuple(n1),tuple(k0),tuple(k1),work)
        observed,_,_=contract(table,cache,work)
        need(observed==expected,"hand_valued_"+name)
        global_table={key:[work.mul(512,v) for v in values] for key,values in table.items()}
        total,_,terms=contract(global_table,cache,work)
        result=vertex(global_table,cache,total,terms,table,work)
        need(result=={key:[work.mul(1<<18,v) for v in expected[key]] for key in NAMES},
             "same_mu_constant_context_vertex")
        return dict(hand_raw_numerators={key:[str(v) for v in pair] for key,pair in expected.items()},
                    denominator_power=369,same_mu_vertex_equals_identical_context=True)

    def cancel_root():
        n=[0]*320;n[210]=D
        a=["a"]*320;b=a.copy();b[210]="b"
        cache={"a":(S,S+3),"b":(2*S,2*S+5)}
        forward,_=coefficients(tuple(n),tuple(n),tuple(a),tuple(b),work)
        reverse,_=coefficients(tuple(n),tuple(n),tuple(b),tuple(a),work)
        table={};combined={}
        combine_global(table,combined,forward,cache,work)
        combine_global(table,combined,reverse,cache,work)
        for j in (0,1):table["a"][j]=work.add(table["a"][j],work.mul(510,D))
        total,_,terms=contract(table,combined,work)
        need(total=={key:[0,0] for key in NAMES},"root_correlation_cancels_exactly")
        result=vertex(table,combined,total,terms,forward,work)
        expected=[512*2*D*(S-3),512*2*D*(S+5)]
        need(result["reward"]==result["moment_delta"]==expected
             and result["law"]==[0,0],"same_vertex_instead_of_independent_component_extrema")
        return dict(root_components_exact_zero=True,
            chosen_vertex_reward_raw=[str(v) for v in expected],vertex_denominator_power=387)

    for name,rejection in EXPECTED:
        checkpoint();event=dict(name=name,expected_rejection=rejection,complete=False)
        events.append(event)
        try:
            answer=cancel_root() if name=="root_key_cancellation_and_same_mu_vertex" else one(name)
        except ValueError as error:
            event["observed_error"]=str(error)
            if rejection is None or str(error)!=rejection:raise
            event.update(complete=True,outcome="expected_rejection")
        else:
            need(rejection is None,"oracle_expected_rejection_was_not_observed")
            event.update(complete=True,outcome="returned",answer=answer)
        checkpoint()
    need(len(events)==9 and sum(e["outcome"]=="returned" for e in events)==7
         and sum(e["outcome"]=="expected_rejection" for e in events)==2
         and work.attempted==work.returned and work.first_failure is None,
         "all_nine_exp_free_algebra_oracles")
    return dict(schema="ndu.external-moment-decomposition.oracles.v1",complete=True,
        events=events,work=work.report(),new_exp_log_CE_calls=0,
        hand_oracle_literal_integer_expression_bound=128,
        scope="Synthetic coefficient algebra and SAME-mu folding only; not model, IO, interval-exp, or original qualification execution.")
