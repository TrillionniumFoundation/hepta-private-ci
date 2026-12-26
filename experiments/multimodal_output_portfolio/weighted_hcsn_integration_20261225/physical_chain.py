"""Synthetic inputs, original 400-word QVI, original all8 42-output head.

This qualification graph evaluates one depth-1 continuation action. It does
not execute a trained actor, a codec, a natural-media task, or a target-law
estimator. Its state-dependent Bernoulli law is an explicit synthetic fixture.
"""
import numpy as np

TICKS, CAP, PRICE, OFFSET = 16, 38, .0005, .25
DELTA = np.array([.30, -.20, .15, -.25, .35], dtype=np.float64)
VISIBLE = ((np.indices((8, 8)).sum(axis=0) % 2) == 0).ravel()
MISSING = ~VISIBLE
COUNTS = {"forward_evaluations": 0, "physical_tick_examples": 0,
          "qvi_reverse_sweeps": 0, "initial_reverse_sweeps": 0}


def fixture():
    body = .1*np.sin(np.arange(76, dtype=float))
    body[:20] = 1.1*np.sin(np.arange(20)*.73+.2)
    body[28:44] = .2+.1*np.sin(np.arange(16))
    body[44:52] = .25*np.cos(np.arange(8))
    body[52:68] = .35*np.sin(np.arange(16)*.7)
    body[68:76] = np.linspace(-.7, .5, 8)
    p = {"body": body,
         "adapter": .09*np.sin(np.arange(48).reshape(8, 6)*.41),
         "encoder_w": .17*np.sin(np.arange(320).reshape(64, 5)*.17),
         "encoder_b": np.linspace(-.12, .15, 5),
         "driver_raw": .15*np.cos(np.arange(10).reshape(2, 5)*.51),
         "head_w": .4*np.sin(np.arange(336).reshape(8, 42)*.37),
         "head_b": .1*np.cos(np.arange(42)*.13),
         "signal_w": np.linspace(-.4, .6, 8), "signal_b": np.array([.3])}
    observed = .5+.16*np.sin(np.arange(128).reshape(2, 64)*.23)
    mean = np.full(64, .48)
    observed[:, MISSING], mean[MISSING] = 0., 0.
    return p, observed, mean


def law_fixture(law_module):
    """A declared frozen conditional law, not an observed hidden target."""
    weight = .08*np.sin(np.arange(192).reshape(64, 3)*.29)
    weight[MISSING] = 0.
    templates = .5+.23*np.cos(np.arange(96).reshape(3, 32)*.19)
    return law_module.FrozenAffineLawMap(weight, np.array([-.2, .1, .3]),
                                        np.array([1, 4, 7]), templates)


def readout(q, state):
    return 2*(state.boundary-q.LOW)/q.SPAN-1


def terminal(q, p, state, observed, law, terminal_api):
    """Call the unmodified admitted joint-target terminal, before codec."""
    f = readout(q, state)
    outputs = f @ p["head_w"]+p["head_b"]
    leaf = terminal_api.terminal(outputs, observed, law)
    return leaf.value-3*PRICE, f, leaf


