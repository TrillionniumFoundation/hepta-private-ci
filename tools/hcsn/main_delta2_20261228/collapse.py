"""Post hoc dominance check for the fixed two-step readout. No parameter search."""
import argparse
import json
import tempfile
from pathlib import Path

import numpy as np

from replay import DATA, LEVELS, LABELS, moment, panel, paths, require, risk, write_read


def contract(pair, blocks):
    # Only valid for this context-only stop rule and time-invariant action logits.
    require(blocks.shape == (4, 5, 3) and not np.any(blocks[:, 1:, 1:]), 'not reducible')
    fast, slow = pair.T
    m = .5*(fast+slow)
    targets = np.stack((fast, slow, np.full_like(m, .5), np.clip(2*m-.5, 0, 1)))
    a = np.exp(blocks[:, 1:, 0])
    total = a.sum(axis=1, keepdims=True)
    target = a@targets/total
    bias, clock, gap = blocks[:, 0, :, None].transpose(1, 0, 2)
    stop = np.exp(bias+gap*abs(fast-slow))
    first = total/(total+stop)
    second = total/(total+stop*np.exp(clock))
    mix = first*(.75+.1875*second)
    return m+mix*(target-m)


def diagnose(repo, scratch):
    overlay, digest = write_read(scratch/'blocks.f32')
    rows, _, _ = panel(repo)
    pair = np.clip(rows[:, :2], 0, 1)
    y, mass = rows[:, 3:].T
    p, steps, laws = paths(pair, overlay)
    folded = contract(pair, overlay)
    reference = np.einsum('kxp,xp->kx', laws, p)
    error = np.max(abs(folded-reference))
    require(error < 1.e-13, 'mean mismatch')
    randomized = (p-y[:, None])**2
    fixed = (folded-y)**2
    control = ((p[:, 0]+.5)/2-y)**2
    difference = np.einsum('kxp,xp->kx', laws, randomized)-fixed
    variance = np.einsum('kxp,kxp->kx', laws, (p[None, :, :]-folded[:, :, None])**2)
    variance_error = np.max(abs(difference-variance))
    require(variance_error < 1.e-13, 'variance identity')
    results = []
    for eta in LEVELS:
        deterministic = moment(fixed, eta)
        without_fee = np.einsum('kxp,xp->kx', laws, moment(randomized, eta))
        slack = without_fee-deterministic
        require(np.min(slack) >= -1.e-12, 'conditional dominance')
        results.append(dict(eta=eta, integrated_no_fee=risk(without_fee@mass, eta).tolist(),
                            deterministic=risk(deterministic@mass, eta).tolist(),
                            half_to_constant=float(risk(mass@moment(control, eta), eta)),
                            minimum_conditional_moment_slack=float(np.min(slack))))
    return dict(analysis='post hoc', digest=digest, arms=LABELS[1:], mean_max_gap=float(error),
                variance_max_gap=float(variance_error), conditional_count=int(folded.size),
                mean_variance=(variance@mass).tolist(), results=results)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[3])
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        report = diagnose(args.repo, Path(tmp))
    print(json.dumps(report, indent=2, allow_nan=False))
