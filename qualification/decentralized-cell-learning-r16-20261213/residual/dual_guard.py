"""Post-hoc directional refinement, preserving original refusal outcomes."""
import numpy as np

from residual_guard import Decision, _binary_rows, _integer_product, transcribe_weights


def decide_dual(state, weights, rows, profile, solver):
    """Check exact residuals of both primal and approximate G z = x candidates.

    No numerical accuracy assumption about solver is used. The caller must keep
    state unchanged throughout this single-threaded call; there is no concurrent
    snapshot protocol. A success keeps the original candidate action.
    """
    x = _binary_rows(rows, state.width)
    witness = state.witness(weights, profile)
    decisions = witness.decide(x)
    uncertain = [i for i, decision in enumerate(decisions) if decision.action is None]
    if not uncertain:
        return decisions
    gram, _ = state.moments()
    query = x[uncertain]
    try:
        approximate = np.asarray(solver(gram.astype(np.float64), query.T.astype(np.float64)), dtype=np.float64)
        if approximate.shape != (state.width, len(uncertain)):
            raise ValueError("dual solver shape mismatch")
        s, e_scale = transcribe_weights(approximate, "binary64_exact")
    except (ValueError, np.linalg.LinAlgError, FloatingPointError, OverflowError) as error:
        for original_index in uncertain:
            decisions[original_index] = Decision(None, decisions[original_index].proposed,
                                                 "dual_proposal_rejected:" + type(error).__name__)
        return decisions
    e = _integer_product(gram, s) - query.T.astype(object) * e_scale
    residual = witness.residual
    scores = witness.scores(query)
    for column, original_index in enumerate(uncertain):
        values = scores[column]
        best = decisions[original_index].proposed
        norm_e = sum(int(v) ** 2 for v in e[:, column])
        accepted = True
        for other in range(state.outputs):
            if other == best:
                continue
            r = [int(a) - int(b) for a, b in zip(residual[:, best], residual[:, other])]
            gap = int(values[best]) - int(values[other])
            center = e_scale * gap - sum(int(v) * r_i for v, r_i in zip(s[:, column], r))
            error_squared = norm_e * sum(v * v for v in r)
            if center == 0:
                valid = error_squared == 0 and best < other
            else:
                valid = center > 0 and center * center * state.ridge * state.ridge > error_squared
            if not valid:
                accepted = False
                break
        decisions[original_index] = Decision(best if accepted else None, best,
                                             "dual_residual_certified" if accepted else "unresolved")
    return decisions
