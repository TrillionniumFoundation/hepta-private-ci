"""Synthetic loss/VJP assembly check; no data loading, optimizer, or fitting."""
import argparse
import json
from pathlib import Path
import time
import numpy as np
import run_seed as runner

HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=HERE/'SYNTHETIC_QUALIFICATION.json')
    args = parser.parse_args()
    started = time.perf_counter()
    spec = json.loads((HERE/'PROTOCOL.json').read_text())
    network, initial = runner.make_network(spec['network'])
    body0, head0 = runner.initialize(network, 87321, spec['network']['critical_input'])
    rng = np.random.Generator(np.random.PCG64(91527))
    inputs = .25*rng.standard_normal((3, 8, 5))
    labels = np.array([2, 5, 8])
    raw = np.array([network.run(x, body0, initial).channels[-1].ravel() for x in inputs])
    mean, scale = runner.statistics(raw)
    mean_saved, scale_saved = mean.copy(), scale.copy()
    body = {k: v+.02*rng.standard_normal(v.shape) for k, v in body0.items()}
    head = head0+.01*rng.standard_normal(head0.shape)
    ledger, detail = runner.Ledger(), {}
    value, body_gradient, head_gradient = runner.batch_gradient(network, initial, inputs, labels,
        body, head, body0, head0, mean, scale, runner.Budget(60), ledger, detail)
    forward_calls = 3+3

    def independent_loss(candidate, candidate_head):
        nonlocal forward_calls
        features = []
        for sample in inputs:
            sequence = network.run(sample, candidate, initial)
            features.append(sequence.channels[-1].ravel())
            forward_calls += 1
        z = np.column_stack(((np.array(features)-mean)/scale, np.ones(len(inputs))))
        logits = z@candidate_head
        losses = np.logaddexp.reduce(logits, axis=1)-logits[np.arange(len(labels)), labels]
        return float(np.mean(losses)+np.sum((candidate_head-head0)**2)/256
                     +sum(np.sum((candidate[k]-body0[k])**2) for k in candidate)/2560)

    independent_value = independent_loss(body, head)
    rows = []
    for name in [*sorted(body), 'head']:
        array = head if name == 'head' else body[name]
        gradient = head_gradient if name == 'head' else body_gradient[name]
        for index in np.ndindex(array.shape):
            h = 1e-6*(1+abs(float(array[index])))
            values = []
            for sign in (1, -1):
                candidate = {k: v.copy() for k, v in body.items()}
                candidate_head = head.copy()
                target = candidate_head if name == 'head' else candidate[name]
                target[index] += sign*h
                values.append(independent_loss(candidate, candidate_head))
            numerical = (values[0]-values[1])/(2*h)
            analytical = float(gradient[index])
            absolute = abs(numerical-analytical)
            rows.append(dict(parameter=name, index=list(index), h=h, analytical=analytical,
                             numerical=numerical, absolute=absolute,
                             scaled=absolute/(1+abs(numerical)+abs(analytical))))
    maximum = max(row['scaled'] for row in rows)
    identities = runner.sources(spec)
    checks = dict(
        all_100_coordinates=len(rows) == 100 and sum(v.size for v in body.values()) == 30 and head.size == 70,
        loss_value=abs(value-independent_value) < 2e-12,
        assembled_gradient=maximum < 2e-6,
        fixed_statistics=np.array_equal(mean, mean_saved) and np.array_equal(scale, scale_saved),
        dependencies=all(identities[k] == expected for k, expected in spec['dependencies'].items()),
        head_and_body_nonzero=np.linalg.norm(head_gradient) > 1e-8 and
            all(np.linalg.norm(g) > 1e-8 for g in body_gradient.values()))
    checks = {k: bool(v) for k, v in checks.items()}
    report = dict(schema='hepta.hcsn.fixed-H.phase-pilot-synthetic-qualification.v1',
        status='passed' if all(checks.values()) else 'failed', checks=checks,
        protocol_status=spec['status'], protocol_sha256=runner.sha((HERE/'PROTOCOL.json').read_bytes()),
        scientific_projection_sha256=runner.sha(json.dumps({k: spec[k] for k in
            ('network', 'initialization', 'standardization', 'frozen_ce', 'joint', 'reservoir')},
            sort_keys=True, separators=(',', ':')).encode()),
        source_sha256={**identities, 'fixed_upper_phase_pilot_20261222/qualify_assembly.py':
                        runner.sha(Path(__file__).read_bytes())},
        objective=dict(assembled=value, independent=independent_value),
        max_scaled_gradient_error=maximum, coordinates=rows,
        gradient_norms={**{k: float(np.linalg.norm(g)) for k, g in body_gradient.items()},
                        'head': float(np.linalg.norm(head_gradient))},
        sample=dict(input=inputs.tolist(), labels=labels.tolist(), mean=mean.tolist(), scale=scale.tolist(),
                    initializer_seed=87321, synthetic_input_seed=91527,
                    perturbed_body={k: v.tolist() for k, v in body.items()}, perturbed_head=head.tolist()),
        work=dict(network_forward_calls=forward_calls, neural_reverse_calls=3,
                  real_data_rows_read=0, optimizer_updates=0, fitting_performed=False,
                  measured_analytic_gradient_work=ledger.work),
        wall_seconds=time.perf_counter()-started)
    with args.output.open('x') as handle:
        json.dump(report, handle, indent=2, allow_nan=False)
        handle.write('\n')
    print(json.dumps(dict(status=report['status'], checks=checks,
                         max_scaled_gradient_error=maximum, output=str(args.output))))
    return 0 if report['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
