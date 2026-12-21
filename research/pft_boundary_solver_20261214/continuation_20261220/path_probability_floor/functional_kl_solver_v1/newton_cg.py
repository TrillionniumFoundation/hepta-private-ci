"""Generic bounded residual-merit Newton/PCG for a supplied complete Hessian.

The PCG primitive is inherited unchanged; no target-only Hessian is imported.
"""
import math
import numpy as np


def _matrix(value, name):
    raw = np.asarray(value)
    if raw.ndim != 2 or raw.dtype.kind not in 'fiu':
        raise ValueError(name+': finite real matrix required')
    out = np.asarray(raw, dtype=np.float64)
    if not np.isfinite(out).all():
        raise ValueError(name+': finite real matrix required')
    return out


def pcg_direction(gradient, diagonal, apply_hessian, *, relative_residual, max_iterations):
    """Zero-start PCG; actual unpreconditioned residual and merit slope admit d."""
    g, m = _matrix(gradient, 'gradient'), _matrix(diagonal, 'diagonal')
    if m.shape != g.shape or np.any(m <= 0):
        raise ValueError('positive diagonal with gradient shape required')
    if (not np.isfinite(relative_residual) or not 0 < relative_residual < 1
            or isinstance(max_iterations, (bool, np.bool_))
            or not isinstance(max_iterations, (int, np.integer)) or max_iterations < 1):
        raise ValueError('invalid PCG controls')
    norm_g = float(np.linalg.norm(g))
    if not np.isfinite(norm_g) or norm_g == 0:
        raise ValueError('finite nonzero gradient required for PCG')
    result = {'iterations': 0, 'completed_iterations': 0, 'accepted': False,
              'forcing_eta': float(relative_residual), 'iterations_count_attempted_steps': True,
              'recursive_residual_is_not_the_admission_gate': True, 'phase': 'initialization'}
    try:
        d, residual = np.zeros_like(g), -g.copy()
        z = residual/m
        direction = z.copy()
        rz = float(np.sum(residual*z))
        if not np.isfinite(rz) or rz <= 0:
            result['status'] = 'nonpositive_initial_preconditioned_product'
            return None, None, result
        for iteration in range(min(int(max_iterations), g.size)):
            result['iterations'] = iteration+1
            result['phase'] = 'CG_direction_HVP'
            hp = apply_hessian(direction)
            curvature = float(np.sum(direction*hp))
            if not np.isfinite(curvature) or curvature <= 0:
                result['status'] = 'nonpositive_or_nonfinite_curvature'
                return None, None, result
            alpha = rz/curvature
            d = d+alpha*direction
            residual = residual-alpha*hp
            if not np.isfinite(d).all() or not np.isfinite(residual).all():
                raise FloatingPointError('nonfinite PCG state')
            result['completed_iterations'] = iteration+1
            # The recursive norm is only a stopping hint.
            if np.linalg.norm(residual) <= relative_residual*norm_g:
                break
            z = residual/m
            next_rz = float(np.sum(residual*z))
            if not np.isfinite(next_rz) or next_rz <= 0:
                result['status'] = 'nonpositive_or_nonfinite_PCG_residual_product'
                return None, None, result
            direction = z+(next_rz/rz)*direction
            rz = next_rz
        result['phase'] = 'actual_residual_HVP'
        hd = apply_hessian(d)
        actual_residual = float(np.linalg.norm(hd+g))
        relative_actual = actual_residual/norm_g
        slope_ratio = float(np.sum((g/norm_g)*(hd/norm_g)))
        accepted = (np.isfinite(relative_actual) and np.isfinite(slope_ratio)
                    and relative_actual <= relative_residual and slope_ratio < 0.)
        result.update(accepted=bool(accepted), actual_unpreconditioned_residual=actual_residual,
                      actual_relative_residual=relative_actual, merit_slope_over_gradient_norm_squared=slope_ratio,
                      status='accepted' if accepted else 'actual_residual_or_merit_descent_rejected')
        return (d if accepted else None), (hd if accepted else None), result
    except (FloatingPointError, OverflowError, np.linalg.LinAlgError) as error:
        result.update(status='PCG_numerical_rejection', error=repr(error))
        return None, None, result


