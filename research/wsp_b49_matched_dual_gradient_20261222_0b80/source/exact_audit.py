"""Exact stored-point audit only; no solver or model invocation."""
from fractions import Fraction as F
import math,struct
from bounded_io import need
from body_geometry import exact_beta,check


def audit(system,parent,candidate,multiplier_bytes,guard,work,budget):
    need(type(multiplier_bytes) is bytes and len(multiplier_bytes)==1977*8,'terminal dual extent')
    words=struct.unpack('<1977d',multiplier_bytes)
    need(all(math.isfinite(x) and x>=0 for x in words),'finite nonnegative dual words')
    multipliers=[work.value(F.from_float(x)) for x in words]
    beta0=exact_beta(parent,work);beta=exact_beta(candidate,work)
    geometry=check(parent,candidate,work)
    rows,features=system['inequalities'],system['features']
    need(len(rows)==1977 and len(features)==1236 and type(guard) is F and guard>0,'complete audit axis')
    original_bad=[];guard_bad=[];first_original=first_guard=None;minimum=None
    u=[F(0)]*49;lambda_b=F(0)
    for i,row in enumerate(rows):
        budget();phi=features[row['feature']];sign=row['sign'];rhs=row['bound']
        need(len(phi)==49 and sign in (-1,1) and type(rhs) is F,'original exact row')
        lhs=F(0);lam=multipliers[i]
        for j,value in enumerate(phi):
            a=value if sign==1 else -value
            lhs=work.add(lhs,work.mul(a,beta[j]))
            u[j]=work.add(u[j],work.mul(a,lam))
        slack=work.sub(lhs,rhs);minimum=slack if minimum is None else min(minimum,slack)
        if slack<0:
            original_bad.append(i)
            if first_original is None:first_original=dict(row=i,feature=row['feature'],slack=str(slack))
        guarded_slack=work.sub(slack,guard)
        if guarded_slack<0:
            guard_bad.append(i)
            if first_guard is None:first_guard=dict(row=i,feature=row['feature'],slack=str(guarded_slack))
        lambda_b=work.add(lambda_b,work.mul(lam,rhs))
    lambda_sum=work.sum(multipliers)
    u2=work.sum(work.mul(x,x) for x in u)
    p_u=work.sum(work.mul(x,y) for x,y in zip(beta0,u))
    dual=work.sub(work.sub(lambda_b,p_u),work.mul(F(1,2),u2))
    guarded_dual=work.add(dual,work.mul(guard,lambda_sum))
    objective=work.mul(F(1,2),work.value(F(geometry['actual_squared_edit_norm'])))
    gap=work.sub(objective,dual);guard_gap=work.sub(objective,guarded_dual)
    original_feasible=not original_bad;guard_feasible=not guard_bad
    consistent=not ((original_feasible and gap<0) or (guard_feasible and guard_gap<0))
    # Caller persists the whole record before rejecting an impossible negative gap.
    return dict(complete=True,rows_checked=1977,geometry=geometry,
        original_row_failures=len(original_bad),original_failed_indices=original_bad,
        first_original_failure=first_original,minimum_original_slack=str(minimum),
        guard_row_failures=len(guard_bad),guard_failed_indices=guard_bad,
        first_guard_failure=first_guard,guard=str(guard),
        original_exact_rows_pass=original_feasible,guard_exact_rows_pass=guard_feasible,
        finite_nonnegative_dual=True,original_objective=str(objective),
        original_dual_lower_bound=str(dual),guarded_dual_lower_bound=str(guarded_dual),
        primal_minus_original_dual=str(gap),primal_minus_guarded_dual=str(guard_gap),
        original_optimality_gap_valid=original_feasible and geometry['actual_word_gate'] and consistent,
        guarded_optimality_gap_valid=guard_feasible and geometry['actual_word_gate'] and consistent,
        arithmetic_consistent=consistent,actual_producer_eligible=geometry['actual_word_gate'],
        actual_action_acceptance_not_inferred=True,exact_infeasibility_proved=False,
        no_repair_or_rescaling=True,new_solver=0,new_encoder=0,new_BFS=0,new_DP=0,new_PMF=0)
