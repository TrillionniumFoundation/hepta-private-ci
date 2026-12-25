"""Directional differences through the frozen actual QVI kernel."""
from fractions import Fraction
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import sys
import time
import numpy as np
from hcsn_weighted_adapter import HcsnWeightedAdapter
import physical_chain as chain

HERE = Path(__file__).resolve().parent
STEPS = (2e-5, 7e-6)
TOLERANCE = 2e-7
SEED = 41820261225


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def normalized(array):
    norm = np.linalg.norm(array)
    if norm == 0:
        raise AssertionError("a declared test direction vanished")
    return array/norm


def parameter_directions(p, rng):
    result = []
    for key, value in p.items():
        for index in range(2):
            direction = rng.normal(size=value.shape)
            if key == "driver_raw":
                direction[1].fill(0.)
            result.append((key, str(index), normalized(direction)))
    for name, span in (("initial_geometry", slice(68, 76)),
                       ("physical_gains", slice(28, 44)),
                       ("cell_coupling", slice(52, 68))):
        direction = np.zeros(76)
        direction[span] = rng.normal(size=len(direction[span]))
        result.append(("body", name, normalized(direction)))
    return result


def verify():
    started = time.perf_counter()
    manifest = json.loads((HERE/"SOURCE_MANIFEST.json").read_text())
    for name, identity in manifest["execution_files"].items():
        if hashlib.sha256((HERE/name).read_bytes()).hexdigest() != identity["sha256"]:
            raise AssertionError("frozen adapter source changed: "+name)
    closure = json.loads((HERE/"REFERENCE_CLOSURE.json").read_text())
    for name, identity in closure["qualified_reference_files"].items():
        if hashlib.sha256((HERE/"upstream"/name).read_bytes()).hexdigest() != identity["sha256"]:
            raise AssertionError("the original conditional closure differs: "+name)
    conditional_path = HERE/"upstream/hepta_conditional_target_law_20261225"
    sys.path.insert(0, str(conditional_path))
    dep = importlib.import_module("conditional_dependencies")
    terminal_api = importlib.import_module("conditional_terminal")
    law_module = importlib.import_module("target_law")
    for module in (dep, terminal_api, law_module):
        if Path(module.__file__).resolve().parent != conditional_path:
            raise AssertionError("conflicting conditional module origin")
    dep.source_identity()
    q = dep.q
    driver = load("hepta_adapter_weighted", HERE/"upstream/weighted_implicit_feedback_20261225/weighted_implicit_feedback.py")
    adapter = HcsnWeightedAdapter(q, driver)
    p, observed, mean = chain.fixture()
    law_map = chain.law_fixture(law_module)
    value, gradient, observed_bar, diagnostics = chain.evaluate(
        adapter, p, observed, mean, law_map, terminal_api, gradient=True)
    rng = np.random.default_rng(SEED)
    differences = []
    for key, name, direction in parameter_directions(p, rng):
        expected = float(np.sum(gradient[key]*direction))
        for step in STEPS:
            plus, minus = {k: v.copy() for k, v in p.items()}, {k: v.copy() for k, v in p.items()}
            plus[key] += step*direction
            minus[key] -= step*direction
            difference = (chain.evaluate(adapter, plus, observed, mean, law_map, terminal_api)
                          -chain.evaluate(adapter, minus, observed, mean, law_map, terminal_api))/(2*step)
            error = abs(difference-expected)/(1+abs(difference)+abs(expected))
            differences.append({"block": key, "direction": name, "step": step,
                "adjoint": expected, "central_difference": difference, "scaled_error": error})
    for index in range(3):
        direction = rng.normal(size=observed.shape)
        direction[:, chain.MISSING] = 0.
        direction = normalized(direction)
        expected = float(np.sum(observed_bar*direction))
        for step in STEPS:
            difference = (chain.evaluate(adapter, p, observed+step*direction, mean, law_map, terminal_api)
                          -chain.evaluate(adapter, p, observed-step*direction, mean, law_map, terminal_api))/(2*step)
            error = abs(difference-expected)/(1+abs(difference)+abs(expected))
            differences.append({"block": "visible_input", "direction": str(index), "step": step,
                "adjoint": expected, "central_difference": difference, "scaled_error": error})
    if max(row["scaled_error"] for row in differences) > TOLERANCE:
        raise AssertionError("complete physical-chain difference qualification failed")
    negatives = []
    for name in ("omit_preference", "omit_probability", "omit_child_carry", "omit_initial_deposition", "omit_law_input"):
        same, bad, bad_input, _ = chain.evaluate(adapter, p, observed, mean, law_map, terminal_api,
                                                gradient=True, ablation=name)
        if same != value:
            raise AssertionError("a derivative negative control changed the forward function")
        directions = {key: gradient[key]-bad[key] for key in p}
        input_direction = observed_bar-bad_input
        norm = np.sqrt(sum(np.sum(x*x) for x in directions.values())+np.sum(input_direction**2))
        if norm <= 1e-10:
            raise AssertionError("negative control removed no measurable chain: "+name)
        directions = {key: d/norm for key, d in directions.items()}
        input_direction /= norm
        expected = sum(float(np.sum(gradient[k]*directions[k])) for k in p)+float(np.sum(observed_bar*input_direction))
        wrong = sum(float(np.sum(bad[k]*directions[k])) for k in p)+float(np.sum(bad_input*input_direction))
        step = STEPS[1]
        plus = {key: v+step*directions[key] for key, v in p.items()}
        minus = {key: v-step*directions[key] for key, v in p.items()}
        difference = (chain.evaluate(adapter, plus, observed+step*input_direction, mean, law_map, terminal_api)
                      -chain.evaluate(adapter, minus, observed-step*input_direction, mean, law_map, terminal_api))/(2*step)
        if abs(difference-wrong) <= max(20*abs(difference-expected), 1e-10):
            raise AssertionError("difference did not distinguish the removed chain: "+name)
        negatives.append({"ablation": name, "removed_gradient_norm": float(norm),
            "central_difference": difference, "complete_derivative": expected,
            "omitted_chain_derivative": wrong})
    interface = interface_checks(adapter, p, observed, mean)
    return {"schema": "hepta.hcsn-weighted-state-adapter.qualification.v1", "passed": True,
        "source_manifest_sha256": hashlib.sha256((HERE/"SOURCE_MANIFEST.json").read_bytes()).hexdigest(),
        "numpy": np.__version__, "python": platform.python_version(),
        "synthetic_inputs_only": True, "actual_frozen_qvi_operator_executed": True,
        "actual_actor_or_codec_executed": False, "natural_media_or_learned_target_law": False,
        "qualified_upstream_files": len(closure["qualified_reference_files"]),
        "original_dependency_admission_unchanged": True,
        "profile": adapter.driver.PROFILE, "scalar_signed_continuation_probe": value,
        "full_root_objective_implemented": False,
        "difference_comparisons": len(differences), "difference_tolerance": TOLERANCE,
        "maximum_scaled_difference_error": max(row["scaled_error"] for row in differences),
        "differences": differences, "chain_negative_controls": negatives,
        "physical_diagnostics": diagnostics, "interface": interface,
        "graph_execution_counts": dict(chain.COUNTS),
        "wall_seconds": time.perf_counter()-started}


