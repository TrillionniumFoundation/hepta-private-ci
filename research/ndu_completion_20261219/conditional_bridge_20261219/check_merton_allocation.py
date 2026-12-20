"""Exact finite checks for three distinct resource-allocation interpretations.

No media, model parameters, natural labels, network access or cloud calls.
Every execution requires a fresh result path.
"""
import argparse
from fractions import Fraction as F
from functools import lru_cache
import hashlib
import itertools
import json
import math
from pathlib import Path
from time import perf_counter


def solve(matrix, rhs):
    rows = [[F(x) for x in row] + [F(y)] for row,y in zip(matrix,rhs)]
    n = len(rows)
    for j in range(n):
        pivot = next(i for i in range(j,n) if rows[i][j])
        rows[j], rows[pivot] = rows[pivot], rows[j]
        divisor = rows[j][j]
        rows[j] = [x/divisor for x in rows[j]]
        for i in range(n):
            if i != j:
                factor = rows[i][j]
                rows[i] = [x-factor*y for x,y in zip(rows[i],rows[j])]
    return [row[-1] for row in rows]


def dot(left,right):
    return sum(a*b for a,b in zip(left,right))


def matvec(matrix,vector):
    return [dot(row,vector) for row in matrix]


def compositions(total,parts):
    if parts == 1:
        yield (total,)
    else:
        for first in range(total+1):
            for tail in compositions(total-first,parts-1):
                yield (first,)+tail


def square_root(value):
    a,b = math.isqrt(value.numerator),math.isqrt(value.denominator)
    assert a*a == value.numerator and b*b == value.denominator
    return F(a,b)


def variance(coefficients,counts):
    return sum(b/n for b,n in zip(coefficients,counts))


