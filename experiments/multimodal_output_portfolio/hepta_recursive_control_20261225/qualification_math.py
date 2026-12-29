"""Declared finite examples: nesting, vertex optimum, fee translation, guards."""
import numpy as np
from dependencies import core
from recursive_kernel import credit_product, entropic, pullback


def ce(values, kappa):
    values = np.asarray(values, dtype=np.float64)
    value, _, _ = entropic(np.full((1, len(values)), -np.log(len(values))),
                           values[None, :], kappa)
    return float(value[0])


def verify():
    # Same terminal atoms/probabilities; two distinct declared filtrations.
    atoms = np.array([0., 1., .5, .5])
    grouped = ce([ce(atoms[:2], 2.), ce(atoms[2:], 2.)], 4.)
    regrouped = ce([ce([0., .5], 2.), ce([1., .5], 2.)], 4.)
    flat = ce(atoms, 4.)
    uniform = ce([ce(atoms[:2], 4.), ce(atoms[2:], 4.)], 4.)
    assert abs(uniform-flat) < 2e-15
    assert grouped > flat+1e-3 and abs(grouped-regrouped) > 1e-3
    price = core.PRICE
    child_a = ce(atoms[:2]-3*price, 2.)-17*price
    child_b = ce(atoms[2:]-3*price, 2.)-17*price
    with_costs = ce([child_a-17*price, child_b-17*price], 4.)-price
    assert abs(with_costs-(grouped-38*price)) < 2e-15
    deterministic = []
    for kappa in (1., 2., 4.):
        value, rho, pi = entropic(np.array([[0., -np.inf, -np.inf]]),
                                  np.array([[.314, 100., -100.]]), kappa)
        q_bar, score = pullback(np.array([-.7]), rho, pi, kappa)
        assert value[0] == .314 and np.array_equal(q_bar, [[-.7, 0., 0.]])
        assert np.all(score == 0)
        deterministic.append({"kappa": kappa, "value": float(value[0]), "score_norm": 0.})
    q_values = np.array([-.3, .2, .7])
    lotteries = [[1/3, 1/3, 1/3], [.2, .3, .5], [0., 0., 1.]]
    vertex_rows = []
    for kappa in (1., 2., 4.):
        for probabilities in lotteries:
            pi = np.asarray(probabilities)
            log_pi = np.full(3, -np.inf)
            log_pi[pi > 0] = np.log(pi[pi > 0])
            value, _, _ = entropic(log_pi[None, :], q_values[None, :], kappa)
            assert value[0] <= q_values.max()+2e-15
            if pi[-1] == 1:
                assert value[0] == q_values.max()
            vertex_rows.append({"kappa": kappa, "pi": probabilities, "value": float(value[0])})
    # Both values of this state are observable before acting; no future label.
    visible_state_q = np.array([[1., 0.], [0., 1.]])-3*price
    adaptive = ce(visible_state_q.max(axis=1), 4.)
    fixed = [ce(visible_state_q[:, j], 4.) for j in range(2)]
    assert adaptive > max(fixed)+.1
    invalid = []
    cases = {
        "nonpositive_kappa": lambda: entropic([[0.]], [[.1]], 0.),
        "empty_support": lambda: entropic([[-np.inf]], [[.1]], 4.),
        "underflowed_policy_mass": lambda: entropic([[0., -1000.]], [[0., 0.]], 4.),
        "underflowed_risk_posterior": lambda: entropic([[-np.log(2)]*2], [[0., 1000.]], 4.),
        "underflowed_credit_product": lambda: credit_product(1e-250, 1e-250)}
    for name, run in cases.items():
        try:
            run()
        except (ValueError, FloatingPointError):
            invalid.append(name)
        else:
            raise AssertionError("invalid numeric case was not rejected: "+name)
    return {"terminal_atoms": atoms.tolist(), "equal_atom_probabilities": [.25]*4,
            "flat_eta4": flat, "uniform_nested4": uniform,
            "stage4_2_grouped": grouped, "same_law_regrouped": regrouped,
            "variable_nested_minus_flat": grouped-flat,
            "same_terminal_law_different_recursive_value": grouped-regrouped,
            "costed_recursive_value": with_costs, "declared_path_work": 38,
            "forced_emit_kappa_invariance": deterministic, "frozen_q_vertex_checks": vertex_rows,
            "observed_state_adaptive_value": adaptive, "whole_population_fixed_values": fixed,
            "numeric_rejections": invalid,
            "example_scope": "finite abstract utility examples, not training or media results"}