def interface_checks(adapter, p, observed, mean):
    q, driver = adapter.q, adapter.driver
    encoded = np.tanh((observed-mean) @ p["encoder_w"]+p["encoder_b"])
    state = q.initial_state(p["body"], encoded, p["adapter"])
    original = state.flat().copy()
    bounds = driver.ContinuationBox(-.35, 1.)
    children, probabilities, fees = [(.25, .75), (.3, .6)], [Fraction(1, 5), Fraction(3, 4)], [.0085, .0085]
    def forward(s=state, c=children, probability=probabilities, fee=fees, box=bounds):
        return adapter.forward(s, c, probability, bounds=box, current_fees=fee)
    step = forward()
    pb = adapter.pullback(step, [.7, -.3])
    cotangent = adapter.qvi_cotangent(pb, state)
    if not np.array_equal(np.asarray(step.features), chain.readout(q, state)):
        raise AssertionError("the original all8 boundary readout changed")
    if cotangent.flat().shape != (2, 400) or np.any(cotangent.flat()[:, 8:] != 0):
        raise AssertionError("the local preference cotangent has the wrong full-state layout")
    if not np.array_equal(cotangent.flat(), np.asarray(pb.full_state)):
        raise AssertionError("the adapter changed the physical cotangent ordering")
    symmetry = []
    for probability in (Fraction(0), Fraction(1), Fraction(1, 2), Fraction(1, 10**100), 1-Fraction(1, 10**100)):
        ps = [probability, 1-probability]
        cs = [(None if x == 1 else .25, None if x == 0 else .75) for x in ps]
        left = forward(c=cs, probability=ps)
        right = forward(c=[tuple(reversed(v)) for v in cs], probability=[1-x for x in ps])
        lb, rb = adapter.pullback(left, [.7, -.3]), adapter.pullback(right, [.7, -.3])
        error = max(abs(a-b) for a, b in zip(left.values, right.values))
        error = max(error, max(abs(a-b) for l, r in zip(lb.full_state, rb.full_state) for a, b in zip(l, r)))
        error = max(error, max(abs(a-b) for l, r in zip(lb.children, rb.children) for a, b in zip(l, reversed(r))))
        for a, b in zip(lb.probability_plus, rb.probability_plus):
            if (a is None) != (b is None):
                raise AssertionError("absent endpoint probability VJP was fabricated")
            if a is not None:
                error = max(error, abs(a+b))
        if error > 1e-14:
            raise AssertionError("visible-label permutation changed the integration")
        symmetry.append({"pplus": str(probability), "maximum_error": error,
                         "probability_vjp_absent": lb.probability_plus[0] is None})
    wrong_fee = forward(c=[tuple(x+3*chain.PRICE for x in row) for row in children],
                        fee=[20*chain.PRICE]*2)
    fee_difference = max(abs(a-b) for a, b in zip(step.values, wrong_fee.values))
    if fee_difference <= 1e-6 or pb.current_fee != (-.7, .3):
        raise AssertionError("child and current fee timing was not distinguished")
    refusals = []
    def reject(name, call):
        try:
            call()
        except (ValueError, FloatingPointError):
            refusals.append(name)
            return
        raise AssertionError("invalid input admitted: "+name)
    reject("non_qvi_state", lambda: forward(s=original.tolist()))
    for name, mutate in (
            ("boundary_f32", lambda s: setattr(s, "boundary", s.boundary.astype(np.float32))),
            ("active_width_39", lambda s: setattr(s, "active", s.active[:, :, :39])),
            ("negative_mass", lambda s: s.active.__setitem__((0, 0, 0), -.01)),
            ("nonunit_mass", lambda s: s.escape.__setitem__((0, 0), .1)),
            ("boundary_outside_domain", lambda s: s.boundary.__setitem__((0, 0), 0.)),
            ("nonfinite_state", lambda s: s.age.__setitem__((0, 0, 0), np.nan))):
        invalid = state.copy()
        mutate(invalid)
        reject(name, lambda invalid=invalid: forward(s=invalid))
    for name, kwargs in (
            ("children_batch", {"c": children[:1]}),
            ("probability_batch", {"probability": probabilities[:1]}),
            ("fee_batch", {"fee": fees[:1]}),
            ("negative_fee", {"fee": [-.1, .1]}),
            ("nonfinite_fee", {"fee": [np.nan, .1]}),
            ("boolean_fee", {"fee": [True, .1]}),
            ("string_fee", {"fee": ["0.1", .1]}),
            ("boolean_probability", {"probability": [True, .2]}),
            ("nonfinite_probability", {"probability": [np.nan, .2]}),
            ("probability_outside_unit", {"probability": [-.1, .2]}),
            ("ghost_plus_child", {"probability": [0, .2]}),
            ("ghost_minus_child", {"probability": [1, .2]}),
            ("missing_possible_child", {"c": [(None, .4), (.3, .6)]}),
            ("child_outside_declared_box", {"c": [(-.4, .4), (.3, .6)]}),
            ("nonmonotone_declared_box", {"box": driver.ContinuationBox(-10., 10.)})):
        reject(name, lambda kwargs=kwargs: forward(**kwargs))
    reject("value_bar_batch", lambda: adapter.pullback(step, [.1]))
    reject("nonfinite_value_bar", lambda: adapter.pullback(step, [.1, np.inf]))
    reject("boolean_value_bar", lambda: adapter.pullback(step, [.1, True]))
    other = HcsnWeightedAdapter(q, driver)
    reject("wrong_step_owner", lambda: other.pullback(step, [.1, .2]))
    reject("wrong_pullback_owner", lambda: other.qvi_cotangent(pb, state))
    short = q.State(*(array[:1].copy() for array in state.arrays()))
    reject("cotangent_batch", lambda: adapter.qvi_cotangent(pb, short))
    reject("wrong_module_pin", lambda: HcsnWeightedAdapter(driver, driver))
    if not np.array_equal(state.flat(), original):
        raise AssertionError("the adapter mutated its original physical state")
    return {"state_unchanged": True, "full_state_roundtrip": True,
        "local_mass_cotangents_zero_before_physical_reverse": True,
        "branch_swap_cases": symmetry, "endpoint_probability_vjp_is_none": True,
        "wrong_child_fee_outside_maximum_value_error": fee_difference,
        "current_fee_cotangent": pb.current_fee, "rejected_inputs": refusals}


