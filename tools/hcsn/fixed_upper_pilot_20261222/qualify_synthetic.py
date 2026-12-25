"""Synthetic optimizer/chain-rule qualification; never reads PenDigits arrays."""
import argparse
import json
from pathlib import Path
import struct
import time
from run_seed import (Budget, ClosedLoop, Ledger, batch_gradient, classification, initialize,
                      Head, newton, protocol, ridge, sha, sources)
import numpy as np
from prepare import decode


def scaled(a, b):
    return float(np.max(np.abs(np.asarray(a)-b)/(1+np.abs(a)+np.abs(b))))


def run():
    clock, cpu = time.perf_counter(), time.process_time()
    settings = protocol()
    rng = np.random.Generator(np.random.PCG64(918273))
    x = np.column_stack((rng.standard_normal((36, 6)), np.ones(36)))
    labels, prior = rng.integers(0, 10, 36), .05*rng.standard_normal((7, 10))
    head, trace = Head(x, labels, prior), {}
    endpoint = newton(head, settings['frozen_ce'], trace)
    assert trace['status'] == 'stationary'
    derivatives = []
    for name, weight in (('initial', prior), ('endpoint', endpoint)):
        _, probability = head.value(weight)
        gradient, hessian = head.gradient(weight, probability), head.hessian(probability)
        for direction_id in range(2):
            direction = rng.standard_normal(weight.shape)
            direction /= np.linalg.norm(direction)
            for eps in (1e-5, 5e-6):
                vp, pp = head.value(weight+eps*direction)
                vm, pm = head.value(weight-eps*direction)
                fd = (vp['objective']-vm['objective'])/(2*eps)
                hv = (head.gradient(weight+eps*direction, pp)-head.gradient(weight-eps*direction, pm))/(2*eps)
                derivatives.append(dict(point=name, direction=direction_id, step=eps,
                    gradient_error=scaled(fd, float(np.sum(gradient*direction))),
                    hessian_vector_error=scaled(hv.ravel(), hessian@direction.ravel())))
    assert max(max(r['gradient_error'], r['hessian_vector_error']) for r in derivatives) < 1e-7
    rtrace = {}
    batch = ridge(Head(x, labels, prior), rtrace)
    stream, covariance = prior.copy(), np.eye(7)
    for row, label in zip(x, labels):
        gain = covariance@row/(1+row@covariance@row)
        stream += np.outer(gain, np.eye(10)[label]-row@stream)
        covariance -= np.outer(gain, row@covariance)
    rls_error = scaled(batch, stream)
    assert rls_error < 1e-10

    cfg = settings['network']
    network = ClosedLoop(bins=cfg['bins'], delay_bins=cfg['delay_bins'], input_size=cfg['input_size'], relaxation=cfg['relaxation'])
    body0, head0 = initialize(network, 11)
    body = {k: v+.03*np.sin(np.arange(v.size).reshape(v.shape)+.2) for k, v in body0.items()}
    weights = head0+.02*np.cos(np.arange(head0.size).reshape(head0.shape)+.1)
    inputs, target = rng.normal(size=(2, 8, 5)), np.array([2, 7])
    mean, scale = np.linspace(-.2, .3, 6), np.linspace(.4, .9, 6)
    budget, ledger, detail = Budget(90), Ledger(), {}
    value, body_gradient, head_gradient = batch_gradient(network, inputs, target, body, weights,
        body0, head0, mean, scale, budget, ledger, detail)
    def objective(b, w):
        losses = []
        for sample, label in zip(inputs, target):
            sequence = network.run(sample, b)
            z = np.r_[(sequence.features[-1].reshape(-1)-mean)/scale, 1]
            info, _ = classification((z@w)[None, :], np.array([label]))
            losses.append(info['mean_ce'])
        return (np.mean(losses)+np.sum((w-head0)**2)/256
                +.05/128*sum(np.sum((b[k]-body0[k])**2) for k in b))
    joint_checks = []
    for mode in ('body', 'head', 'both', 'raw_coupling'):
        db = {k: rng.standard_normal(v.shape) if mode in ('body', 'both') or k == mode
              else np.zeros_like(v) for k, v in body.items()}
        dh = rng.standard_normal(weights.shape) if mode in ('head', 'both') else np.zeros_like(weights)
        norm = np.sqrt(sum(np.sum(v*v) for v in db.values())+np.sum(dh*dh))
        db, dh = {k: v/norm for k, v in db.items()}, dh/norm
        analytic = float(sum(np.sum(body_gradient[k]*db[k]) for k in body)+np.sum(head_gradient*dh))
        for eps in (1e-5, 5e-6):
            high = objective({k: body[k]+eps*db[k] for k in body}, weights+eps*dh)
            low = objective({k: body[k]-eps*db[k] for k in body}, weights-eps*dh)
            fd = float((high-low)/(2*eps))
            joint_checks.append(dict(mode=mode, step=eps, analytic=analytic, finite_difference=fd,
                                     scaled_error=scaled(analytic, fd)))
    assert max(r['scaled_error'] for r in joint_checks) < 2e-7
    fixture_x = (np.arange(3*8*5).reshape(3, 8, 5)/10).astype('<f4')
    fixture_y = np.array([2, 7, 1], dtype='u1')
    fixture = b'HCSNI01\0'+struct.pack('>III', 3, 8, 10)+fixture_x.tobytes()+fixture_y.tobytes()
    decoded_x, decoded_y = decode(fixture, 3)
    assert np.array_equal(decoded_x, fixture_x.astype(np.float64)) and np.array_equal(decoded_y, fixture_y)
    return dict(status='passed', real_dataset_read=False, real_fitting_performed=False,
        source_sha256={**sources(), 'fixed_upper_pilot_20261222/qualify_synthetic.py': sha(Path(__file__).read_bytes())},
        head_newton_status=trace['status'], head_states=len(trace['states']), head_trace=trace,
        head_derivatives=derivatives, ridge_rls_scaled_difference=rls_error,
        joint_objective=value, joint_directional_derivatives=joint_checks, joint_gradient_work=ledger.work,
        synthetic_fixture_exact_roundtrip=True, wall_seconds=time.perf_counter()-clock,
        process_cpu_seconds=time.process_time()-cpu)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError('qualification output already exists')
    result = run()
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    print(json.dumps({k: result[k] for k in ('status', 'real_fitting_performed', 'wall_seconds')}))
