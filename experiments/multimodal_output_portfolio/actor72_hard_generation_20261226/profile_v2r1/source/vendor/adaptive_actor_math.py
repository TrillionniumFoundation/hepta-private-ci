"""Joint twenty-three-block full-NDU direction; no automatic execution."""
import math
import numpy as np
import ntrain_parameters as old
import adaptive_actor_parameters as parameters
from natural400_common import owned
from integration_math import H,ATOL,RTOL,pattern,make_extension,extension,attach_leaf_bars,finite_difference,references

def directions(fixture):
    values=parameters.from_owner(fixture["owner"]);out={}
    for j,name in enumerate(parameters.NAMES):
        a=values[name];d=pattern(a.shape,3*j+1)
        if name=="initial_gain":lo,hi=.25,4.
        elif name in ("initial_mix","readout_mix"):lo,hi=0.,1.
        elif name=="readout_potentials":lo,hi=-1.,1.
        else:
            hi=16. if name in old.CONTROL_NAMES or name=="actor_mass" else 4.
            lo=-hi
        d=np.where((a>=lo+2*H)&(a<=hi-2*H),d,0.)
        norm=math.sqrt(float(np.sum(d*d)))
        if norm==0:raise ValueError("Fixed joint direction has no interior block: "+name)
        out[name]=owned(d/max(1.,norm))
    embedding=fixture["embedding"];d=pattern(embedding.shape,11)
    norm=np.sum(embedding*embedding,axis=2,keepdims=True)
    if np.any(np.abs(norm-1)>5e-5):raise ValueError("Original admitted feature norms")
    d-=np.sum(d*embedding,axis=2,keepdims=True)/norm*embedding
    d/=max(1.,math.sqrt(float(np.sum(d*d))))
    return {"parameters":out,"embedding":owned(d),"blocks":parameters.NAMES,
        "parameter_words":829287,"full_graph_missing_direction":False,
        "embedding_direction_is_tangent_at_saved_words":True}

def shifted_owner(fixture,direction,t):
    values=parameters.from_owner(fixture["owner"])
    return parameters.make_owner({name:owned(values[name]+t*direction["parameters"][name])
                                   for name in parameters.NAMES})

def pair_gradient(flat,upstream,direction):
    parameters.admit(flat,bounded=False)
    rows={name:float(np.sum(flat[name]*direction["parameters"][name]))
          for name in parameters.NAMES}
    embedding=float(np.sum(upstream["embedding"]*direction["embedding"]))
    return {"parameter_contributions":rows,"embedding_contribution":embedding,
       "analytic":math.fsum((*rows.values(),embedding)),
       "parameter_words":829287,"missing_bar_returned_but_no_discrete_mask_FD":True}

def once_chain_check(upstream,first,bridge):
    rows={}
    for name in ("embedding","missing"):
        expected=bridge[name]+first[name]
        actual=upstream[name]
        rows[name]={"shape":actual.shape,"word_equal":actual.dtype==expected.dtype
                    and actual.shape==expected.shape and actual.tobytes()==expected.tobytes()}
    return {"passed":all(x["word_equal"] for x in rows.values()),"rows":rows,
            "meaning":"Exactly one saved input-bridge return plus one direct Walsh return"}

