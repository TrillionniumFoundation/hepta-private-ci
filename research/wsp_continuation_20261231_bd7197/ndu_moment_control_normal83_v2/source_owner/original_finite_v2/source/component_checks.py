"""Fixed synthetic checks only. Imported original moment module is byte-preserved.
No model, dataset, optimizer, network, subprocess, RNG, SDK or native entry.
run_fixed(cases, emit, tick) is called only by the separately bound one-shot runner.
"""
from fractions import Fraction as Q
from math import isqrt, comb
import moment_region_bounds as M

def require(test, code):
    if not test:
        raise AssertionError(code)

def encoded(x):
    if type(x) is Q:
        return {"n_hex": hex(x.numerator), "d_hex": hex(x.denominator)}
    if isinstance(x, M.Radical):
        return x.record()
    if type(x) is int and abs(x) >= 2**53:
        return {"integer_hex": hex(x)}
    if type(x) in (tuple, list):
        return [encoded(y) for y in x]
    if type(x) is dict:
        return {str(k): encoded(v) for k, v in x.items()}
    return x

def run_fixed(cases, emit, tick, counters):
    require(type(counters) is dict and not counters, "COMPONENT_NONREENTRY")
    C = counters
    C.update({"run_calls_started": 1, "run_calls_completed": 0,
         "original_method_interval_attempted": 0, "original_method_interval_returned": 0,
         "original_method_interval_raised": 0,"cases_attempted": 0, "cases_completed": 0,
         "original_api_attempted": 0, "original_api_returned": 0,
         "original_api_raised": 0, "independent_integer_sqrt_calls": 0,
         "independent_exp_attempted": 0, "independent_exp_completed": 0,
         "independent_exp_terms_completed": 0, "control_centers_completed": 0,
         "control_F_identity_checks": 0, "control_Bellman_action_values": 0,
         "binomial_comb_returned": 0, "binomial_recurrence_checks": 0,
         "records_completed": 0})
    def record(kind, **data):
        tick()
        emit(encoded({"kind": kind, **data}))
        C["records_completed"] += 1
    def api(name, *args):
        tick()
        C["original_api_attempted"] += 1
        try:
            result = getattr(M, name)(*args)
        except BaseException:
            C["original_api_raised"] += 1
            raise
        C["original_api_returned"] += 1
        return result
    def method_interval(obj, bits):
        tick()
        C["original_method_interval_attempted"] += 1
        try:
            result = obj.outward_interval(bits) if type(obj) is M.ExactMomentBounds else obj.interval(bits)
        except BaseException:
            C["original_method_interval_raised"] += 1
            raise
        C["original_method_interval_returned"] += 1
        return result
    def begin():
        tick()
        C["cases_attempted"] += 1
    def done():
        C["cases_completed"] += 1
    def simplify(radical):
        p, q, r = radical
        if q == 0 or r == 0:
            return (p, Q(0), Q(0))
        C["independent_integer_sqrt_calls"] += 2
        u, v = isqrt(r.numerator), isqrt(r.denominator)
        if u*u == r.numerator and v*v == r.denominator:
            return (p + q*Q(u, v), Q(0), Q(0))
        return (p, q, r)
    def same_radical(actual, expected):
        a = simplify((actual.constant, actual.coefficient, actual.radicand))
        b = simplify(tuple(Q(s) for s in expected))
        return a[0] == b[0] and ((a[1] == b[1] == 0) or
               ((a[1] > 0) == (b[1] > 0) and a[1]**2*a[2] == b[1]**2*b[2]))
    def sqrt_ref(r, bits=64):
        C["independent_integer_sqrt_calls"] += 1
        scale = 1 << bits
        k = isqrt((r.numerator*scale*scale)//r.denominator)
        lo = Q(k, scale)
        hi = lo if k*k*r.denominator == r.numerator*scale*scale else Q(k+1, scale)
        return lo, hi
    def value_interval(mu, nu, beta, delta):
        lo, hi = sqrt_ref(1 + (nu-mu*mu)/delta)
        return mu + beta*delta*(1-hi), mu + beta*delta*(1-lo)
    def exp_ref(t, degree):
        tick()
        C["independent_exp_attempted"] += 1
        require(t >= 0 and degree+2 > t, "EXP_REFERENCE_DOMAIN")
        term = Q(1)
        total = Q(1)
        for j in range(1, degree+1):
            tick()
            term *= t / j
            total += term
            C["independent_exp_terms_completed"] += 1
        next_term = term * t / (degree+1)
        upper = total + next_term / (1-t/(degree+2))
        C["independent_exp_completed"] += 1
        return total, upper

    for case in cases["moment_cases"]:
        begin()
        values = tuple(Q(s) for s in case["input"])
        out = api("exact_moment_bounds", *values)
        require(out.lower_branch == case["lower_branch"], "LOWER_BRANCH:"+case["id"])
        require(out.upper_branch == case["upper_branch"], "UPPER_BRANCH:"+case["id"])
        require(same_radical(out.lower, case["lower"]), "LOWER_VALUE:"+case["id"])
        require(same_radical(out.upper, case["upper"]), "UPPER_VALUE:"+case["id"])
        interval = method_interval(out,64)
        record("moment", id=case["id"], inputs=case["input"],
               expected_lower=case["lower"], expected_upper=case["upper"],
               lower=out.lower, upper=out.upper,
               attaining_means=[out.lower_mean, out.upper_mean],
               attaining_second_moments=[out.lower_second_moment, out.upper_second_moment],
               interval=interval, passed=True)
        done()
    for case in cases["reject_cases"]:
        begin()
        error = None
        try:
            api("exact_moment_bounds", *(Q(s) for s in case["input"]))
        except ValueError as e:
            error = str(e)
        require(error == case["error"], "EXPECTED_REJECTION:"+case["id"])
        record("expected_rejection", id=case["id"], error=error, inputs=case["input"])
        done()
    for case in cases["constant_cases"]:
        begin()
        out = api("constant_range_value", *(Q(s) for s in case["input"]))
        require(same_radical(out, [case["value"], "0", "0"]), "CONSTANT_RANGE")
        record("constant_range", id=case["id"], result=out, passed=True)
        done()

    for rtext in cases["sqrt_cases"]["values"]:
        for bits in cases["sqrt_cases"]["precision_bits"]:
            begin()
            r = Q(rtext)
            lo, hi = api("sqrt_interval", r, bits)
            require(0 <= lo <= hi and lo*lo <= r <= hi*hi, "SQRT_ENCLOSURE")
            require(hi-lo <= Q(1, 1 << bits), "SQRT_WIDTH")
            record("sqrt", radicand=r, bits=bits, lower=lo, upper=hi, passed=True)
            done()
    for xtext in cases["log_cases"]["values"]:
        for terms in cases["log_cases"]["series_terms"]:
            begin()
            x = Q(xtext)
            lo, hi = api("log_interval_at_least_one", x, terms)
            require(0 <= lo <= hi, "LOG_ORDER")
            el = exp_ref(lo, cases["log_cases"]["independent_exp_series_degree"])
            eh = exp_ref(hi, cases["log_cases"]["independent_exp_series_degree"])
            require(el[1] <= x <= eh[0], "INDEPENDENT_EXP_LOG_ENCLOSURE")
            record("log", x=x, terms=terms, lower=lo, upper=hi,
                   exp_at_lower=el, exp_at_upper=eh, passed=True)
            done()
    for raw in cases["radical_cases"]["values"]:
        for bits in cases["radical_cases"]["precision_bits"]:
            begin()
            p, q, r = (Q(s) for s in raw)
            obj = M.Radical(p, q, r)
            lo, hi = method_interval(obj, bits)
            if q == 0:
                require(lo == hi == p, "ZERO_RADICAL")
            else:
                u, v = sorted(((lo-p)/q, (hi-p)/q))
                require(0 <= u <= v and u*u <= r <= v*v, "SIGNED_RADICAL_ENCLOSURE")
            require(hi-lo <= abs(q)*Q(1, 1 << bits), "SIGNED_RADICAL_WIDTH")
            record("radical", formula=raw, bits=bits, lower=lo, upper=hi, passed=True)
            done()
    for id_, beta in [("TYPE_BOOL", True), ("TYPE_INT", 1)]:
        begin()
        error = None
        try:
            api("constant_range_value", Q(0), Q(0), beta, Q(1))
        except ValueError as e:
            error = str(e)
        require(error == "EXACT_FRACTION_INPUTS_ONLY", "STRICT_SCALAR_TYPE")
        record("expected_type_rejection", id=id_, error=error)
        done()
    begin()
    error = None
    try:
        method_interval(M.Radical(Q(1), Q(0), Q(0)), True)
    except ValueError as e:
        error = str(e)
    require(error == "DECLARED_INTERVAL_PRECISION", "BOOL_PRECISION_REJECT")
    record("expected_type_rejection", id="ZERO_RADICAL_BOOL_PRECISION", error=error)
    done()
    transports = [
        ({"n_hex":"0x0","d_hex":"0x1"}, "0"),
        ({"n_hex":"-0x3","d_hex":"0x2"}, "-3/2"),
        ({"n_hex":"0x1","d_hex":"0x3"}, "1/3"),
        ({"n_hex":"-0x0","d_hex":"0x1"}, None),
        ({"n_hex":"0x2","d_hex":"0x4"}, None),
        ({"n_hex":"0x1","d_hex":"0x0"}, None)]
    for index, (wire, expected) in enumerate(transports):
        begin()
        got, error = None, None
        try:
            got = api("rational_from_record", wire)
        except ValueError as e:
            error = str(e)
        require((error is not None) if expected is None else got == Q(expected),
                "CANONICAL_RATIONAL_TRANSPORT")
        record("transport", index=index, input=wire, result=got,
               expected_rejection=expected is None, error=error)
        done()

    begin()
    pair = tuple(Q(x) for x in cases["cluster"]["antithetic_pair"])
    mean = sum(pair)/len(pair)
    second = sum(x*x for x in pair)/len(pair)
    wrong_second = mean*mean
    require(mean == Q(1,2) and second == Q(1,2) and
            second-mean*mean == Q(1,4) and wrong_second-mean*mean == 0,
            "MEMBER_SECOND_MOMENT_NOT_CLUSTER_MEAN_SQUARE")
    record("antithetic_negative_control", pair=pair, mean=mean,
           correct_second=second, wrong_second=wrong_second,
           correct_variance=second-mean*mean, wrong_variance=wrong_second-mean*mean)
    done()
    begin()
    groups = [tuple(Q(x) for x in g) for g in cases["cluster"]["unequal_clusters"]]
    member_mean = sum(sum(g) for g in groups)/sum(map(len, groups))
    uniform_cluster_mean = sum(sum(g)/len(g) for g in groups)/len(groups)
    weights = [Q(len(g), sum(map(len, groups))) for g in groups]
    require(member_mean == Q(2,3) and uniform_cluster_mean == Q(1,2) and
            sum(w*w for w in weights) == Q(5,9), "UNEQUAL_CLUSTER_TARGET")
    record("unequal_cluster_negative_control", groups=groups, weights=weights,
           uniform_member_mean=member_mean, uniform_cluster_mean=uniform_cluster_mean)
    done()

    control = cases["control"]
    beta, delta = Q(control["beta"]), Q(control["Delta"])
    policies = [tuple(p) for p in control["policies"]]
    l0, l1 = map(Q, control["lambda_range"])
    b0, b1 = map(Q, control["b_range"])
    nl, nb = control["grid_shape"]
    dl, db = (l1-l0)/nl, (b1-b0)/nb
    lip = 16*dl/2 + 16*db/2
    require(l0 == Q(1,2) and l1 == 2 and b0 == 0 and b1 == 4 and lip == Q(7,4),
            "FIXED_RATIONAL_OUTER_DOMAIN")
    control_summaries = []
    for model in control["models"]:
        begin()
        table = [[Q(x) for x in row] for row in model["outcome_table"]]
        laws = []
        for pi in policies:
            values = (table[0][pi[0]], table[1][pi[1]])
            mu = sum(values)/2
            nu = sum(g*g for g in values)/2
            laws.append((values, mu, nu))
        visited_intervals = {}
        maximum_center = None
        selected_best_lower = None
        maximum_interval_width = Q(0)
        for il in range(nl):
            for ib in range(nb):
                tick()
                lam = l0 + (il+Q(1,2))*dl
                b = b0 + (ib+Q(1,2))*db
                constant = -lam*b*b-delta*lam-beta*beta*delta/(4*lam)+beta*delta
                scores = []
                for values, mu, nu in laws:
                    direct = sum((1+2*lam*b)*g-lam*g*g for g in values)/2 + constant
                    square = (mu+beta*delta-lam*(nu-mu*mu+delta)
                              -beta*beta*delta/(4*lam)-lam*(b-mu)**2)
                    require(direct == square, "CONTROL_COMPLETE_SQUARE_IDENTITY")
                    scores.append(direct)
                    C["control_F_identity_checks"] += 1
                utilities = [[(1+2*lam*b)*g-lam*g*g for g in row] for row in table]
                C["control_Bellman_action_values"] += 4
                actions = tuple(0 if row[0] >= row[1] else 1 for row in utilities)
                bellman = sum(max(row) for row in utilities)/2 + constant
                best_index = scores.index(max(scores))
                require(bellman == scores[best_index] and policies[best_index] == actions,
                        "ENUMERATION_EQUALS_FIXED_PARAMETER_BELLMAN")
                if best_index not in visited_intervals:
                    _, mu, nu = laws[best_index]
                    visited_intervals[best_index] = value_interval(mu, nu, beta, delta)
                low, high = visited_intervals[best_index]
                selected_best_lower = low if selected_best_lower is None else max(selected_best_lower, low)
                maximum_interval_width = max(maximum_interval_width, high-low)
                maximum_center = bellman if maximum_center is None else max(maximum_center, bellman)
                record("control_center", model=model["id"], cell=[il,ib],
                       lambda_interval=[l0+il*dl,l0+(il+1)*dl],
                       b_interval=[b0+ib*db,b0+(ib+1)*db], center=[lam,b],
                       four_F_values=scores, Bellman=bellman, selected_policy=actions,
                       cell_upper=bellman+lip, feasible_NDU_interval=[low,high])
                C["control_centers_completed"] += 1
        # Exact finite-law reference revealed after the fixed grid; it never selects grid points.
        intervals = [value_interval(mu, nu, beta, delta) for _,mu,nu in laws]
        best_index = policies.index(tuple(model["expected_best_policy"]))
        lo_best, hi_best = intervals[best_index]
        require(all(i == best_index or lo_best > intervals[i][1] for i in range(len(laws))),
                "UNIQUE_FINITE_REFERENCE_OPTIMUM")
        values, mu, nu = laws[best_index]
        expression = M.Radical(mu+beta*delta,-beta*delta,1+(nu-mu*mu)/delta)
        require(same_radical(expression, model["expected_best_value"]), "CONTROL_EXPECTED_OPTIMUM")
        global_upper = maximum_center + lip
        require(selected_best_lower <= hi_best and global_upper >= hi_best, "GLOBAL_GRID_ENCLOSURE")
        require(global_upper-selected_best_lower <= lip+maximum_interval_width,
                "GRID_AND_OUTWARD_EVALUATION_ERROR_ACCOUNTING")
        for index, ((values,mu,nu), interval) in enumerate(zip(laws, intervals)):
            record("control_full_law", model=model["id"], policy=policies[index],
                   branch_probabilities=[Q(1,2),Q(1,2)], complete_returns=values,
                   mean=mu, second=nu, variance=nu-mu*mu, NDU_interval=interval)
        wrong_index = policies.index(tuple(model["wrong_policy"]))
        require(intervals[wrong_index][1] < lo_best, "CONDITIONAL_REOPTIMIZATION_NEGATIVE_CONTROL")
        mixture = tuple(g for values,_,_ in laws for g in values)
        mm, mn = sum(mixture)/len(mixture), sum(g*g for g in mixture)/len(mixture)
        mixed_interval = value_interval(mm, mn, beta, delta)
        require(mixed_interval[1] < lo_best, "FIXED_RANDOMIZED_MIXTURE_BOUND")
        restricted = None
        if "restricted_policy_indices" in model:
            indices = model["restricted_policy_indices"]
            restricted = [max(intervals[i][0] for i in indices),
                          max(intervals[i][1] for i in indices)]
            require(restricted[1] < lo_best, "OMITTED_CUMULATIVE_RETURN_NEGATIVE_CONTROL")
        summary = {"model":model["id"], "best_policy":policies[best_index],
                   "reference_optimum_interval":[lo_best,hi_best],
                   "conditional_reoptimization_interval":intervals[wrong_index],
                   "restricted_physical_state_only_interval":restricted,
                   "uniform_policy_mixture_branches":mixture,
                   "uniform_policy_mixture_mean":mm,"uniform_policy_mixture_second":mn,
                   "uniform_policy_mixture_NDU_interval":mixed_interval,
                   "algorithm_global_lower":selected_best_lower,"algorithm_global_upper":global_upper,
                   "grid_Lipschitz_error_bound":lip,"outward_evaluation_width_bound":maximum_interval_width,
                   "observed_enclosure_gap":global_upper-selected_best_lower,
                   "close_to_optimal_gap_claimed":False}
        record("control_summary", **summary)
        control_summaries.append(encoded(summary))
        done()

    begin()
    design = cases["cluster"]["exact_binomial"]
    n, K, delta_s = design["n_independent_clusters"], design["K"], Q(design["delta"])
    require(n == 64 and design["members_each"] == 2 and K == 1 and delta_s == Q(1,1000),
            "FIXED_DIAGNOSTIC_DESIGN")
    correct = api("cluster_radius_upper", K, delta_s, (2,)*n,
                  design["precision_bits"], design["series_terms"])
    wrong = api("cluster_radius_upper", K, delta_s, (1,)*(2*n),
                design["precision_bits"], design["series_terms"])
    require(correct["effective_cluster_count"] == n and
            wrong["effective_cluster_count"] == 2*n, "CLUSTER_EFFECTIVE_COUNT")
    ll, lu = api("log_interval_at_least_one", 4*K/delta_s, design["series_terms"])
    correct_lo = api("sqrt_interval", ll/(2*n), design["precision_bits"])[0]
    wrong_lo = api("sqrt_interval", ll/(4*n), design["precision_bits"])[0]
    cut_c, cut_w = design["correct_cutoff_absolute_success_count"], design["wrong_2n_cutoff_absolute_success_count"]
    require(Q(cut_c-1,n) < correct_lo <= correct["radius_upper"] < Q(cut_c,n),
            "CORRECT_RADIUS_INTEGER_CUTOFF")
    require(Q(cut_w-1,n) < wrong_lo <= wrong["radius_upper"] < Q(cut_w,n),
            "WRONG_RADIUS_INTEGER_CUTOFF")
    denominator = 1 << n
    rec, total, tail_correct, tail_wrong = 1, 0, 0, 0
    for k in range(n+1):
        tick()
        count = comb(n,k)
        C["binomial_comb_returned"] += 1
        require(count == rec, "INDEPENDENT_BINOMIAL_RECURRENCE")
        C["binomial_recurrence_checks"] += 1
        total += count
        tc, tw = abs(k-n//2) >= cut_c, abs(k-n//2) >= cut_w
        if tc: tail_correct += count
        if tw: tail_wrong += count
        record("binomial_mass", k=k, multiplicity=count, probability=Q(count,denominator),
               empirical_member_mean=Q(k,n), empirical_member_second=Q(k,n),
               correct_radius_failure=tc, wrong_2n_radius_failure=tw)
        if k < n:
            numerator = rec*(n-k)
            require(numerator % (k+1) == 0, "EXACT_BINOMIAL_DIVISION")
            rec = numerator//(k+1)
    require(total == denominator, "BINOMIAL_TOTAL_MASS")
    pc, pw = Q(tail_correct,denominator), Q(tail_wrong,denominator)
    require(pc <= delta_s < pw, "PREDECLARED_TWO_N_COUNTEREXAMPLE")
    record("cluster_coverage_diagnostic",
           target="uniform member law of 64 independent identical-pair Bernoulli clusters",
           no_samples_drawn=True, actual_population_claim=False, preselected_analytic_example=True,
           true_member_mean=Q(1,2), true_member_second=Q(1,2), true_member_variance=Q(1,4),
           correct_cluster_count=n, wrong_independence_assumption_count=2*n,
           correct_radius_interval=[correct_lo,correct["radius_upper"]],
           wrong_radius_interval=[wrong_lo,wrong["radius_upper"]],
           correct_cutoff=cut_c, wrong_cutoff=cut_w,
           exact_correct_failure_probability=pc, exact_wrong_failure_probability=pw,
           declared_delta=delta_s, log_interval=[ll,lu])
    done()
    require(C["cases_attempted"] == C["cases_completed"] == 83, "FIXED_CASE_COUNT")
    require(C["records_completed"] == 1180, "FIXED_RECORD_COUNT")
    require(C["original_api_attempted"] == 73 and C["original_api_returned"] == 61 and
            C["original_api_raised"] == 12, "ORIGINAL_TOP_LEVEL_FUNCTION_COUNTS")
    require(C["original_method_interval_attempted"] == 29 and
            C["original_method_interval_returned"] == 28 and
            C["original_method_interval_raised"] == 1, "ORIGINAL_INTERVAL_METHOD_COUNTS")
    require(C["control_centers_completed"] == 1024 and
            C["control_F_identity_checks"] == 4096 and
            C["control_Bellman_action_values"] == 4096, "FIXED_CONTROL_COUNTS")
    require(C["binomial_comb_returned"] == C["binomial_recurrence_checks"] == 65,
            "FIXED_BINOMIAL_COUNTS")
    require(C["independent_exp_attempted"] == C["independent_exp_completed"] == 16 and
            C["independent_exp_terms_completed"] == 2048, "FIXED_EXP_REFERENCE_COUNTS")
    C["run_calls_completed"] = 1
    return {"status":"COMPLETED_FIXED_SYNTHETIC_COMPONENT",
            "counts":dict(C), "control":control_summaries,
            "cluster_exact_tail":{"correct":encoded(pc),"wrong_2n":encoded(pw)},
            "real_payoff_or_policy_admission":False,
            "original_u512_sixteen_input_experiment_modified":False,
            "sampling":0,"RNG":0,"neural_models":0,"forward":0,"gradient":0,
            "H_requests":0,"SDK":0,"HIA_VM":0,"HIA_native_calls":0,"stdlib_C_arithmetic_is_used":True,
            "count_scope":"Explicit logical checks, top-level original function calls and interval method calls; not all internal Python arithmetic operations."}
