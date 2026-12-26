"""One bounded SLSQP oracle. Exact acceptance lives in projection_exact.py.

This is numerical constrained optimization with analytic quadratic/linear
derivatives. It does not call a neural model or backpropagate a model loss.
"""
import time


def need(ok, message):
    if not ok:
        raise ValueError(message)


def solve_once(np, minimize, numerical, limits, counts, checkpoint, capture):
    need(limits == dict(maxiter=128, ftol_hex="0x1.0000000000000p-40",
                        objective_calls=2048, objective_gradient_calls=256,
                        constraint_calls=2050, constraint_jacobian_calls=256,
                        callback_calls=128), "fixed unique numerical method and bounds")
    m = len(numerical["numerical_row_ordinals"])
    need(1 <= m <= 4133, "fixed nonconstant numerical row extent")
    dtype = np.dtype("<f8")
    matrix = np.frombuffer(numerical["matrix"],dtype=dtype).reshape(m,147)
    rhs = np.frombuffer(numerical["rhs"],dtype=dtype)
    target = np.frombuffer(numerical["displacement"],dtype=dtype)
    need(rhs.shape == (m,) and target.shape == (147,)
         and np.isfinite(matrix).all() and np.isfinite(rhs).all()
         and np.isfinite(target).all() and (rhs <= 0).all(),
         "complete finite numerical problem with feasible initial displacement")
    for value in (matrix,rhs,target):
        need(not value.flags.writeable, "numerical input bytes remain immutable")
    counters = {name:0 for name in ("objective_calls","objective_gradient_calls",
                "constraint_calls","constraint_jacobian_calls","callback_calls")}
    counts["numerical_oracle_observed_calls"] = counters
    trajectory = []

    def charge(name, x):
        checkpoint("solver")
        counters[name] += 1
        need(counters[name] <= limits[name], "fixed numerical callback budget: "+name)
        need(x.shape == (147,) and np.isfinite(x).all(), "finite Q147 numerical iterate")

    def objective(x):
        charge("objective_calls",x)
        delta = x-target
        counts["objective_dot_calls"] += 1
        value = .5*float(np.dot(delta,delta))
        need(np.isfinite(value), "finite numerical objective")
        return value

    def gradient(x):
        charge("objective_gradient_calls",x)
        return x-target

    def constraint(x):
        charge("constraint_calls",x)
        counts["constraint_matvec_calls"] += 1
        value = matrix@x-rhs
        need(np.isfinite(value).all(), "finite numerical constraint return")
        return value

    def jacobian(x):
        charge("constraint_jacobian_calls",x)
        return matrix

    def callback(x):
        charge("callback_calls",x)
        trajectory.append(x.astype(dtype,copy=False).tobytes(order="C"))

    checkpoint("solver")
    need(counts["solver_calls"] == 0, "one numerical QP invocation only")
    counts["solver_calls"] += 1
    started_cpu, started_wall = time.process_time(), time.monotonic()
    result = minimize(objective, np.zeros(147,dtype=dtype), method="SLSQP",
        jac=gradient, constraints=({"type":"ineq","fun":constraint,"jac":jacobian},),
        callback=callback, options=dict(maxiter=limits["maxiter"],
            ftol=float.fromhex(limits["ftol_hex"]),disp=False))
    elapsed_cpu, elapsed_wall = time.process_time()-started_cpu, time.monotonic()-started_wall
    counts["solver_returned"] += 1
    need(isinstance(result.x,np.ndarray) and result.x.shape == (147,),
         "one original returned numerical displacement")
    need(hasattr(result,"multipliers") and isinstance(result.multipliers,np.ndarray)
         and result.multipliers.shape == (m,),
         "actual SciPy SLSQP multipliers mapped to the single inequality dictionary")
    displacement = result.x.astype(dtype,copy=False).tobytes(order="C")
    multipliers = result.multipliers.astype(dtype,copy=False).tobytes(order="C")
    capture("SOLVER_DISPLACEMENT147.f64le",displacement)
    capture("SOLVER_MULTIPLIERS.f64le",multipliers)
    capture("SOLVER_MAJOR_ITERATES.f64le",b"".join(trajectory))
    report = dict(method="SLSQP",numerical_optimization=True,model_backpropagation=False,
        numerical_constraints=m, original_constraints=4133,variable_dimension=147,
        initial_point="exact zero displacement from original E6 Q147",
        target="RN64(original_Q-original_E6_Q); exact objective independently checked",
        result_success=bool(result.success),status=int(result.status),
        message=str(result.message)[:1024],nit=int(result.nit),nfev=int(result.nfev),
        njev=int(result.njev),major_iterates_retained=len(trajectory),
        CPU_seconds=elapsed_cpu,wall_seconds=elapsed_wall,
        observed_calls=dict(counters),exact_feasibility_or_optimality_claim=False,
        no_bound_multipliers_or_new_style_constraint_conversion=True)
    capture("SOLVER_REPORT.json",report)
    checkpoint("exact")
    need(np.isfinite(result.x).all() and np.isfinite(result.multipliers).all(),
         "nonfinite solver return is not a candidate")
    need(0 <= report["nit"] <= limits["maxiter"], "returned iteration bound")
    return displacement,multipliers,report
