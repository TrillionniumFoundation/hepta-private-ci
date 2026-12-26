"""A finite iteration plus a strong-convexity enclosure, not an optimizer claim."""
from fractions import Fraction as Q
from exact_arithmetic import Interval, Invalid
from terminal_problem import (A, DIMENSION, ETA, ITERATIONS, Problem,
                              check_image, nearest_iterate)


def evaluate(problem, token, u, engine):
    if type(problem) is not Problem or token not in problem.candidate_tokens:
        raise Invalid("A supported deterministic token is required")
    check_image(u)
    terms = []
    for beta,label,image,c in zip(problem.beta,problem.labels,problem.images,problem.visible_errors):
        engine.work.tick("support_scans")
        engine.work.tick("coordinate_squared_terms", DIMENSION)
        error = sum(((v-j)*(v-j) for v,j in zip(u,image)),Q())+c
        exponent = -Q(2)-Q(2)*(token==label)+A*error
        value = engine.exp(exponent)
        terms.append(Interval(beta*value.lower,beta*value.upper))
    lower = sum((x.lower for x in terms),Q())
    upper = sum((x.upper for x in terms),Q())
    moment = engine.outward(lower,upper)
    if moment.lower <= 0:
        raise Invalid("The terminal moment must remain strictly positive")
    means = []
    for coordinate in range(DIMENSION):
        a = sum((v.lower*j[coordinate] for v,j in zip(terms,problem.images)),Q())
        b = sum((v.upper*j[coordinate] for v,j in zip(terms,problem.images)),Q())
        enclosed = engine.outward(a/upper,b/lower)
        means.append(Interval(max(Q(0),enclosed.lower),min(Q(1),enclosed.upper)))
    return {"moment":moment,"tilted_mean":tuple(means)}


def solve_token(problem, token, engine, emit):
    if type(problem) is not Problem or token not in problem.candidate_tokens:
        raise Invalid("Complete finite joint-law problem required before the first iteration")
    engine.work.tick("problem_calls")
    u = (Q(1,2),)*DIMENSION
    for iteration in range(ITERATIONS):
        emit("iteration_before",problem=problem.identity,token=token,iteration=iteration,u=u)
        value = evaluate(problem,token,u,engine)
        emit("iteration_return",problem=problem.identity,token=token,iteration=iteration,
             u=u,moment=value["moment"],tilted_mean=value["tilted_mean"])
        engine.work.tick("contraction_updates")
        u = tuple(nearest_iterate((x.lower+x.upper)/2) for x in value["tilted_mean"])
    emit("residual_before",problem=problem.identity,token=token,u=u)
    final = evaluate(problem,token,u,engine)
    residual_squared_upper = sum((max(abs(v-x.lower),abs(v-x.upper))**2
                                   for v,x in zip(u,final["tilted_mean"])),Q())
    gap = engine.outward(Q(0),residual_squared_upper/Q(128)).upper
    correction = engine.exp(-ETA*gap)
    optimum = engine.outward(final["moment"].lower*correction.lower,final["moment"].upper)
    result = {"problem":problem.identity,"token":token,"iterations":ITERATIONS,"u":u,
              "moment_at_u":final["moment"],"tilted_mean":final["tilted_mean"],
              "residual_squared_upper":residual_squared_upper,"utility_gap_upper":gap,
              "optimal_terminal_moment":optimum,"new_model_calls":0}
    emit("token_result",**result)
    if not Q(0) < optimum.lower <= optimum.upper:
        raise Invalid("Optimal terminal moment enclosure invalid")
    return result


def solve_history(problem, engine, emit):
    if type(problem) is not Problem:
        raise Invalid("Complete immutable target law")
    rows = [solve_token(problem,j,engine,emit) for j in problem.candidate_tokens]
    interval = Interval(min(x["optimal_terminal_moment"].lower for x in rows),
                        min(x["optimal_terminal_moment"].upper for x in rows))
    winner = min(range(len(rows)),key=lambda i:(rows[i]["optimal_terminal_moment"].upper,rows[i]["token"]))
    return {"identity":problem.identity,"candidate_tokens":problem.candidate_tokens,
            "tokens":rows,"free_terminal_optimal_moment":interval,
            "best_saved_upper_bound_witness_token":rows[winner]["token"],
            "witness_is_not_a_shared_head_or_deployed_policy":True}
