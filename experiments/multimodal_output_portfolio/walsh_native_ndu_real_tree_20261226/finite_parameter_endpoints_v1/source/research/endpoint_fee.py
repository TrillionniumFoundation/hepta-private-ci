"""Forward-only fee reconstruction copied from the qualified check.
Candidate VJP bars are not evaluated or synthesized.
"""
import math

def fee_forward_check(obj,tree):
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
            "new_reverse_fee_bar_evaluated":False,
            "checks":tuple(checks),
            "passed":bound_pass and all(c["passed"] for c in checks),
            "no_extra_C0_or_tree_calls":True,"calibrated_hardware_cost":False}
