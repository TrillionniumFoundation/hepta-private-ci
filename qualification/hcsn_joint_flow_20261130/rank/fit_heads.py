"""Project a positive-ray COCO edit onto explicit old top-caption constraints."""
import argparse
import hashlib
import json
import sys
from pathlib import Path
from time import perf_counter

import numpy as np
import torch
from scipy.linalg import null_space, solve_triangular
from scipy.optimize import minimize

HERE = Path(__file__).resolve().parent
PRIOR = HERE.parents[1] / 'hcsn_boundary_precision_20261130/coco_rank'
SEEDS = (17, 41, 73)
BUDGETS = (16, 48, 96)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def minimum_norm(rows, bounds, start):
    matrix = np.stack(rows)
    norm = np.linalg.norm(matrix, axis=1)
    if np.any(norm < 1e-13):
        raise ArithmeticError('zero constraint in edit-preserving space')
    matrix = matrix / norm[:, None]
    bound = np.array(bounds) / norm
    gram = matrix @ matrix.T
    def dual(x):
        gradient = gram @ x - bound
        return 0.5 * (gradient - bound) @ x, gradient
    res = minimize(dual, start, jac=True, method='L-BFGS-B',
                   bounds=[(0, None)] * len(bound),
                   options=dict(ftol=1e-15, gtol=1e-11, maxiter=12000, maxls=50))
    weights = res.x
    point = weights @ matrix
    # Independent gap for the normalized, cut-restricted primal/dual pair.
    gap = float(point @ point - weights @ bound)
    return point, weights, gap, res.nit


def fit_one(train, edit_keys, weights, bias, ray, catalogue, n):
    L = np.linalg.cholesky(train.T @ train / len(train))
    white = solve_triangular(L, train[:n].T, lower=True).T
    target_keys = solve_triangular(L, edit_keys.T, lower=True).T
    basis = null_space(target_keys)
    if basis.shape != (32, 24):
        raise ArithmeticError('the eight edit keys must be independent')
    reduced = white @ basis
    original = (train[:n] @ weights.T + bias) @ catalogue.T
    starting = (train[:n] @ ray.T + bias) @ catalogue.T
    chosen = original.argmax(1)
    index = np.arange(n)
    old_gap = original[index, chosen, None] - original
    initial_gap = starting[index, chosen, None] - starting
    required = 0.05 * old_gap
    rhs = required - initial_gap
    same_direction = np.stack([np.all(catalogue == catalogue[c], axis=1) for c in chosen])
    correction = np.zeros((24, 32))
    rows, bounds, active, dual_vars = [], [], set(), np.empty(0)
    gaps, sweeps = 0., 0
    for step in range(150):
        adjustment = (reduced @ correction) @ catalogue.T
        violation = rhs - (adjustment[index, chosen, None] - adjustment)
        violation[same_direction] = -np.inf
        competitor = violation.argmax(1)
        worst = violation[index, competitor]
        if worst.max() <= 2e-7:
            break
        new = [(int(i), int(competitor[i])) for i in index if worst[i] > 2e-7 and (i, int(competitor[i])) not in active]
        if not new:
            break
        for i, j in new:
            active.add((i,j))
            rows.append(np.outer(reduced[i], catalogue[chosen[i]] - catalogue[j]).ravel())
            bounds.append(rhs[i,j])
        point, dual_vars, gaps, sweeps_now = minimum_norm(rows, bounds, np.pad(dual_vars, (0,len(new))))
        sweeps += sweeps_now
        correction = point.reshape(24, 32)
    delta_t = solve_triangular(L.T, basis @ correction, lower=False)
    fitted = (ray + delta_t.T).astype('f4')
    # This post-cast check recomputes all n x 1280 scores independently.
    deployed = (train[:n] @ fitted.astype(float).T + bias) @ catalogue.T
    deployed_gap = deployed[index, chosen, None] - deployed
    bad = required - deployed_gap
    bad[same_direction] = -np.inf
    positive_violation = max(0., float(bad.max()))
    return fitted, dict(anchors=n, constraints=int((~same_direction).sum()),
        cuts=len(rows),cut_rounds=step,dual_iterations=sweeps,
        max_unrounded_violation=max(0.,float(worst.max())),max_rounded_violation=positive_violation,
        finite_constraints_met=bool(positive_violation < 2e-6 and worst.max()<=2e-7),
        restricted_duality_gap=gaps, correction_energy=float(np.sum(correction**2)),
        maximum_target_raw_shift=float(np.abs(edit_keys @ (fitted.astype(float)-ray).T).max()),
        training_anchor_changes_fp64_score=int(np.sum(deployed.argmax(1)!=chosen)))


@torch.inference_mode()
def main(root):
    sys.path.insert(0,str(root / 'independent/alphaedit'))
    from study import load_inputs, POSITIONS
    torch.set_num_threads(1)
    prior_seal = json.loads((PRIOR/'ray_seal.json').read_text())
    assert sha(PRIOR/'ray_heads.npz') == prior_seal['heads_sha256']
    results, heads = {}, {}
    with np.load(PRIOR/'ray_heads.npz') as rays:
        for seed in SEEDS:
            c = load_inputs(seed,False)
            train = c['train']
            edit = c['keys'][2048+POSITIONS].double().numpy()
            w = c['state']['img.readout.weight'].double().numpy()
            b = c['model'].img.readout.bias.double().numpy()
            ray = rays[f's{seed}_ray'].astype(float)
            text = c['text'].double().numpy()
            output = {}
            for n in BUDGETS:
                before = perf_counter()
                head, row = fit_one(train,edit,w,b,ray,text,n)
                row['solve_seconds'] = perf_counter() - before
                output[str(n)] = row
                heads[f's{seed}_n{n}'] = head
                print(seed,n,row,flush=True)
            results[seed] = output
    np.savez_compressed(HERE/'heads.npz',**heads)
    seal = dict(rows=results,heads_sha256=sha(HERE/'heads.npz'),
        code_sha256=sha(Path(__file__)),protocol_sha256=sha(HERE/'PROTOCOL.md'),
        previous_ray_sha256=prior_seal['heads_sha256'])
    (HERE/'seal.json').write_text(json.dumps(seal,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('coco_root',type=Path)
    main(parser.parse_args().coco_root.resolve())
