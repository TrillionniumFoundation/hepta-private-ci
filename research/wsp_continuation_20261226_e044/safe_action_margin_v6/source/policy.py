"""Declared single-state residual head and common analytic-terminal decoder."""
import math


def residual_q(np, parent_q, phi, delta):
    assert parent_q.shape == (3,) and phi.shape == (53,) and delta.shape == (3,53)
    if not np.any(delta != 0.0):
        return parent_q.copy()
    return parent_q+delta@phi


def action(np, parent_q, parent_d, phi, posterior, mask, label, delta=None):
    assert label in ('analytic_belief_only','terminal_only_parent_belief',
                     'analytic_terminal_only','direct159','adam159')
    q = parent_q.copy() if delta is None else residual_q(np,parent_q,phi,delta)
    d = parent_d if label == 'terminal_only_parent_belief' else float(2*posterior-1)
    shift = 0.0 if label == 'analytic_belief_only' else float(phi[51])
    scores = np.asarray([0.0,q[0],q[1],q[2],-d-shift,d-shift],dtype='<f8')
    assert np.isfinite(scores).all() and all(type(x) is bool for x in mask)
    return int(np.argmax(np.where(mask,scores,-math.inf))), scores