def main():
    import traceback
    actual = {}
    q_path = str(HERE/"upstream/hepta_initial_state_20261225/qvi_batch.py")
    terminal_path = str(HERE/"upstream/hepta_conditional_target_law_20261225/conditional_terminal.py")
    law_path = str(HERE/"upstream/hepta_conditional_target_law_20261225/target_law.py")
    def count(frame, event, arg):
        if event != "call":
            return
        name, path = frame.f_code.co_name, frame.f_code.co_filename
        if path == q_path and name in ("initial_state", "step", "rollout", "pullback", "initial_pullback"):
            key = "qvi."+name
            actual[key] = actual.get(key, 0)+1
            if name == "step":
                actual["qvi.step_examples"] = actual.get("qvi.step_examples", 0)+len(frame.f_locals["state"].boundary)
            if name == "pullback":
                trace = frame.f_locals["trace"]
                actual["qvi.reverse_tick_examples"] = actual.get("qvi.reverse_tick_examples", 0)+len(trace.steps)*len(trace.initial.boundary)
        if path == terminal_path and name in ("terminal", "pullback"):
            key = "original_joint_terminal."+name
            actual[key] = actual.get(key, 0)+1
        if path == law_path and name in ("bind", "pullback") and "self" in frame.f_locals:
            key = "original_law_map."+name
            actual[key] = actual.get(key, 0)+1
    old = sys.getprofile()
    sys.setprofile(count)
    try:
        result = verify()
    except Exception:
        result = {"passed": False, "traceback": traceback.format_exc()}
        raise
    finally:
        sys.setprofile(old)
        result["observed_original_function_calls"] = actual
        (HERE/"QUALIFICATION.json").write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps({key: result[key] for key in ("passed", "difference_comparisons",
        "maximum_scaled_difference_error", "wall_seconds", "observed_original_function_calls")}, indent=2))


if __name__ == "__main__":
    main()