def refine_inner(coordinates, evaluate, make_hessian, *, gradient_rtol=1e-10,
                 max_steps=12, max_cg_iterations=256, max_backtracks=24,
                 armijo=1e-4):
    """Use the supplied complete objective/gradient and Hessian at every step.

    evaluate(point) returns objective, gradient and any Hessian state.
    make_hessian(state) returns (apply_hessian, exact_Jacobi_diagonal).
    No unaccepted trial replaces the last residual-merit-admitted point.
    """
    value = _matrix(coordinates, "coordinates").copy()
    if (not np.isfinite(gradient_rtol) or gradient_rtol <= 0
            or not np.isfinite(armijo) or not 0 < armijo < .5):
        raise ValueError("invalid refinement scalar controls")
    for name, option, minimum in (("max_steps",max_steps,0),
                                  ("max_cg_iterations",max_cg_iterations,1),
                                  ("max_backtracks",max_backtracks,1)):
        if (isinstance(option,(bool,np.bool_))
                or not isinstance(option,(int,np.integer)) or option < minimum):
            raise ValueError("invalid refinement control: "+name)
    counts = {"evaluations":0,"hvp_evaluations":0,"jacobi_builds":0,
              "cg_iterations":0,"steps_attempted":0,"steps_accepted":0,
              "backtracking_evaluations":0}
    report = {"schema":"pft.generic-joint-newton-cg.v1","converged":False,
              "counts":counts,"steps":[],"ordinary_F64_diagnostics_only":True,
              "maximum_hvp_evaluations":int(max_steps)*(min(int(max_cg_iterations),value.size)+1),
              "maximum_evaluations":1+int(max_steps)*int(max_backtracks),
              "forcing_rule":"min(0.25, sqrt(||g||/max(1,||coordinates||)))",
              "merit":"squared Euclidean norm of the complete inner gradient",
              "no_probability_buffer":True}
    state = None

    def checked_evaluate(point):
        counts["evaluations"] += 1
        result = evaluate(point)
        gradient = _matrix(result["gradient"],"inner_gradient")
        if gradient.shape != value.shape:
            raise ValueError("inner gradient dimensions differ")
        norm = float(np.linalg.norm(gradient))
        if not np.isfinite(result["objective"]) or not np.isfinite(norm):
            raise FloatingPointError("nonfinite inner objective or gradient norm")
        return result,norm

    try:
        state,norm_g = checked_evaluate(value)
        report.update(initial_gradient_norm=norm_g,initial_objective=state["objective"])
        for step in range(int(max_steps)):
            target = gradient_rtol*max(1.,float(np.linalg.norm(value)))
            if norm_g <= target:
                report.update(converged=True,status="gradient_target_met")
                break
            counts["steps_attempted"] += 1
            item = {"step":step+1,"accepted":False,"gradient_norm_before":norm_g,
                    "gradient_target":target,"objective_before":state["objective"]}
            report["steps"].append(item)
            raw_hessian,diagonal = make_hessian(state)
            counts["jacobi_builds"] += 1

            def apply_hessian(direction):
                counts["hvp_evaluations"] += 1
                return raw_hessian(direction)

            eta = min(.25,math.sqrt(norm_g/max(1.,float(np.linalg.norm(value)))))
            direction,_,cg = pcg_direction(state["gradient"],diagonal,apply_hessian,
                                            relative_residual=eta,max_iterations=max_cg_iterations)
            counts["cg_iterations"] += cg["iterations"]
            item["pcg"] = cg
            if direction is None:
                report["status"] = "PCG_direction_rejected"
                break
            item["line_search"] = []
            admitted = False
            for backtrack in range(int(max_backtracks)):
                step_length = math.ldexp(1.,-backtrack)
                trial = value+step_length*direction
                if np.array_equal(trial,value):
                    item["line_search"].append({"step_length":step_length,"coordinates_changed":False})
                    break
                counts["backtracking_evaluations"] += 1
                trial_state,trial_norm = checked_evaluate(trial)
                ratio = trial_norm/norm_g
                right = 1+2*armijo*step_length*cg["merit_slope_over_gradient_norm_squared"]
                passed = bool(np.isfinite(ratio) and right >= 0 and ratio*ratio <= right)
                item["line_search"].append({"step_length":step_length,"objective":trial_state["objective"],
                    "gradient_norm":trial_norm,"squared_gradient_norm_ratio":ratio*ratio,
                    "armijo_right_ratio":right,"accepted":passed})
                if passed:
                    value,state,norm_g = trial,trial_state,trial_norm
                    admitted = True
                    counts["steps_accepted"] += 1
                    item["accepted"] = True
                    break
            if not admitted:
                report["status"] = "bounded_residual_merit_line_search_rejected"
                break
        target = gradient_rtol*max(1.,float(np.linalg.norm(value)))
        if norm_g <= target:
            report.update(converged=True,status="gradient_target_met")
        elif "status" not in report:
            report["status"] = "bounded_newton_step_limit"
        report.update(final_gradient_norm=norm_g,final_gradient_target=target,
                      final_objective=state["objective"])
    except (FloatingPointError,OverflowError,np.linalg.LinAlgError) as error:
        report.update(status="numerical_refinement_rejection",error=repr(error),converged=False)
        if state is not None:
            report.update(final_objective=state["objective"],
                          final_gradient_norm=float(np.linalg.norm(state["gradient"])))
    return value,state,report
