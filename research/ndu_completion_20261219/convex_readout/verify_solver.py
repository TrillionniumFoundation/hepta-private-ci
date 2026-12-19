"""Independent dense-primal checks on synthetic inputs, never EPIC samples."""
import hashlib
import json
from pathlib import Path
import time
import numpy as np
import scipy
from scipy.optimize import minimize
from solver import Block, QuadraticReadout, simplex


def direct_losses(x, blocks, matrices):
    losses = np.zeros((len(x), 4))
    penalty = 0.0
    for block, w in zip(blocks, matrices):
        losses[:, block.mode] += block.weights * np.sum((x @ w-block.target)**2, axis=1) / block.scale
        penalty += 0.1 * np.sum(w*w) / block.scale
    return losses, penalty


def check(seed):
    rng = np.random.default_rng(seed)
    x = rng.normal(size=(3, 2))
    if seed == 4:
        x[:, 1] = x[:, 0]
    blocks = [Block(mode, rng.normal(size=(3, 2)), np.ones(3), 8.0)
              for mode in range(4)]
    blocks.append(Block(0, rng.normal(size=(3, 2)), np.array([2., 0., 0.5]), 8.0))
    problem = QuadraticReadout(x, blocks)
    theta = simplex(rng.uniform(size=(3, 4)), floor=0.01)
    point = problem.evaluate(theta)
    matrices = []
    for block in blocks:
        weights = point['c'][:, block.mode] * block.weights
        matrices.append(np.linalg.solve(x.T @ (weights[:, None]*x)+0.1*np.eye(2),
                                        x.T @ (weights[:, None]*block.target)))
    losses, penalty = direct_losses(x, blocks, matrices)
    assert np.max(abs(losses-point['losses'])) < 1e-12
    assert abs(penalty-point['penalty']) < 1e-12
    for block, b, dense in zip(blocks, point['b'], matrices):
        assert np.max(abs(x.T @ b @ block.target-dense)) < 1e-12
    direction = rng.normal(size=(3, 4)); direction -= direction.mean()
    epsilon = 1e-6
    derivative = (problem.evaluate(theta+epsilon*direction)['dual']
                  - problem.evaluate(theta-epsilon*direction)['dual'])/(2*epsilon)
    assert abs(derivative-np.sum(point['gradient']*direction)) < 1e-7
    fitted = problem.fit('ndu', tolerance=1e-8)
    assert fitted['metadata']['stop'] == 'primal_dual_tolerance'
    assert -1e-12 <= fitted['gap'] <= 1e-8

    # Independent convex epigraph problem in primal W,z coordinates. This
    # reference does not use the dual, kernel matrices, or projected solver.
    count = sum(2*b.target.shape[1] for b in blocks)
    def unpack(v):
        at, matrices = 0, []
        for block in blocks:
            size = 2*block.target.shape[1]
            matrices.append(v[at:at+size].reshape(2, -1)); at += size
        return matrices, v[count:]
    def objective(v):
        matrices, z = unpack(v)
        ell, penalty = direct_losses(x, blocks, matrices)
        loss = ell.sum(axis=1)/8+z/2
        top = loss.max()
        return float(top+np.log(np.exp(loss-top).mean())+penalty)
    def constraints(v):
        matrices, z = unpack(v)
        ell, _ = direct_losses(x, blocks, matrices)
        return (z[:, None]-ell).ravel()
    initial = np.zeros(count+3)
    initial[count:] = -constraints(initial).reshape(3, 4).min(axis=1)+1
    reference = minimize(objective, initial, method='SLSQP',
                         constraints={'type':'ineq', 'fun':constraints},
                         options={'maxiter':500, 'ftol':1e-11})
    assert reference.success, reference.message
    assert constraints(reference.x).min() > -1e-8
    assert abs(reference.fun-fitted['primal']) < 2e-7
    return {'seed':seed, 'primal':fitted['primal'], 'dual':fitted['dual'],
            'gap':fitted['gap'], 'dense_primal_reference':float(reference.fun),
            'reference_iterations':int(reference.nit),
            'dual_iterations':fitted['metadata']['iterations'],
            'rank_deficient_features':seed == 4,
            'inner_residual_correction':fitted['inner_residual_correction']}


if __name__ == '__main__':
    started = time.perf_counter()
    rows = [check(seed) for seed in range(1, 5)]
    result = {'passed':True, 'dataset':'four deterministic synthetic models',
              'epic_targets_or_outputs_read':False, 'checks':rows,
              'numpy':np.__version__, 'scipy':scipy.__version__,
              'elapsed_seconds':time.perf_counter()-started,
              'source_sha256':{name:hashlib.sha256((Path(__file__).parent/name).read_bytes()).hexdigest()
                               for name in ('solver.py','verify_solver.py')}}
    path = Path(__file__).with_name('solver_verification.json')
    path.write_text(json.dumps(result, indent=2, sort_keys=True)+'\n')
    print(json.dumps(result, sort_keys=True))
