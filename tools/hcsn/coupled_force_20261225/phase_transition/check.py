"""Reset-dependent deterministic threshold and positive-noise flux checks."""
import hashlib
import json
from pathlib import Path
from time import perf_counter
import numpy as np
from scipy.integrate import quad, solve_ivp
from scipy.optimize import brentq
from derivatives import ForceShape
from rate import ContinuousRate


def period(shape, current, reset, minimum):
    minimum_in_path=float(shape.g(min(reset,minimum)))
    if not current < minimum_in_path:
        raise ValueError("deterministic reset path does not reach zero")
    answer=quad(lambda x:1/float(shape.g(x)-current),0,reset,
        points=[minimum] if minimum<reset else None,epsabs=1e-9,epsrel=3e-11,
        limit=1000,full_output=True)
    value,error,details=answer[:3]
    return dict(period=value,rate=1/value,quadrature_error_estimate=error,
                evaluations=details["neval"],message=answer[3] if len(answer)>3 else "converged")


def ode_check(shape,current,reset,duration):
    # Constant continuation below zero only allows an event locator to cross the surface.
    # The trajectory is terminated at the first zero, before the extension is used physically.
    def rhs(t,y):
        return [current-float(shape.g(np.clip(y[0],0,shape.top)))]
    def crossing(t,y):
        return y[0]
    crossing.terminal=True
    crossing.direction=-1
    solution=solve_ivp(rhs,(0,duration),[reset],events=crossing,rtol=1e-10,atol=1e-12,
                       max_step=duration/200)
    if not solution.success:
        raise ArithmeticError("independent deterministic trajectory failed")
    return dict(hit_time=float(solution.t_events[0][0]) if len(solution.t_events[0]) else None,
                final_position=float(solution.y[0,-1]),evaluations=solution.nfev)


def run():
    here=Path(__file__).resolve().parent
    output=here/"CHECKS.json"
    if output.exists():
        raise FileExistsError("fresh deterministic phase evidence required")
    started=perf_counter()
    protocol=json.loads((here/"PROTOCOL.json").read_text())
    bound=json.loads((here/"CONVEXITY.json").read_text())
    assert bound["status"]=="passed" and float(bound["global_curvature_lower"])>0
    shape=ForceShape(top=protocol["top"],kappa=protocol["kappa"],rho=protocol["rho"])
    minimum=brentq(lambda x:float(shape.slope(x)),0,shape.top,xtol=1e-14)
    assert abs(minimum-np.mean([float(x) for x in bound["minimum_location"]]))<2e-13
    threshold=float(shape.g(minimum))
    coefficient=float(shape.curvature(minimum))/2
    nominal,alternative=protocol["nominal_reset"],protocol["alternative_reset"]
    assert nominal<minimum<alternative
    endpoint=float(shape.g(nominal))
    endpoint_slope=-float(shape.slope(nominal))
    assert endpoint>threshold and endpoint_slope>0
    folded=[];half=[];endpoints=[]
    for epsilon in protocol["deltas"]:
        row=period(shape,threshold-epsilon,alternative,minimum)
        row.update(epsilon=epsilon,scaled_period=row["period"]*np.sqrt(coefficient*epsilon)/np.pi)
        folded.append(row)
        row=period(shape,threshold-epsilon,minimum,minimum)
        row.update(epsilon=epsilon,scaled_period=2*row["period"]*np.sqrt(coefficient*epsilon)/np.pi)
        half.append(row)
        row=period(shape,endpoint-epsilon,nominal,minimum)
        row.update(epsilon=epsilon,scaled_log_period=row["period"]*endpoint_slope/np.log(1/epsilon))
        endpoints.append(row)
    endpoint_increments=[]
    for before,after in zip(endpoints,endpoints[1:]):
        normalized=(after["period"]-before["period"])*endpoint_slope/np.log(before["epsilon"]/after["epsilon"])
        endpoint_increments.append(dict(epsilon=after["epsilon"],normalized_increment=normalized))
    assert abs(folded[-1]["scaled_period"]-1)<.005
    assert abs(half[-1]["scaled_period"]-1)<.005
    assert abs(endpoint_increments[-1]["normalized_increment"]-1)<.001
    # The nominal reset remains below the bottleneck even exactly at the fold.
    nominal_at_fold=period(shape,threshold,nominal,minimum)
    assert np.isfinite(nominal_at_fold["period"])
    trajectories=[]
    for reset,limit in [(nominal,endpoint),(alternative,threshold)]:
        for epsilon in [.01,.0001]:
            analytic=period(shape,limit-epsilon,reset,minimum)
            trajectory=ode_check(shape,limit-epsilon,reset,analytic["period"]*1.05)
            relative=abs(trajectory["hit_time"]/analytic["period"]-1)
            assert relative<3e-7
            trajectories.append(dict(reset=reset,current=limit-epsilon,analytic=analytic,
                                     trajectory=trajectory,relative_time_error=relative))
        current=limit+.01
        stable=brentq(lambda x:float(shape.g(x))-current,minimum,shape.top)
        trajectory=ode_check(shape,current,reset,200.)
        assert trajectory["hit_time"] is None and abs(trajectory["final_position"]-stable)<2e-8
        trajectories.append(dict(reset=reset,current=current,stable_equilibrium=stable,trajectory=trajectory))
    noise=[]
    currents=[threshold-.01,threshold,endpoint,endpoint+.01,.52]
    for reset in [nominal,alternative]:
        for sigma in protocol["noise_levels"]:
            low=ContinuousRate(top=shape.top,reset=reset,sigma=sigma,order=96)
            high=ContinuousRate(top=shape.top,reset=reset,sigma=sigma,order=192)
            for current in currents:
                theta=np.array([current,shape.kappa,shape.rho])
                a,b=low.evaluate(theta),high.evaluate(theta)
                difference=abs(a["rate"]/b["rate"]-1)
                assert b["rate"]>0 and difference<2e-8
                noise.append(dict(reset=reset,sigma=sigma,current=current,rate=b["rate"],
                                  relative_quadrature_difference=difference))
    report=dict(schema="hepta.hcsn.reset-dependent-phase.results.v1",status="passed",seconds=perf_counter()-started,
        protocol=protocol,minimum_location=minimum,fold_input=threshold,fold_coefficient=coefficient,
        nominal_reset=nominal,nominal_input_threshold=endpoint,nominal_endpoint_slope=endpoint_slope,
        alternative_reset=alternative,nominal_at_fold=nominal_at_fold,
        alternative_fold_asymptotic=folded,half_fold_asymptotic=half,
        nominal_endpoint_asymptotic=endpoints,nominal_endpoint_increments=endpoint_increments,
        deterministic_trajectories=trajectories,positive_noise=noise,
        source_sha256={name:hashlib.sha256((here/name).read_bytes()).hexdigest()
            for name in ["check.py","derivatives.py","PROTOCOL.json","CONVEXITY.json"]},
        dependency_sha256={name:hashlib.sha256((here.parent/"continuous_rate"/name).read_bytes()).hexdigest()
            for name in ["fields.py","rate.py"]})
    output.write_text(json.dumps(report,indent=2,sort_keys=True,allow_nan=False)+"\n")
    print(json.dumps({k:v for k,v in report.items() if k not in ["protocol","source_sha256","dependency_sha256","positive_noise","deterministic_trajectories"]},indent=2))


if __name__=="__main__":
    run()