def integer_dp(coefficients,costs,budget):
    m = len(costs)
    @lru_cache(None)
    def stage(i,left):
        if i == m:
            return F(0),()
        rows=[]
        future_minimum = sum(costs[i+1:])
        for count in range(1,(left-future_minimum)//costs[i]+1):
            value,tail=stage(i+1,left-costs[i]*count)
            rows.append((coefficients[i]/count+value,(count,)+tail))
        if not rows:
            raise ValueError("insufficient budget for required positive counts")
        return min(rows)
    return stage(0,budget)


def brute_allocations(coefficients,costs,budget):
    rows=[]
    for counts in itertools.product(*(range(1,budget//c+1) for c in costs)):
        if dot(counts,costs) <= budget:
            rows.append((variance(coefficients,counts),counts))
    return sorted(rows)


def ratio_greedy(coefficients,costs,budget):
    counts=[1]*len(costs)
    left=budget-sum(costs)
    assert left>=0
    while True:
        available=[i for i,c in enumerate(costs) if c<=left]
        if not available:
            break
        index=max(available,key=lambda i:(coefficients[i]/(counts[i]*(counts[i]+1)*costs[i]),-i))
        counts[index]+=1;left-=costs[index]
    return variance(coefficients,counts),tuple(counts)


def gaussian_mixture_check():
    shared=[F(1),F(-1),F(1),F(-1)]
    covariance=[[F(i+1 if i==j else 0)+shared[i]*shared[j]/4 for j in range(4)] for i in range(4)]
    net_mean=[F(1,5),F(3,5),F(1),F(9,5)]
    matrix=[row+[F(1)] for row in covariance]+[[F(1)]*4+[F(0)]]
    solution=solve(matrix,net_mean+[F(1)])
    weights,multiplier=solution[:4],solution[4]
    assert weights==[F(1,10),F(1,5),F(3,10),F(2,5)] and multiplier==F(3,20)
    def ce(w):
        return dot(net_mean,w)-dot(w,matvec(covariance,w))/2
    optimum=ce(weights)
    assert optimum==F(131,200)
    gradients=[a-b for a,b in zip(net_mean,matvec(covariance,weights))]
    assert all(g==multiplier for g in gradients)
    grid=[(ce(tuple(F(x,20) for x in row)),row) for row in compositions(20,4)]
    assert max(x[0] for x in grid)==optimum
    assert sum(x[0]==optimum for x in grid)==1
    vertices=[ce([F(int(i==j)) for i in range(4)]) for j in range(4)]
    return {"covariance":[[str(x) for x in row] for row in covariance],
            "positive_definiteness_reason":"diag(1,2,3,4) plus a positive semidefinite rank-one matrix",
            "net_mean":[str(x) for x in net_mean],"rho":"1","weights":[str(x) for x in weights],
            "equality_multiplier":str(multiplier),"CE":str(optimum),
            "unit_simplex_grid_denominator":20,"grid_points":len(grid),
            "unique_grid_optimum_matches_continuous_KKT":True,
            "vertex_CEs":[str(x) for x in vertices],"scalar_gaussian_surrogate_not_media_bytes":True}


def sampling_allocation_check():
    weights=[F(2,5),F(3,10),F(1,5),F(1,10)]
    variances=[F(1),F(9),F(4),F(16)]
    coefficients=[w*w*v for w,v in zip(weights,variances)]
    costs,budget=[1,4,1,9],38
    total=sum(square_root(b*c) for b,c in zip(coefficients,costs))
    counts=[F(budget)*square_root(b/c)/total for b,c in zip(coefficients,costs)]
    lower=total*total/budget
    assert counts==[F(4),F(9,2),F(4),F(4,3)]
    assert dot(counts,costs)==budget and variance(coefficients,counts)==lower==F(19,50)
    marginal=[b/(c*n*n) for b,c,n in zip(coefficients,costs,counts)]
    assert marginal==[F(1,100)]*4
    floors=tuple(n.numerator//n.denominator for n in counts)
    ceilings=tuple(-(-n.numerator//n.denominator) for n in counts)
    assert dot(floors,costs)==33 and dot(ceilings,costs)==46>budget
    best,allocation=integer_dp(coefficients,costs,budget)
    brute=brute_allocations(coefficients,costs,budget)
    assert (best,allocation)==brute[0] and best==F(197,500)
    assert all(value>=lower for value,_ in brute)
    tied=[list(n) for value,n in brute if value==best]
    min_count=min(counts)
    rounding_bound=lower/(1-1/min_count)
    assert variance(coefficients,floors)<=rounding_bound
    unit_greedy=ratio_greedy(coefficients,[1]*4,20)
    assert unit_greedy==integer_dp(coefficients,[1]*4,20)==(F(177,800),(4,8,4,4))
    bad_coeff,bad_cost,bad_budget=[F(6),F(8)],[2,3],8
    failed_greedy=ratio_greedy(bad_coeff,bad_cost,bad_budget)
    actual=integer_dp(bad_coeff,bad_cost,bad_budget)
    assert failed_greedy==(F(11),(2,1)) and actual==(F(10),(1,2))
    equal_spend=[F(budget,4*c) for c in costs]
    perfect_correlation_floor=sum(coefficients)
    assert perfect_correlation_floor==F(129,100)
    # rho=2, direct price eta=1/100 gives these same unconstrained n values.
    # With a cap of 76, only 38 units are worth using in this continuous model.
    rho,price,large_cap=F(2),F(1,100),76
    priced=[square_root(rho*b/(2*price*c)) for b,c in zip(coefficients,costs)]
    assert priced==counts and dot(priced,costs)<large_cap
    return {"fixed_statistic_weights":[str(x) for x in weights],
            "per_sample_variance":[str(x) for x in variances],
            "variance_coefficients":[str(x) for x in coefficients],"per_sample_cost":costs,"budget":budget,
            "continuous_counts":[str(x) for x in counts],
            "continuous_cost":str(dot(counts,costs)),"minimum_continuous_variance":str(lower),
            "budget_shares":[str(c*n/budget) for c,n in zip(costs,counts)],
            "continuous_equal_spend_variance":str(variance(coefficients,equal_spend)),
            "floor_counts":list(floors),"floor_cost":dot(floors,costs),
            "floor_variance":str(variance(coefficients,floors)),
            "ceiling_counts":list(ceilings),"ceiling_cost":dot(ceilings,costs),
            "DP_variance":str(best),"DP_counts":list(allocation),"DP_cost":dot(allocation,costs),
            "all_optimal_integer_counts":tied,"feasible_integer_allocations_enumerated":len(brute),
            "integer_gap_over_relaxation":str(best-lower),
            "floor_rounding_bound":str(rounding_bound),
            "unit_cost_greedy_checked":{"counts":list(unit_greedy[1]),"variance":str(unit_greedy[0]),"budget":20},
            "unequal_cost_ratio_greedy_counterexample":{"coefficients":["6","8"],"costs":bad_cost,
                "budget":bad_budget,"greedy_counts":list(failed_greedy[1]),"greedy_variance":"11","greedy_cost":7,
                "optimal_counts":list(actual[1]),"optimal_variance":"10","optimal_cost":8},
            "perfect_within_channel_correlation_variance_for_any_counts":str(perfect_correlation_floor),
            "priced_continuous_budget_not_fully_used":{"rho":str(rho),"utility_price":str(price),
                "cap":large_cap,"optimal_spend":str(dot(priced,costs))}}


def bang_bang_check():
    coefficients=[F(3,10),F(4,5),F(1,10),F(3,5)]
    grid=[tuple(F(x,8) for x in row[:4]) for row in compositions(8,5)]
    scores=[dot(coefficients,pi) for pi in grid]
    winners=[pi for pi,v in zip(grid,scores) if v==max(scores)]
    assert winners==[(F(0),F(1),F(0),F(0))]
    tied=[F(4,5),F(4,5),F(1,10),F(3,5)]
    ties=[pi for pi in grid if dot(tied,pi)==F(4,5)]
    assert len(ties)==9 and all(pi[2]==pi[3]==0 and pi[0]+pi[1]==1 for pi in ties)
    assert max(dot([-x for x in coefficients],pi) for pi in grid)==0
    @lru_cache(None)
    def value(steps,budget,mask):
        stop=F(mask==3)
        if steps==0 or budget==0:
            return stop
        return max(stop,*(value(steps-1,budget-1,mask|(1<<i)) for i in range(2)))
    plans=[]
    def walk(steps,budget,mask,sequence):
        plans.append((F(mask==3),sequence+("stop",),budget,mask))
        if steps and budget:
            for mode in range(2):
                next_mask=mask|(1<<mode)
                if steps==1:
                    plans.append((F(next_mask==3),sequence+(mode,),budget-1,next_mask))
                else:
                    walk(steps-1,budget-1,next_mask,sequence+(mode,))
    walk(2,2,0,())
    assert len(plans)==7
    optimum=max(row[0] for row in plans)
    assert value(2,2,0)==optimum==1
    sequences=[list(row[1]) for row in plans if row[0]==optimum]
    assert sequences==[[0,1],[1,0]]
    return {"linear_coefficients":[str(x) for x in coefficients],"simplex_grid_points":len(grid),
            "unique_optimum":[str(x) for x in winners[0]],"optimal_value":"4/5",
            "equal_share_value":str(dot(coefficients,[F(1,4)]*4)),
            "two_maximum_channels_tied_grid_optima":len(ties),"negative_coefficients_select_idle":True,
            "sequential_two_channel_completion":{"horizon":2,"budget":2,"enumerated_paths":len(plans),
                "optimal_value":"1","optimal_sequences":sequences,
                "every_active_step_selects_one_channel":True,"both_channels_completed_over_time":True},
            "noise_scaling_example":{"independent_channel_variances":["1","9"],"equal_shares":["1/2","1/2"],
                "time_allocation_instantaneous_variance":"5",
                "amplitude_mixture_instantaneous_variance":"5/2",
                "variance_of_equal_weight_means_with_two_samples_each":"5/4"}}


def non_gaussian_check():
    a=[(-1.,.5),(1.,.5)]
    b=[(-2.,.125),(0.,.75),(2.,.125)]
    def ce(rows,rho):
        return -math.log(sum(p*math.exp(-rho*x) for x,p in rows))/rho
    for rows in (a,b):
        assert sum(p*x for x,p in rows)==0 and sum(p*x*x for x,p in rows)==1
    first,second=ce(a,1.),ce(b,1.)
    assert second<first and abs(first-second)>1e-3
    checks=[]
    for rows in (a,b):
        width=max(x for x,p in rows)-min(x for x,p in rows)
        for rho in (.1,1.):
            exact=ce(rows,rho);approximation=-rho/2
            bound=rho*rho*width**3/6
            assert abs(exact-approximation)<=bound
            checks.append({"width":width,"rho":rho,"exact_CE":exact,"mean_variance_CE":approximation,
                           "third_derivative_remainder_bound":bound})
    return {"distribution_A":a,"distribution_B":b,"same_mean":0,"same_variance":1,
            "rho":1,"CE_A":first,"CE_B":second,"mean_variance_proxy_both":-.5,
            "bounded_reward_Taylor_checks":checks}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    if args.output.exists():
        raise FileExistsError("use a fresh output path")
    started=perf_counter()
    result={"scope":"Exact artificial allocation problems, not measured multimodal quality or resource savings.",
            "source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "gaussian_scalar_mixture":gaussian_mixture_check(),
            "independent_mean_sampling":sampling_allocation_check(),
            "linear_time_allocation":bang_bang_check(),
            "non_gaussian_same_moments_counterexample":non_gaussian_check(),
            "elapsed_seconds":perf_counter()-started}
    args.output.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({"output":str(args.output),
        "Gaussian_CE":result["gaussian_scalar_mixture"]["CE"],
        "continuous_sampling_variance":result["independent_mean_sampling"]["minimum_continuous_variance"],
        "integer_sampling_variance":result["independent_mean_sampling"]["DP_variance"],
        "enumerated_sampling_allocations":result["independent_mean_sampling"]["feasible_integer_allocations_enumerated"],
        "elapsed_seconds":result["elapsed_seconds"]},indent=2))


if __name__=="__main__":
    main()
