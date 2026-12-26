"""Eight finite exact qualifications for the unexecuted V2 proposal.
No solve, head/model prediction, saved-data access, CAL/UJI, process or I/O.
Run only under a separately approved bounded source/runtime qualification.
"""
import math
from fractions import Fraction
import pen_dynamic_joint_v2 as c

def run_checks():
    completed=[];checks=0;totals=dict(projection_calls=0,projection_returns=0,decision_calls=0)
    def need(ok,name):
        nonlocal checks
        checks+=1
        if not ok:raise AssertionError(name)
    def project(values):
        w=c.fresh_work();totals["projection_calls"]+=1
        out=c.simplex_q52(values,w);totals["projection_returns"]+=1
        need(w["simplex_attempts"]==w["simplex_returns"]==1,"one_exact_projection")
        need(sum(out)==c.Q and min(out)>=0,"mass_conservation")
        return out
    def done(name):
        completed.append(name)

    need(project([0.0]*4)==(c.Q//4,)*4,"zero_projects_to_uniform")
    done("zero_uniform")

    for cell in range(4):
        values=[float(i==cell) for i in range(4)]
        out=project(values)
        need(out==tuple(c.Q if i==cell else 0 for i in range(4)),"vertex_fixed")
        m,l,r=c.law_values(out,c.fresh_work())
        need(l==int(cell in (1,3)) and r==int(cell in (2,3)),"vertex_marginals")
        need(m==c.ATOMS[2-(cell in (1,3))-(cell in (2,3))],"vertex_moment")
    done("all_four_vertices")

    a=project([1.0,1.0,1.0,0.0]);b=project([101.0,101.0,101.0,100.0])
    need(a==b,"exact_common_shift")
    done("translation_invariance")

    need(project([0.75,0.5,-0.25,0.0])==(5*c.Q//8,3*c.Q//8,0,0),"known_two_cell_active_set")
    done("known_active_set")

    q=c.Q//3
    need(project([1.0,1.0,1.0,0.0])==(q+1,q,q,0),"largest_remainder_cell_order")
    done("thirds_quantization_tie")

    invalid=([math.nan,0.0,0.0,0.0],[math.inf,0.0,0.0,0.0],
             [float(2**65),0.0,0.0,0.0],[0.0,0.0,0.0],[0,0.0,0.0,0.0])
    for values in invalid:
        w=c.fresh_work();totals["projection_calls"]+=1
        try:
            c.simplex_q52(values,w)
        except ValueError:
            need(w["simplex_attempts"]==0 and w["simplex_returns"]==0,"invalid_before_arithmetic")
        else:
            raise AssertionError("invalid_score_accepted")
    done("invalid_shape_dtype_nonfinite_and_bound")

    for left,right,expected in [
        ((c.Q,0,0,0),(0,0,0,c.Q),0),
        ((c.Q,0,0,0),(c.Q,0,0,0),1),
        ((0,c.Q,0,0),(0,0,c.Q,0),1)]:
        w=c.fresh_work();got,_,_=c.choose(left,right,w);totals["decision_calls"]+=1
        need(got==expected and w["decision_calls"]==1,"joint_decision_or_tie")
    need([c.route(a,b) for a,b in ((0,0),(0,1),(1,0),(1,1))]==[0,1,1,2],
         "only_reachable_terminal_menu")
    done("risk_moment_tie_and_reachability")

    w=c.fresh_work();w["fraction_ops"]=c.CAPS["fraction_ops"]
    totals["projection_calls"]+=1
    try:
        c.simplex_q52([0.0]*4,w)
    except ValueError:
        need(w["simplex_attempts"]==1 and w["simplex_returns"]==0
             and w["projection_prefix"]["complete"] is False,"partial_prefix_no_success")
    else:
        raise AssertionError("fraction_budget_overrun_accepted")
    done("bounded_partial_failure")

    need(len(completed)==8 and totals==dict(projection_calls=15,projection_returns=9,decision_calls=3),
         "fixed_finite_qualification_counts")
    return dict(schema="hepta.pen-dynamic.joint-v2.pure-qualification.v1",
                passed=True,cases=completed,checks=checks,work=totals,
                fits=0,model_calls=0,head_calls=0,exp_calls=0,log_calls=0,
                actual_trained_native=None)
