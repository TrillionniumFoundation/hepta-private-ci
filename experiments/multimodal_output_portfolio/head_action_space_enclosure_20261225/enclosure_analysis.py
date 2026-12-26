"""Six retained histories: strict free-action bounds and saved-scorer differences."""
from fractions import Fraction as Q
from exact_arithmetic import Interval, Invalid
from terminal_problem import A, ETA
from terminal_oracle import solve_history
from saved_inputs import PRICE, admit


def ce(moment, engine):
    value = engine.log(moment)
    return Interval(-value.upper/ETA,-value.lower/ETA)


def multiply(a, b, engine):
    if a.lower < 0 or b.lower < 0:
        raise Invalid("Only nonnegative moment products")
    return engine.outward(a.lower*b.lower,a.upper*b.upper)


def saved_output_moment(history, engine):
    p = history["problem"]
    u = history["saved_pixels"]
    rows = []
    lower = upper = Q()
    for target,(beta,label,image,c) in enumerate(zip(p.beta,p.labels,p.images,p.visible_errors)):
        engine.work.tick("coordinate_squared_terms",32)
        error = sum(((x-y)*(x-y) for x,y in zip(u,image)),Q())+c
        for token,pi in enumerate(history["saved_token_law"]):
            engine.work.tick("retained_atom_terms")
            mass = beta*pi
            z = -Q(2)-Q(2)*(token==label)+A*error
            value = engine.exp(z)
            lower += mass*value.lower; upper += mass*value.upper
            rows.append({"target":target,"token":token,"joint_mass":mass,
                         "reward_before_work":-z/ETA,"exponential":value})
    moment = engine.outward(lower,upper)
    return moment,rows


def analyze(raw, engine, store):
    histories,admission = admit(raw,store)
    results = []
    for history in histories:
        problem = history["problem"]
        store.save(problem.identity+"_INPUT.json",history)
        result = solve_history(problem,engine,store.event)
        at_saved,atoms = saved_output_moment(history,engine)
        saved_ce = ce(at_saved,engine)
        old = history["saved_terminal_value"]
        result.update(mode=history["mode"],context=history["context"],event=history["event"],
                      weight=history["weight"],work=history["work"],saved_normalized_moment=at_saved,
                      saved_normalized_terminal_ce=saved_ce,saved_scorer_terminal_value=old,
                      normalized_real_minus_saved_scorer=Interval(saved_ce.lower-old,saved_ce.upper-old))
        store.save(problem.identity+"_SAVED_ATOMS.json",{"atoms":atoms,"complete_atoms":30,
                    "normalization_changes_recorded":True,"model_calls":0})
        store.save(problem.identity+"_RESULT.json",result)
        results.append(result)
    if len(results)!=6:
        raise Invalid("Exactly six retained histories")
    pooled = {}
    for mode in ("static","query"):
        rows = [x for x in results if x["mode"]==mode]
        best = Interval(sum((x["weight"]*x["free_terminal_optimal_moment"].lower for x in rows),Q()),
                        sum((x["weight"]*x["free_terminal_optimal_moment"].upper for x in rows),Q()))
        saved = Interval(sum((x["weight"]*x["saved_normalized_moment"].lower for x in rows),Q()),
                         sum((x["weight"]*x["saved_normalized_moment"].upper for x in rows),Q()))
        factor = engine.exp(ETA*PRICE*(19 if mode=="static" else 37))
        net = multiply(best,factor,engine)
        saved_net = multiply(saved,factor,engine)
        saved_ce = ce(saved_net,engine)
        old = admission["saved_initial_"+mode]["external_ce_word"]
        pooled[mode] = {"path_units":19 if mode=="static" else 37,
            "optimal_free_terminal_net_moment":net,"optimal_free_terminal_net_ce":ce(net,engine),
            "saved_outputs_normalized_net_moment":saved_net,"saved_outputs_normalized_net_ce":saved_ce,
            "saved_scorer_external_ce_word":old,
            "normalized_real_minus_saved_scorer":Interval(saved_ce.lower-old,saved_ce.upper-old)}
    threshold = engine.exp(-ETA*admission["hard_reference_ce_word"])
    candidate = pooled["query"]["optimal_free_terminal_net_moment"]
    gap = Interval(candidate.lower-threshold.upper,candidate.upper-threshold.lower)
    outcome = ("free_query_action_class_excluded_on_declared_real_law"
               if gap.lower>0 else "not_excluded_by_this_bound")
    result = {"passed":True,"outcome":outcome,"histories":results,"pooled":pooled,
        "fixed_baseline_ce_word":admission["hard_reference_ce_word"],
        "fixed_baseline_moment_interval":threshold,"query_optimal_moment_minus_baseline":gap,
        "input_admission":admission,"work_counts":dict(engine.work.counts),
        "profile":"Normalized real law of retained binary64 parameters; not the original NumPy IEEE graph.",
        "oracle_scope":"Independent deterministic token and continuous image per retained history; a relaxation of every bounded shared head.",
        "new_model_calls":0,"new_reverse_calls":0,"new_neural_optimizer_updates":0,"new_inputs":0,
        "static_or_query_head_selected":False,"deployment_cost_of_oracle_not_claimed_zero":True}
    store.save("ANALYSIS_BEFORE_FINAL_CHECK.json",result)
    return result
