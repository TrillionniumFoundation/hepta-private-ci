"""Independent SLSQP projection, with feasible repair and complete cost recording."""
import numpy as np
from scipy.optimize import minimize, brentq
from problem import Tracker,BudgetStop
from interval_bound import evaluate as interval_evaluate


def solve_oracle(problem,*,max_calls=1000,max_seconds=30.):
    tracker=Tracker(problem,max_calls=max_calls,max_seconds=max_seconds)
    result=dict(status="unfinished",parameters=None)
    cache={}
    def measure(x):
        if "x" not in cache or not np.array_equal(x,cache["x"]):
            value=tracker.evaluate(x,"slsqp_constraint")
            cache.update(x=np.asarray(x).copy(),constraint=problem.constraint(value))
        return cache["constraint"]
    try:
        corner=tracker.evaluate(problem.corner,"maximum_rate_corner")
        problem.initialize(corner)
        tracker.consider(problem.corner,corner)
        if problem.target["kind"]=="log_rate" and problem.constraint(corner)[0]>0:
            audit=tracker.interval(interval_evaluate,problem,problem.corner)
            if not audit["strictly_infeasible"]:
                raise ArithmeticError("independent infeasibility comparison unresolved")
            result.update(status="infeasible",maximum_corner_interval=audit)
        elif problem.target["kind"]=="maximum_corner":
            audit=tracker.interval(interval_evaluate,problem,problem.corner)
            result.update(status="maximum_corner",parameters=problem.corner.tolist(),
                quadratic=problem.quadratic(problem.corner)[0],primal_interval=audit)
        else:
            initial=tracker.evaluate(problem.base,"initial_state")
            if problem.constraint(initial)[0]<=0:
                audit=tracker.interval(interval_evaluate,problem,problem.base)
                if not audit["feasible"]:
                    raise ArithmeticError("independent identity feasibility unresolved")
                result.update(status="already_feasible",parameters=problem.base.tolist(),quadratic=0.,primal_interval=audit)
            else:
                answer=minimize(problem.quadratic,problem.corner,jac=True,method="SLSQP",
                    bounds=list(zip(problem.lower,problem.upper)),constraints=[dict(type="ineq",
                    fun=lambda x:-measure(x)[0],jac=lambda x:-measure(x)[1])],
                    options=dict(maxiter=200,ftol=1e-12))
                x=np.asarray(answer.x)
                c,_=measure(x)
                result.update(solver_success=bool(answer.success),solver_message=str(answer.message),
                    solver_iterations=int(answer.nit),raw_parameters=x.tolist(),raw_quadratic=problem.quadratic(x)[0],
                    raw_constraint=c,repair_amount=0.)
                if c>-1e-10:
                    original=x.copy()
                    def along(alpha):
                        return measure((1-alpha)*original+alpha*problem.corner)[0]+1e-10
                    amount=brentq(along,0.,1.,xtol=1e-14)
                    x=(1-amount)*original+amount*problem.corner
                    result["repair_amount"]=float(amount)
                audit=tracker.interval(interval_evaluate,problem,x)
                result.update(status="qualified" if answer.success and audit["feasible"] else "unqualified",
                    parameters=x.tolist(),quadratic=problem.quadratic(x)[0],primal_interval=audit)
    except BudgetStop as error:
        result["status"]=str(error)
    except Exception as error:
        result.update(status="failed",failure=dict(type=type(error).__name__,message=str(error)))
    if result["parameters"] is None and tracker.best is not None:
        result["parameters"]=tracker.best["parameters"].tolist()
        result["quadratic"]=tracker.best["quadratic"]
    return {**result,**tracker.audit()}