def fee_check(obj,tree,bars):
    """Independently rebuild the root deductions from pre-fee saved values.

    No native C0, physical forward or hard scoring is called. The checks do
    not infer the uncharged value by adding a fee back to an already net value.
    """
    import natural400_terminal as terminal
    eta=4.;tol=2e-12;n=len(tree.packets)
    fee=tuple(float(x) for x in tree.qualification_initial_fee)
    mode="static" if tree.static else "dynamic"
    base_units=6 if tree.static else 7
    details=tuple(terminal.fees(packet,mode=mode) for packet in tree.packets)
    old_fixed=tuple(float(base_units*terminal.UNIT_PRICE+d["setup_fee"]+d["copy_fee"])
                    for d in details)
    raw_context=tuple(float(obj.values[()][i])-old_fixed[i] for i in range(n))
    net_context=tuple(raw_context[i]-fee[i] for i in range(n))
    def context(values):
        arguments=tuple(-eta*x for x in values);offset=max(arguments)
        terms=tuple(math.exp(x-offset) for x in arguments)
        den=math.fsum(terms)
        return -(offset+math.log(den/n))/eta,tuple(x/den for x in terms)
    raw_root,raw_tilt=context(raw_context)
    expected_root,expected_tilt=context(net_context)
    rows=[];checks=[]
    def compare(label,actual,expected):
        delta=abs(float(actual)-float(expected))
        row={"label":label,"actual":float(actual),"expected":float(expected),
             "absolute_error":delta,"tolerance":tol,
             "passed":math.isfinite(delta) and delta<=tol}
        checks.append(row)
    for i in range(n):
        rows.append({"row":i,"saved_pre_base_root":float(obj.values[()][i]),
             "base_setup_copy":old_fixed[i],"extra_initial":fee[i],
             "expected_net_context":net_context[i],
             "actual_net_context":float(obj.context_values[i])})
        compare("fixed_fee_row_%d"%i,obj.row_fixed_fees[i],old_fixed[i]+fee[i])
        compare("net_context_row_%d"%i,obj.context_values[i],net_context[i])
        compare("recursive_root_tilt_%d"%i,obj.context_posterior[i],expected_tilt[i])
    compare("recursive_root",obj.recursive_ndu,expected_root)
    # Saved M already includes its original path-specific base/emit/refine fees.
    # Rebuild its complete physical mixture from original logs and M; only the
    # newly declared extra root fee is deducted here, exactly once.
    moment_rows=[];physical_context=[]
    for i in range(n):
        terms=[]
        for path in obj.paths:
            node=tree.nodes[path]
            log_mass=float(node.log_reach[i])+float(node.log_policy[i,0])
            terms.append(math.exp(log_mass)*float(obj.moments[path][i]))
        total=math.fsum(terms)
        if not math.isfinite(total) or total<=0:
            raise ValueError("Positive finite independent physical moment")
        before=-math.log(total)/eta
        physical_context.append(before-fee[i])
        moment_rows.append({"row":i,"saved_path_moment_terms":tuple(terms),
            "summed_moment":total,"pre_extra_context":before,
            "extra_initial":fee[i],"expected_net_context":before-fee[i]})
    expected_external,external_tilt=context(tuple(physical_context))
    compare("independent_external_root",obj.external_ce,expected_external)
    for i in range(n):
        actual_tilt=math.fsum(float(x) for x in obj.external_path_posterior[i])
        if actual_tilt<=0 or not math.isfinite(actual_tilt):
            raise ValueError("Positive saved external context tilt")
        recovered=float(obj.external_ce)-math.log(n*actual_tilt)/eta
        moment_rows[i]["actual_net_from_saved_root_and_tilt"]=recovered
        compare("independent_external_context_%d"%i,recovered,physical_context[i])
        compare("independent_external_tilt_%d"%i,actual_tilt,external_tilt[i])
    actual_bar=bars["fee_bars"]["extra_initial"]
    expected_bar=-obj.context_posterior
    bar_equal=(actual_bar.dtype==expected_bar.dtype and actual_bar.shape==expected_bar.shape
               and actual_bar.tobytes()==expected_bar.tobytes())
    low=raw_root-max(fee);high=raw_root-min(fee)
    bound_pass=low-tol<=float(obj.recursive_ndu)<=high+tol
    return {"declared_extra_fee":fee,"pre_fee_root_rows":tuple(rows),
            "raw_root_before_extra":raw_root,"net_root_after_extra":float(obj.recursive_ndu),
            "independent_net_root":expected_root,"baseline_tilt":raw_tilt,
            "actual_root_tilt":tuple(map(float,obj.context_posterior)),
            "independent_root_tilt":expected_tilt,
            "minmax_bound":(low,high),"minmax_bound_passed":bound_pass,
            "physical_moment_rows":tuple(moment_rows),
            "independent_external_root":expected_external,
            "extra_initial_fee_bar":tuple(map(float,actual_bar)),
            "extra_initial_fee_bar_word_equal_to_negative_actual_root_tilt":bar_equal,
            "checks":tuple(checks),
            "passed":bar_equal and bound_pass and all(c["passed"] for c in checks),
            "no_extra_C0_or_tree_calls":True,"calibrated_hardware_cost":False}
