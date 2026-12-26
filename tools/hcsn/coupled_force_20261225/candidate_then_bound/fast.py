"""Fast constrained candidate plus one-pass residual-dual qualification."""
from pathlib import Path
import sys
import numpy as np
from scipy.optimize import minimize,brentq
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"rate_floor_edit"))
from problem import Problem,Tracker,BudgetStop
from interval_bound import evaluate as interval_evaluate
from dual import outward_gap


def solve_fast(problem,*,tolerance=1e-8,max_calls=1000,max_seconds=30.):
    tracker=Tracker(problem,max_calls=max_calls,max_seconds=max_seconds)
    result=dict(status="unfinished",qualified=False,parameters=None)
    cache={}
    def measure(x):
        if "x" not in cache or not np.array_equal(cache["x"],x):
            value=tracker.evaluate(x,"slsqp_constraint")
            cache.update(x=np.asarray(x).copy(),constraint=problem.constraint(value))
        return cache["constraint"]
    def qualify(x,multiplier):
        audit=tracker.interval(interval_evaluate,problem,x,multiplier=multiplier)
        lower=max(0.,audit["residual_adjusted_lower"])
        upper=audit["quadratic"][1]
        gap=outward_gap(upper,lower)
        return dict(parameters=x.tolist(),quadratic=problem.quadratic(x)[0],
            interval=audit,lower_bound=lower,upper_bound=upper,gap=gap,
            qualified=bool(audit["feasible"] and gap<=tolerance),multiplier=multiplier)
    try:
        corner=tracker.evaluate(problem.corner,"maximum_rate_corner")
        problem.initialize(corner)
        tracker.consider(problem.corner,corner)
        cmax,gmax=problem.constraint(corner)
        if problem.target["kind"]=="log_rate" and cmax>0:
            audit=tracker.interval(interval_evaluate,problem,problem.corner)
            if not audit["strictly_infeasible"]:
                raise ArithmeticError("maximum-rate infeasibility is unresolved")
            result.update(status="infeasible",qualified=True,maximum_corner_interval=audit)
            return {**result,**tracker.audit()}
        initial=tracker.evaluate(problem.base,"initial_state")
        cbase,_=problem.constraint(initial)
        if cbase<=0 and problem.target["kind"]!="maximum_corner":
            audit=tracker.interval(interval_evaluate,problem,problem.base,multiplier=0.)
            if audit["feasible"]:
                result.update(status="already_feasible",qualified=True,parameters=problem.base.tolist(),
                    quadratic=0.,lower_bound=0.,upper_bound=0.,gap=0.,interval=audit)
                return {**result,**tracker.audit()}
        if problem.target["kind"]=="maximum_corner" or abs(cmax)<=1e-8:
            _,gq=problem.quadratic(problem.corner)
            multiplier=float(2*max(abs(gq)/abs(gmax))+1)
            result.update(qualify(problem.corner,multiplier))
            if result["qualified"]:
                result["status"]="maximum_corner" if problem.target["kind"]=="maximum_corner" else "qualified_near_corner"
                return {**result,**tracker.audit()}
        answer=minimize(problem.quadratic,problem.corner,jac=True,method="SLSQP",
            bounds=list(zip(problem.lower,problem.upper)),constraints=[dict(type="ineq",
                fun=lambda x:-measure(x)[0],jac=lambda x:-measure(x)[1])],
            options=dict(maxiter=200,ftol=1e-12))
        x=np.asarray(answer.x).copy()
        raw=x.copy()
        # This changes the proposed point itself; it does not silently change its normal cone.
        x=np.where(abs(x-problem.lower)<=1e-12,problem.lower,x)
        x=np.where(abs(x-problem.upper)<=1e-12,problem.upper,x)
        snapped=x.copy()
        c,_=measure(x)
        margin=min(1e-10,-cmax/4)
        if margin<=0:
            raise ArithmeticError("strict feasible margin is unavailable")
        repair=0.
        if c>-margin:
            before=x.copy()
            repair=brentq(lambda amount:measure((1-amount)*before+amount*problem.corner)[0]+margin,
                           0.,1.,xtol=1e-14)
            x=(1-repair)*before+repair*problem.corner
        c,gc=measure(x)
        _,gq=problem.quadratic(x)
        free=(x>problem.lower)&(x<problem.upper)
        if np.any(free):
            multiplier=float(max(0.,-np.dot(gc[free],gq[free])/np.dot(gc[free],gc[free])))
        else:
            multiplier=float(2*max(abs(gq)/abs(gc))+1)
        result.update(solver_success=bool(answer.success),solver_message=str(answer.message),
            solver_iterations=int(answer.nit),raw_parameters=raw.tolist(),
            snapped_coordinates=int(np.count_nonzero(raw!=snapped)),
            repair_amount=float(repair),free_coordinates=np.flatnonzero(free).tolist(),
            parameters=x.tolist(),quadratic=problem.quadratic(x)[0])
        result.update(qualify(x,multiplier))
        result["status"]="qualified" if result["qualified"] else "unqualified"
    except BudgetStop as error:
        result.update(status=str(error),qualified=False)
    except Exception as error:
        result.update(status="failed",qualified=False,failure=dict(type=type(error).__name__,message=str(error)))
    if result.get("parameters") is None and tracker.best is not None:
        result["parameters"]=tracker.best["parameters"].tolist()
        result["quadratic"]=tracker.best["quadratic"]
    return {**result,**tracker.audit()}