def evaluate(adapter, p, observed, mean, law_map, terminal_api, *, gradient=False,
             ablation="complete", row_bars=(.7, -.3)):
    q = adapter.q
    allowed = {"complete", "omit_preference", "omit_probability", "omit_child_carry",
               "omit_initial_deposition", "omit_law_input"}
    if ablation not in allowed:
        raise ValueError("unknown declared derivative negative control")
    if observed.shape != (2, 64) or np.any(observed[:, MISSING] != 0):
        raise ValueError("the fixed synthetic visible fixture is required")
    COUNTS["forward_evaluations"] += 1
    n = len(observed)
    centered = observed-mean
    raw = centered @ p["encoder_w"]+p["encoder_b"]
    encoded = np.tanh(raw)
    initial = q.initial_state(p["body"], encoded, p["adapter"])
    parent_trace = q.rollout(p["body"], encoded, TICKS, state=initial)
    parent = parent_trace.state(TICKS)
    features = readout(q, parent)
    signal_raw = features @ p["signal_w"]+p["signal_b"][0]
    pplus = q.sigmoid(signal_raw)
    law = law_map.bind(observed)
    child_traces, terminals = [], []
    for sign in (-1, 1):
        offset = OFFSET*np.tanh(p["driver_raw"][0]+sign*DELTA)
        trace = q.rollout(p["body"], encoded+offset, TICKS, state=parent)
        child_traces.append(trace)
        terminals.append(terminal(q, p, trace.state(TICKS), observed, law, terminal_api))
    COUNTS["physical_tick_examples"] += 3*TICKS*n
    children = [tuple(float(t[0][row]) for t in terminals) for row in range(n)]
    step = adapter.forward(parent, children, pplus.tolist(),
        bounds=adapter.driver.ContinuationBox(-.35, 1.), current_fees=[17*PRICE]*n)
    bars = np.array(row_bars, dtype=np.float64)
    value = float(np.dot(bars, step.values))
    if not gradient:
        return value
    pullback = adapter.pullback(step, list(row_bars))
    parent_bar = adapter.qvi_cotangent(pullback, parent)
    if ablation == "omit_preference":
        parent_bar.boundary.fill(0.)
    result = {key: np.zeros_like(a) for key, a in p.items()}
    xbar = np.zeros_like(encoded)
    observed_bar = np.zeros_like(observed)
    if ablation != "omit_probability":
        signal_bar = np.array(pullback.probability_plus)*q.sigmoid_derivative(signal_raw)
        parent_bar.boundary += signal_bar[:, None]*p["signal_w"]*2/q.SPAN
        result["signal_w"] += features.T @ signal_bar
        result["signal_b"][0] += signal_bar.sum()
    for column, (sign, trace, term) in enumerate(zip((-1, 1), child_traces, terminals)):
        child_bar = np.array([row[column] for row in pullback.children])
        _, child_features, leaf = term
        # The frozen terminal accepts NONNEGATIVE loss credit for -T.
        # A signed utility credit b*T is exactly the difference below.
        positive = terminal_api.pullback(leaf, np.maximum(child_bar, 0.))
        negative = terminal_api.pullback(leaf, np.maximum(-child_bar, 0.))
        output_bar, copy_bar, law_bar, support_bar = tuple(
            neg-pos for pos, neg in zip(positive, negative))
        result["head_w"] += child_features.T @ output_bar
        result["head_b"] += output_bar.sum(axis=0)
        observed_bar += copy_bar
        if ablation != "omit_law_input":
            observed_bar += law_map.pullback(observed, law, law_bar, support_bar)
        state_bar = q.zero_cotangent(trace.state(TICKS))
        state_bar.boundary += (output_bar @ p["head_w"].T)*2/q.SPAN
        body, inputs, previous = q.pullback(trace, np.zeros((TICKS+1, n, 8)), terminal=state_bar)
        COUNTS["qvi_reverse_sweeps"] += 1
        result["body"] += body
        held = inputs.sum(axis=0)
        xbar += held
        derivative = 4*q.sigmoid_derivative(2*(p["driver_raw"][0]+sign*DELTA))
        result["driver_raw"][0] += held.sum(axis=0)*OFFSET*derivative
        if ablation != "omit_child_carry":
            for destination, source in zip(parent_bar.arrays(), previous.arrays()):
                destination += source
    body, inputs, initial_bar = q.pullback(parent_trace, np.zeros((TICKS+1, n, 8)),
                                          terminal=parent_bar)
    COUNTS["qvi_reverse_sweeps"] += 1
    result["body"] += body
    xbar += inputs.sum(axis=0)
    initial_active_norm = float(np.linalg.norm(initial_bar.active))
    if ablation == "omit_initial_deposition":
        initial_bar.active.fill(0.)
    body, inputs, adapter_bar = q.initial_pullback(
        p["body"], encoded, p["adapter"], initial, initial_bar)
    COUNTS["initial_reverse_sweeps"] += 1
    result["body"] += body
    result["adapter"] += adapter_bar
    raw_bar = (xbar+inputs)*4*q.sigmoid_derivative(2*raw)
    result["encoder_w"] += centered.T @ raw_bar
    result["encoder_b"] += raw_bar.sum(axis=0)
    observed_bar += raw_bar @ p["encoder_w"].T
    observed_bar[:, MISSING] = 0.
    if not all(np.isfinite(a).all() for a in (*result.values(), observed_bar)):
        raise FloatingPointError("nonfinite physical-chain derivative")
    diagnostics = {"state_words_per_row": parent.flat().shape[1],
        "parent_mass_error": parent.validate(), "pplus": pplus.tolist(),
        "preference_features": step.features, "children_after_own_emit_fee": children,
        "net_parent_values": step.values, "signed_row_cotangents": row_bars,
        "current_edge_fee_outside_driver": 17*PRICE, "child_emit_fee_inside_driver": 3*PRICE,
        "generation": 1, "remaining_budget": CAP-1-(TICKS+1),
        "next_action_and_emit_units": 17+3,
        "parent_active_cotangent_norm": float(np.linalg.norm(parent_bar.active)),
        "parent_age_cotangent_norm": float(np.linalg.norm(parent_bar.age)),
        "initial_active_cotangent_norm": initial_active_norm,
        "local_preference_cotangent_norm": float(np.linalg.norm(pullback.full_state)),
        "probability_cotangents": pullback.probability_plus,
        "joint_target_law_source_id": law_map.source_id,
        "joint_target_support_atoms_per_context": law.probabilities.shape[1],
        "target_law_is_declared_synthetic_not_fitted": True,
        "realized_hidden_target_used": False,
        "original_joint_terminal_and_pullback_called": True,
        "actual_qvi_dimensions_or_tick_count_changed": False,
        "natural_media_or_serialized_feedback_executed": False}
    return value, result, observed_bar, diagnostics
