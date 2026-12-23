"""Fixed coordinate and shared-initial-state finite differences, no optimizer."""
import math
import numpy as np
from qualification_records import ABS_FD, REL_FD, STEPS, save_tree


def valuation(trace):
    return math.fsum(float(p)*float(r) for p, r in zip(trace.probability, trace.returns))


def pair(record, name, analytic, h, perturb, restore, restored, forward, *, kind, **details):
    values, works, error = [], [], None
    try:
        for sign in (1, -1):
            record.clock()
            perturb(sign)
            trace = forward()
            values.append(valuation(trace))
            works.append(dict(trace.work))
    except BaseException as exc:
        error = exc
    finally:
        restore()
    unchanged = bool(restored())
    if error is not None:
        record.emit(dict(name=name, kind=kind, h=h, endpoint_values=values,
                         endpoint_work=works, restored=unchanged,
                         failed_type=type(error).__name__, passed=False, **details))
        raise error
    record.require(name+".restore", unchanged)
    difference = (values[0]-values[1])/(2*h)
    record.stats[kind+"_comparisons"] += 1
    record.near(name, difference, analytic, atol=ABS_FD, rtol=REL_FD,
                kind=kind, h=h, analytic=float(analytic), finite_difference=difference,
                endpoint_values=values, endpoint_work=works, restored=True, **details)


def parameter_bytes(parameters):
    return {name: (array.dtype.str, array.shape, array.tobytes())
            for name, array in parameters.items()}


def state_bytes(states):
    return tuple((np.float64(s.boundary).tobytes(), s.active.tobytes(), s.refractory.tobytes())
                 for s in states)


def check_coordinates(model, parameters, x, u0, reverse, record, case):
    baseline = parameter_bytes(parameters)
    x_before, u_box = x.tobytes(), [float(u0)]
    items = []
    for key in sorted(parameters):
        for index in np.ndindex(parameters[key].shape):
            items.append((key, index, parameters[key], float(reverse["parameters"][key][index])))
    for index in range(5):
        items.append(("encoded_input", (index,), x, float(reverse["encoded_input"][index])))
    record.require(f"case{case}.136_array_coordinates", len(items) == 136)
    for h in STEPS:
        for key, index, array, analytic in items:
            original, raw = array[index].copy(), array.tobytes()
            def perturb(sign):
                array[index] = original+sign*h
            def restore():
                array[index] = original
            pair(record, f"case{case}.{h}.{key}{index}", analytic, h, perturb, restore,
                 lambda: array.tobytes() == raw,
                 lambda: record.forward(model, parameters, x, u_box[0]),
                 kind="coordinate", parameter=key, index=list(index))
        def perturb_u(sign):
            u_box[0] = u0+sign*h
        def restore_u():
            u_box[0] = float(u0)
        pair(record, f"case{case}.{h}.u0", reverse["initial_preference"], h,
             perturb_u, restore_u, lambda: np.float64(u_box[0]).tobytes() == np.float64(u0).tobytes(),
             lambda: record.forward(model, parameters, x, u_box[0]), kind="coordinate", parameter="u0")
    record.require(f"case{case}.all_parameters_restored", parameter_bytes(parameters) == baseline)
    record.require(f"case{case}.input_restored", x.tobytes() == x_before)


def check_shared_state(model, parameters, x, u0, reverse, record, case):
    original = model.initial
    baseline = state_bytes(original)
    directions = []
    for index, state in enumerate(original):
        directions.append((index, "boundary", np.array([1.0])))
        for field in ("active", "refractory"):
            direction = np.array(getattr(state, field), copy=True)
            norm = float(np.linalg.norm(direction))
            record.require(f"case{case}.cell{index}.{field}.positive_support", norm > 0)
            directions.append((index, field, direction/norm))
    record.require(f"case{case}.nine_state_directions", len(directions) == 9)
    save_tree(record.output, f"directions_{case}", directions)
    for h in STEPS:
        for index, field, direction in directions:
            state, cotangent = original[index], reverse["initial_state"][index]
            analytic = (float(cotangent.boundary) if field == "boundary"
                        else float(getattr(cotangent, field)@direction))
            def perturb(sign):
                boundary = state.boundary+sign*h if field == "boundary" else state.boundary
                active = state.active+sign*h*direction if field == "active" else state.active
                refractory = state.refractory+sign*h*direction if field == "refractory" else state.refractory
                replacement = model.body.cells[index].state(boundary, active, refractory)
                model.initial = tuple(replacement if j == index else s for j, s in enumerate(original))
            def restore():
                model.initial = original
            pair(record, f"case{case}.{h}.cell{index}.{field}", analytic, h,
                 perturb, restore, lambda: model.initial is original and state_bytes(original) == baseline,
                 lambda: record.forward(model, parameters, x, u0), kind="state_direction",
                 cell=index, field=field, direction=direction.tolist())
    record.require(f"case{case}.shared_state_restored", model.initial is original and state_bytes(original) == baseline)
