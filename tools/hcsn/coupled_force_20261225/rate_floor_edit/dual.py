"""Scalar-dual box projection with residual-adjusted, outward-interval final bounds."""
import numpy as np
from scipy.optimize import minimize
from problem import Tracker, BudgetStop
from interval_bound import evaluate as interval_evaluate


def outward_gap(upper,lower):
    if upper<lower:
        raise ArithmeticError("outward primal and residual-dual bounds are inconsistent")
    return 0. if upper==lower else float(np.nextafter(upper-lower,np.inf))


def solve(problem,*,tolerance=1e-8,max_calls=1000,max_seconds=30.,max_outer=64):
    tracker=Tracker(problem,max_calls=max_calls,max_seconds=max_seconds)
    records=[]
    best_dual=None
    result=dict(status="unfinished",parameters=None,qualified=False)

    def inner(multiplier,initial):
        cache={}
        def objective(x):
            rate=tracker.evaluate(x,"dual_inner")
            c,gc=problem.constraint(rate)
            q,gq=problem.quadratic(x)
            cache.update(x=np.asarray(x).copy(),constraint=c,quadratic=q,
                         gradient=gq+multiplier*gc)
            return q+multiplier*c,gq+multiplier*gc
        answer=minimize(objective,initial,jac=True,method="L-BFGS-B",
            bounds=list(zip(problem.lower,problem.upper)),
            options={"maxiter":80,"ftol":1e-15,"gtol":1e-10,"maxls":30})
        point=np.asarray(answer.x)
        if np.any(point<problem.lower) or np.any(point>problem.upper) or not np.isfinite(point).all():
            raise ArithmeticError("inner solver returned an invalid box point")
        if "x" not in cache or not np.array_equal(cache["x"],point):
            objective(point)
        residual=problem.residual(point,cache["gradient"])
        adjustment=float(np.dot(residual,residual)/(2*problem.strong_convexity))
        lower=cache["quadratic"]+multiplier*cache["constraint"]-adjustment
        record=dict(multiplier=multiplier,parameters=point.tolist(),constraint=cache["constraint"],
            quadratic=cache["quadratic"],residual_adjustment=adjustment,
            provisional_residual_lower=lower,solver_success=bool(answer.success),
            solver_message=str(answer.message),solver_iterations=int(answer.nit))
        records.append(record)
        nonlocal best_dual
        if best_dual is None or lower>best_dual["provisional_residual_lower"]:
            best_dual=record
        return point,cache["constraint"]

    def qualify():
        if tracker.best is None or best_dual is None:
            return None
        primal=tracker.best["parameters"]
        pa=tracker.interval(interval_evaluate,problem,primal)
        da=tracker.interval(interval_evaluate,problem,np.array(best_dual["parameters"]),
                            multiplier=best_dual["multiplier"])
        lower=max(0.,da["residual_adjusted_lower"])
        upper=pa["quadratic"][1]
        gap=outward_gap(upper,lower)
        return dict(parameters=primal.tolist(),quadratic=tracker.best["quadratic"],
                    primal_interval=pa,dual_interval=da,lower_bound=lower,upper_bound=upper,gap=gap,
                    qualified=pa["feasible"] and gap<=tolerance)

    try:
        corner=tracker.evaluate(problem.corner,"maximum_rate_corner")
        problem.initialize(corner)
        tracker.consider(problem.corner,corner)
        if problem.target["kind"]=="log_rate":
            cmax,_=problem.constraint(corner)
            if cmax>0:
                audit=tracker.interval(interval_evaluate,problem,problem.corner)
                if not audit["strictly_infeasible"]:
                    raise ArithmeticError("target/max-rate comparison unresolved by interval evaluation")
                result.update(status="infeasible",qualified=True,maximum_corner_interval=audit)
                return {**result,"inner":records,**tracker.audit()}
        initial=tracker.evaluate(problem.base,"initial_state")
        cinitial,_=problem.constraint(initial)
        if cinitial<=0 and problem.target["kind"]!="maximum_corner":
            audit=tracker.interval(interval_evaluate,problem,problem.base)
            if audit["feasible"]:
                result.update(status="already_feasible",qualified=True,parameters=problem.base.tolist(),
                              quadratic=0.,lower_bound=0.,upper_bound=0.,gap=0.,primal_interval=audit)
                return {**result,"inner":records,**tracker.audit()}
        if problem.target["kind"]=="maximum_corner":
            _,gradient_q=problem.quadratic(problem.corner)
            gradient_c=-corner["gradient_log_rate"]
            multiplier=float(2*max(abs(gradient_q)/abs(gradient_c))+1)
            audit=tracker.interval(interval_evaluate,problem,problem.corner,multiplier=multiplier)
            lower=max(0.,audit["residual_adjusted_lower"])
            upper=audit["quadratic"][1]
            gap=outward_gap(upper,lower)
            if not audit["feasible"] or not 0<=gap<=tolerance:
                raise ArithmeticError("symbolic maximum corner failed direct normal-cone bounds")
            result.update(status="maximum_corner",qualified=True,parameters=problem.corner.tolist(),
                quadratic=problem.quadratic(problem.corner)[0],lower_bound=lower,upper_bound=upper,
                gap=gap,primal_interval=audit,dual_interval=audit)
            return {**result,"inner":records,**tracker.audit()}
        lo,hi=0.,1.
        warm=problem.base.copy()
        for _ in range(40):
            warm,c=inner(hi,warm)
            if c<=-1e-10:
                break
            lo,hi=hi,hi*2
        else:
            raise BudgetStop("dual_bracket_cap")
        for _ in range(max_outer):
            provisional=tracker.best["quadratic"]-max(0.,best_dual["provisional_residual_lower"])
            if provisional<=tolerance*.25:
                bounded=qualify()
                if bounded is not None:
                    result.update(bounded)
                    if bounded["qualified"]:
                        result["status"]="qualified"
                        return {**result,"inner":records,**tracker.audit()}
            multiplier=(lo+hi)/2
            warm,c=inner(multiplier,warm)
            if c>0:
                lo=multiplier
            else:
                hi=multiplier
        result["status"]="dual_outer_cap"
        bounded=qualify()
        if bounded is not None:
            result.update(bounded)
            if bounded["qualified"]:
                result["status"]="qualified"
    except BudgetStop as error:
        result.update(status=str(error),qualified=False)
    except Exception as error:
        result.update(status="failed",qualified=False,failure=dict(type=type(error).__name__,message=str(error)))
    if result.get("parameters") is None and tracker.best is not None:
        result["parameters"]=tracker.best["parameters"].tolist()
        result["quadratic"]=tracker.best["quadratic"]
    return {**result,"inner":records,**tracker.audit()}
