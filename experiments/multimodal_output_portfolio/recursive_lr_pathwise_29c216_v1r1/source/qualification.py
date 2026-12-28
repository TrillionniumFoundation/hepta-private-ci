"""Nine fixed exact-algebra groups. Root may run once after separate admission.

No exp/log/tanh/root/model/codec/random sampler is called. Nonzero exponential
masses name exact symbolic values v=-log(t)/eta; tests do not evaluate v.
"""
from fractions import Fraction as F
import itertools
import exact_lr_algebra as A
from law_contract import validate_law_contract

EXPECTED_REQUESTS=42
EXPECTED_RETURNS=34
EXPECTED_REJECTIONS=8

def qualify(record):
    groups=[]
    def call(label,request,fn):
        return record(label,request,fn)
    def finish(name,inputs,actual,checks):
        result={"group":name,"input":inputs,"complete_actual":actual,"checks":checks}
        call(name+".complete",{"group":name},lambda:result)
        if not all(checks.values()): raise AssertionError(name)
        groups.append({"group":name,"passed":True,"checks":len(checks)})

    w=(F(1),F(2),F(3));t=(F(1,2),F(1,4),F(3,4));eta=F(4);seed=F(3,2)
    dw=(F(1,7),F(-1,5),F(2,9));dv=(F(2,3),F(-1,4),F(1,5))
    r=call("Q01.ce_mass",{"w":w,"t":t,"eta":eta,"seed":seed},
           lambda:A.ce_mass_vjp(w,t,eta,seed=seed))
    dN=sum(dw[i]*t[i]-eta*w[i]*t[i]*dv[i] for i in range(3))
    direct=-seed/eta*(dN/r["exponential_mass"]-sum(dw)/sum(w))
    chained=A.dot(r["raw_weight_bar"],dw)+A.dot(r["payoff_bar"],dv)
    finish("Q01",{"w":w,"t":t,"dw":dw,"dv":dv,"eta":eta,"seed":seed},
           {"return":r,"direct_quotient_differential":direct,"chain":chained},
           {"quotient_matches_all_paths":direct==chained,
            "posterior_normalized":sum(r["posterior"])==1,
            "normalized_log_shift_zero":sum(r["log_weight_bar"])==0})

    w=(F(2),F(3));t=(F(1),F(1))
    nr=call("Q02.normalized",{"w":w,"t":t},lambda:A.ce_mass_vjp(w,t,F(4)))
    rr=call("Q02.raw",{"w":w,"t":t},
            lambda:A.ce_mass_vjp(w,t,F(4),normalized=False))
    eb=call("Q02.eta_zero_values",{"values":(F(0),F(0)),"CE":F(0)},
            lambda:A.ce_eta_vjp((F(0),F(0)),nr["posterior"],F(4),F(0)))
    finish("Q02",{"w":w,"actual_values":(F(0),F(0)),"eta":F(4)},
        {"normalized":nr,"raw":rr,"normalized_eta_bar":eb},
        {"raw_shift":sum(rr["log_weight_bar"])==F(-1,4),
         "normalized_shift":sum(nr["log_weight_bar"])==0,
         "two_numerator_denominator_paths":
            tuple(nr["log_weight_bar"][i]-rr["log_weight_bar"][i] for i in range(2))
            ==tuple(p/F(4) for p in nr["prior"]),
         "constant_zero_eta":eb==0})

    w1=(F(1),F(3));w2=(F(1),F(9));t=(F(1),F(1,3))
    c1=call("Q03.alpha_eta",{"w":w1,"t":t},lambda:A.ce_mass_vjp(w1,t,F(4)))
    c2=call("Q03.alpha_two_eta",{"w":w2,"t":t},lambda:A.ce_mass_vjp(w2,t,F(4)))
    g1=call("Q03.shared_eta",{"alpha":F(4),"cell":c1},lambda:A.shared_value_vjp(c1,F(4)))
    g2=call("Q03.shared_two_eta",{"alpha":F(8),"cell":c2},lambda:A.shared_value_vjp(c2,F(8)))
    finish("Q03",{"symbolic_values":"(0,log(3)/4)","eta":F(4),"alpha":(F(4),F(8))},
        {"first":c1,"second":c2,"shared_first":g1,"shared_second":g2},
        {"alpha_equals_eta_prior":g1==c1["prior"],
         "valid_coupled_negative_component":g2==(F(-1,20),F(21,20)),
         "coupled_L1_exceeds_one":sum(abs(x) for x in g2)==F(11,10)})

    y=F(1,4);rho=F(1,4);k=F(1,2);amp=F(1,8);seed=F(3,2)
    u=(F(41,128),F(41,128));w=(F(2),F(1));x=(F(-1),F(1))
    cb=call("Q04.c0_zero_z",{"y":y,"tanh_z":F(0),"rho":rho,"k":k,"A":amp,"seed":seed},
            lambda:A.c0_split_vjp(y,F(0),rho,k,amp,seed=seed))
    reg=call("Q04.regression",{"w":w,"x":x,"u":u,"c0_bars":cb},
             lambda:A.two_atom_regression_vjp(w,x,u,cb["mean_bar"],cb["z_bar"]))
    du=(F(1,5),F(-1,7));dr=F(1,11);dk=F(-1,13);dA=F(1,17)
    dy=((F(2,3)*du[0]+F(1,3)*du[1])-y*dr-y**3*dk)/cb["D"]
    chained=A.dot(reg["children_bar"],du)+cb["rho_bar"]*dr+cb["kappa_bar"]*dk+cb["amplitude_bar"]*dA
    finish("Q04",{"y":y,"u":u,"rho":rho,"k":k,"A":amp,"du":du,"dr":dr,"dk":dk,"dA":dA},
        {"c0":cb,"regression":reg,"dy":dy,"seeded_chain":chained},
        {"actual_rational_cubic_primal":(1+rho)*y+k*y**3==u[0],
         "actual_tanh_zero_case":reg["z"]==0 and cb["g_z"]==0,
         "implicit_differential":chained==seed*dy,
         "child_sum":sum(reg["children_bar"])==seed/cb["D"],
         "outside_fee_coefficient":cb["outside_fee_bar"]==-seed})

    w=(F(3),F(2));x=(F(-1,2),F(2));u=(F(-1,4),F(1,2))
    bm=F(3,2);bz=F(-2,7);dw=(F(1,7),F(-2,9));dx=(F(1,11),F(-1,13));du=(F(1,5),F(-1,17))
    r=call("Q05.regression_all_inputs",{"w":w,"x":x,"u":u,"mean_bar":bm,"z_bar":bz},
           lambda:A.two_atom_regression_vjp(w,x,u,bm,bz))
    dm=sum(dw[i]*(u[i]-r["mean"])/sum(w)+w[i]*du[i]/sum(w) for i in range(2))
    dz=(du[1]-du[0])/r["span"]-(u[1]-u[0])*(dx[1]-dx[0])/r["span"]**2
    direct=bm*dm+bz*dz
    chain=A.dot(r["raw_weight_bar"],dw)+A.dot(r["increment_bar"],dx)+A.dot(r["children_bar"],du)
    finish("Q05",{"w":w,"x":x,"u":u,"dw":dw,"dx":dx,"du":du,"mean_bar":bm,"z_bar":bz},
        {"return":r,"direct_regression_differential":direct,"chain":chain},
        {"all_raw_law_increment_child_paths":chain==direct,
         "raw_mass_scale_invariance":A.dot(w,r["raw_weight_bar"])==0,
         "common_increment_translation":sum(r["increment_bar"])==0})

    p=F(1,5);w=(1-p,p);x=(F(-1,2),F(2));u=(F(-1,4),F(1,2))
    dxdp=(F(-25,16),F(-25,4));bm=F(3,2);bz=F(-2,7)
    r=call("Q06.standardized_point",{"p":p,"w":w,"x":x,"u":u,"mean_bar":bm,"z_bar":bz},
           lambda:A.two_atom_regression_vjp(w,x,u,bm,bz))
    pb=call("Q06.two_probability_paths",{"regression":r,"increment_dp":dxdp},
            lambda:A.probability_increment_chain(r,dxdp))
    direct=bm*F(3,4)+bz*F(9,16)
    finish("Q06",{"p":p,"x":x,"dxdp":dxdp,"u":u},
        {"regression":r,"complete_p_bar":pb,"direct_standardized_differential":direct},
        {"standardized_exact_point":(x[1]-x[0])**2==1/(p*(1-p)),
         "weight_and_increment_sum":pb==direct==F(27,28),
         "fixed_increment_partial_is_different":pb!=r["probability_plus_bar_fixed_increments"]})

    route=(F(1),F(2),F(3),F(4),F(5));ps=(F(1,4),F(1,3),F(2,5),F(1,2))
    ts=(F(1),F(1,2),F(1,4),F(2,3),F(1,3),F(3,4),F(1,8),F(4,5),F(1,5))
    events=[];effective=[ts[0]];flatw=[route[0]]
    for m,p in enumerate(ps):
        event=call("Q07.event."+str(m),{"p":p,"t":ts[1+2*m:3+2*m]},
            lambda m=m,p=p:A.ce_mass_vjp((1-p,p),ts[1+2*m:3+2*m],F(4)))
        events.append(event);effective.append(event["exponential_mass"])
        flatw.extend((route[m+1]*(1-p),route[m+1]*p))
    root=call("Q07.nested_root",{"w":route,"effective_exponentials":tuple(effective)},
              lambda:A.ce_mass_vjp(route,tuple(effective),F(4)))
    flat=call("Q07.flat_nine",{"w":tuple(flatw),"t":ts},
              lambda:A.ce_mass_vjp(tuple(flatw),ts,F(4)))
    flat_route=(flat["log_weight_bar"][0],)+tuple(sum(flat["log_weight_bar"][1+2*m:3+2*m]) for m in range(4))
    event_comparisons=[]
    for m,p in enumerate(ps):
        direct=call("Q07.event_log_normalization."+str(m),
            {"p":(1-p,p),"flat_log_bars":flat["log_weight_bar"][1+2*m:3+2*m]},
            lambda m=m,p=p:A.normalized_log_pullback((1-p,p),flat["log_weight_bar"][1+2*m:3+2*m]))
        nested=tuple(root["payoff_bar"][m+1]*v for v in events[m]["log_weight_bar"])
        event_comparisons.append({"direct":direct,"nested":nested})
    finish("Q07",{"route":route,"event_p":ps,"nine_exponential_values":ts,"eta":F(4)},
        {"events":tuple(events),"root":root,"flat":flat,"flat_route_bar":flat_route,
         "event_comparisons":tuple(event_comparisons)},
        {"same_CE_mass":root["exponential_mass"]/root["weight_mass"]==flat["exponential_mass"]/flat["weight_mass"],
         "route_log_paths":flat_route==root["log_weight_bar"],
         "four_event_normalization_paths":all(x["direct"]==x["nested"] for x in event_comparisons),
         "stop_has_one_leaf":len(ts)==9})

    p=(F(1,2),F(1,2));t=(F(1),F(1,3));scores=((F(-1),),(F(1),))
    exact=call("Q08.exact_finite_score",{"p":p,"t":t,"scores":scores,"eta":F(1)},
               lambda:A.exact_finite_score_sum(p,t,scores,F(1)))
    histories={}
    means={}
    for n in (1,2):
        records=[]
        for outcome in itertools.product((0,1),repeat=n):
            mass=F(1)
            for i in outcome:mass*=p[i]
            sn=-sum(t[i]*scores[i][0] for i in outcome)/sum(t[i] for i in outcome)
            records.append({"outcomes":outcome,"probability":mass,"self_normalized_ratio":sn})
        histories[n]=tuple(records)
        means[n]=sum(x["probability"]*x["self_normalized_ratio"] for x in records)
    finish("Q08",{"p":p,"t":t,"scores":scores,"sample_sizes":(1,2)},
        {"exact":exact,"all_histories":histories,"ratio_expectations":means},
        {"true_score_gradient":exact["gradient"]==(F(1,2),),
         "one_sample_biased":means[1]==0,
         "two_sample_biased":means[2]==F(1,4),
         "full_sample_enumeration":len(histories[1])==2 and len(histories[2])==4})

    good={"law_id":"1"*64,"forward_id":"2"*64,"support":("stop","continue"),
          "probability":(F(1,2),F(1,2)),
          "support_mode":"fixed_on_declared_parameter_neighborhood",
          "enumerated_or_sampled":"complete_finite_enumeration","law_used_by_objective":True,
          "hard_map":"parameter_independent_on_fixed_outcome",
          "terminal_dependency":"fixed_hard_constants",
          "gradient_scope":"conditional_policy_event","normalizer_scope":"exact_complete_enumeration"}
    valid=call("Q09.valid_declared_contract",good,lambda:validate_law_contract(good))
    invalids=(
      ("float",{"weights":(0.5,0.5)},TypeError,lambda:A.ce_mass_vjp((0.5,0.5),(F(1),F(1)),F(4))),
      ("zero_weight",{"weights":(F(0),F(1))},ValueError,lambda:A.ce_mass_vjp((F(0),F(1)),(F(1),F(1)),F(4))),
      ("zero_eta",{"eta":F(0)},ValueError,lambda:A.ce_mass_vjp((F(1),),(F(1),),F(0))),
      ("zero_span",{"increments":(F(1),F(1))},ValueError,lambda:A.two_atom_regression_vjp((F(1),F(1)),(F(1),F(1)),(F(0),F(1)),F(1),F(1))),
      ("nonzero_score_mean",{"scores":((F(1),),(F(1),))},ValueError,lambda:A.exact_finite_score_sum((F(1,2),F(1,2)),(F(1),F(1)),((F(1),),(F(1),)),F(4))),
      ("duplicate_support",{"support":("stop","stop")},ValueError,lambda:validate_law_contract(dict(good,support=("stop","stop")))),
      ("moving_support",{"support_mode":"changes_with_owner"},ValueError,lambda:validate_law_contract(dict(good,support_mode="changes_with_owner"))),
      ("changing_hard_map",{"hard_map":"differentiate_greedy_codec"},ValueError,lambda:validate_law_contract(dict(good,hard_map="differentiate_greedy_codec"))))
    rejected=[]
    for name,request,kind,fn in invalids:
        try:
            call("Q09.reject."+name,request,fn)
        except kind as error:
            rejected.append({"name":name,"exception":type(error).__name__,"message":str(error)})
        else:
            raise AssertionError("Expected fixed rejection "+name)
    finish("Q09",{"valid_contract":good,"rejection_names":tuple(x[0] for x in invalids)},
        {"valid_return":valid,"rejections":tuple(rejected)},
        {"eight_explicit_rejections":len(rejected)==8,
         "declared_contract_does_not_verify_sampler":valid["actual_sampler_or_primal_verified_here"] is False,
         "no_generator_hard_gradient_admission":valid["full_hard_generator_gradient_admitted"] is False})
    return {"schema":"ndu.recursive-lr.exact-nine.result.v1","passed":True,
            "groups":tuple(groups),"expected_requests":EXPECTED_REQUESTS,
            "expected_success_returns":EXPECTED_RETURNS,"expected_rejections":EXPECTED_REJECTIONS,
            "new_algebraic_qualification":True,"author_executions_before_freeze":0,
            "this_result_requires_the_new_actual_outer_receipt":True,
            "exp_log_tanh_cubic_calls":0,"models_targets_native_calls":0,"sampling_calls":0,
            "nonzero_tanh_forward_qualified":False,"actual_graph_admitted":False}

