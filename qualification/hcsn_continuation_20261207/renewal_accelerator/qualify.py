"""Source-coupled CPU/CUDA qualification; independent existing NumPy reference."""
import argparse
import hashlib
import importlib
import json
import platform
import sys
import time
from pathlib import Path

import numpy as np
import torch

from torch_renewal import TorchFiniteRenewal, INPUTS, OUTPUTS


HERE = Path(__file__).resolve().parent


def scaled_error(actual, expected):
    a, b = np.asarray(actual, dtype=float), np.asarray(expected, dtype=float)
    if not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ArithmeticError('nonfinite value or derivative in reference comparison')
    return float(np.max(np.abs(a-b)/(1+np.abs(b))))


def cases(rng):
    yield 'scalar', dict(time=.8, margin=.3, mu=-.25, sigma=.65, reset_margin=.45, delay=.2)
    yield 'broadcast', dict(time=np.array([[0., .19, .4, .8, 1.6, 2.5]]),
        margin=np.array([[.08], [.3], [.9]]), mu=np.array([[-.5], [0.], [.45]]),
        sigma=np.array([[.35, .5, .6, .7, .8, .9]]), reset_margin=.3, delay=.2)
    yield 'integer_delay_transitions', dict(
        time=np.array([.4-1e-7, .4, .4+1e-7, .6-1e-8, .6, .6+1e-8]),
        margin=.05, mu=-.1, sigma=1.1, reset_margin=.08, delay=.2)
    yield 'tails', dict(time=np.array([.005, .1, .001, .5]),
        margin=np.array([.02, .04, 1.7, 2.]), mu=np.array([-2., -1.5, .75, 2.]),
        sigma=np.array([.1, .2, .25, .1]), reset_margin=.02, delay=.05)
    yield 'random_128', dict(time=rng.uniform(.01, 3.19, 128),
        margin=rng.uniform(.025, 1.5, 128), mu=rng.uniform(-1., 1., 128),
        sigma=rng.uniform(.15, 1.4, 128), reset_margin=rng.uniform(.05, 1., 128),
        delay=rng.uniform(.07, .5, 128))


def qualify_device(device, reference):
    records = []
    for dtype in (torch.float64, torch.float32):
        npdtype = np.float64 if dtype == torch.float64 else np.float32
        model = TorchFiniteRenewal().to(device)
        rng = np.random.default_rng(717811)
        for name, params in cases(rng):
            arrays = {k: np.asarray(params[k], dtype=npdtype) for k in INPUTS}
            # Compare to FP64 reference at exactly the publicly rounded inputs.
            tape = reference.FiniteRenewalOperator(np.float64, max_terms=64).evaluate(**arrays)
            values = tuple(torch.tensor(arrays[k], dtype=dtype, device=device, requires_grad=True) for k in INPUTS)
            model.validate_inputs(*values)
            fn = lambda *v: model.packed(*v, validate=False)
            directions_np = {k: np.asarray(rng.normal(size=arrays[k].shape), dtype=npdtype) for k in INPUTS}
            directions = tuple(torch.tensor(directions_np[k], dtype=dtype, device=device) for k in INPUTS)
            output, jvp = torch.autograd.functional.jvp(fn, values, directions, create_graph=False)
            cot = np.asarray(rng.normal(size=(*tape.shape, 4)), dtype=npdtype)
            actual = fn(*values)
            vjp = torch.autograd.grad((actual*torch.tensor(cot, dtype=dtype, device=device)).sum(), values)
            expected = np.stack([tape.channels.as_dict()[k] for k in OUTPUTS], axis=-1)
            expected_jvp = np.stack([tape.jvp(directions_np).as_dict()[k] for k in OUTPUTS], axis=-1)
            expected_vjp = tape.vjp({k: cot[..., i] for i, k in enumerate(OUTPUTS)})
            forward_error = scaled_error(output.detach().cpu().numpy(), expected)
            jvp_error = scaled_error(jvp.detach().cpu().numpy(), expected_jvp)
            vjp_error = max(scaled_error(v.detach().cpu().numpy(), expected_vjp[k]) for k, v in zip(INPUTS, vjp))
            mass_error = float((actual[..., 2]+actual[..., 3]-1).abs().max().detach().cpu())
            derivative_mass_error = float((jvp[..., 2]+jvp[..., 3]).abs().max().detach().cpu())
            out_np = actual.detach().cpu().numpy()
            probability_error = max(float(np.maximum(-out_np[..., 2:], 0).max()),
                                    float(np.maximum(out_np[..., 2:]-1, 0).max()))
            records.append(dict(device=str(device), dtype=str(dtype), case=name,
                shape=list(tape.shape), forward_scaled_error=forward_error,
                jvp_scaled_error=jvp_error, vjp_scaled_error=vjp_error,
                mass_error=mass_error, derivative_mass_error=derivative_mass_error,
                probability_violation=probability_error))
    gradchecks = []
    for at_transition in (False, True):
        args = [.4 if at_transition else .37, .13, -.25, .7, .16, .2]
        values = tuple(torch.tensor(v, dtype=torch.float64, device=device, requires_grad=True) for v in args)
        module = TorchFiniteRenewal().to(device)
        passed = bool(torch.autograd.gradcheck(lambda *v: module.packed(*v, validate=False), values,
            eps=1e-6, atol=3e-6, rtol=3e-4, raise_exception=True, check_undefined_grad=True))
        gradchecks.append({'device': str(device), 'integer_delay_transition': at_transition, 'pass': passed})
    return records, gradchecks


def domain_checks(device):
    model = TorchFiniteRenewal().to(device)
    base = dict(time=.4, margin=.3, mu=-.2, sigma=.7, reset_margin=.5, delay=.1)
    rejected = []
    for key, value in [('time', -1.), ('time', 3.21), ('margin', 0.), ('sigma', 0.),
                       ('mu', 2.01), ('reset_margin', 0.), ('delay', 0.), ('time', float('nan'))]:
        vals = dict(base, **{key:value})
        try:
            model(*(torch.tensor(vals[k], dtype=torch.float64, device=device) for k in INPUTS))
        except (ValueError, TypeError):
            rejected.append(key+':'+str(value))
    try:
        TorchFiniteRenewal(max_terms=63)
    except ValueError:
        rejected.append('insufficient_fixed_term_cap')
    return {'device': str(device), 'rejected': rejected, 'expected': 9}


def synchronize(device):
    if device.type == 'cuda':
        torch.cuda.synchronize(device)


def benchmark(device, batches, repeats, warmup):
    rows = []
    model = TorchFiniteRenewal().to(device)
    rng = np.random.default_rng(717823)
    for dtype in (torch.float32, torch.float64):
        for batch in batches:
            # Independent active-point tuples; parameter shapes are all [batch].
            values = tuple(torch.tensor(a, dtype=dtype, device=device, requires_grad=True) for a in (
                rng.uniform(.05, 2.4, batch), rng.uniform(.08, .9, batch),
                rng.uniform(-.6, .6, batch), rng.uniform(.3, .9, batch),
                rng.uniform(.1, .6, batch), rng.uniform(.08, .3, batch)))
            model.validate_inputs(*values)
            cot = torch.tensor([.3, .2, .1, -.05], dtype=dtype, device=device)
            def forward():
                with torch.no_grad():
                    return model.packed(*values, validate=False)
            def forward_backward():
                for v in values:
                    v.grad = None
                result = model.packed(*values, validate=False)
                (result*cot).mean().backward()
                return result
            for mode, operation in [('forward', forward), ('forward_backward', forward_backward)]:
                for _ in range(warmup):
                    operation()
                synchronize(device)
                base_memory = None
                if device.type == 'cuda':
                    base_memory = torch.cuda.memory_allocated(device)
                    torch.cuda.reset_peak_memory_stats(device)
                times = []
                for _ in range(repeats):
                    synchronize(device)
                    start = time.perf_counter()
                    result = operation()
                    synchronize(device)
                    times.append(time.perf_counter()-start)
                    if not bool(torch.isfinite(result).all()):
                        raise ArithmeticError('nonfinite timed result')
                peak = None if device.type != 'cuda' else torch.cuda.max_memory_allocated(device)-base_memory
                rows.append(dict(device=str(device), dtype=str(dtype), batch=batch,
                    max_terms=model.max_terms, mode=mode, repeats=repeats, warmup=warmup,
                    seconds=times, median_seconds=float(np.median(times)),
                    tuples_per_second=float(batch/np.median(times)),
                    incremental_peak_allocated_bytes=peak,
                    timing_scope='resident input; synchronized forward or forward+backward; '
                                 'host validation and transfers excluded'))
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--reference-root', type=Path, required=True,
        help='directory containing the original finite_flow_grad.py and finite_renewal.py')
    parser.add_argument('--output-dir', type=Path, default=HERE/'results')
    parser.add_argument('--devices', default='cpu,cuda')
    parser.add_argument('--require-cuda', action='store_true')
    parser.add_argument('--batch-sizes', default='256,4096,16384')
    parser.add_argument('--repeats', type=int, default=5)
    parser.add_argument('--warmup', type=int, default=2)
    parser.add_argument('--torch-threads', type=int, default=1)
    args = parser.parse_args()
    if args.repeats < 1 or args.warmup < 0 or args.torch_threads < 1:
        parser.error('positive repetitions/threads and nonnegative warmup required')
    torch.set_num_threads(args.torch_threads)
    sys.path.insert(0, str(args.reference_root.resolve()))
    reference = importlib.import_module('finite_flow_grad')
    args.output_dir.mkdir(parents=True, exist_ok=True)
    report = {'python': platform.python_version(), 'numpy': np.__version__,
              'torch': torch.__version__, 'torch_cuda': torch.version.cuda,
              'cuda_available': torch.cuda.is_available(), 'torch_threads': torch.get_num_threads(),
              'source_sha256': {p.name:hashlib.sha256(p.read_bytes()).hexdigest()
                 for p in (HERE/'torch_renewal.py', HERE/'qualify.py', HERE/'PROTOCOL.md')},
              'reference_sha256': {n:hashlib.sha256((args.reference_root/n).read_bytes()).hexdigest()
                 for n in ('finite_flow_grad.py', 'finite_renewal.py', 'reset_operator.py')},
              'qualification': [], 'gradchecks': [], 'domain_checks': [], 'benchmarks': [], 'skipped': []}
    if torch.cuda.is_available():
        report['cuda_device'] = torch.cuda.get_device_name(0)
    start = time.perf_counter()
    try:
        if args.require_cuda and not torch.cuda.is_available():
            raise RuntimeError('CUDA required but unavailable; no accelerator result claimed')
        for label in args.devices.split(','):
            device = torch.device(label.strip())
            if device.type == 'cuda' and not torch.cuda.is_available():
                report['skipped'].append('cuda unavailable')
                continue
            q, g = qualify_device(device, reference)
            report['qualification'].extend(q)
            report['gradchecks'].extend(g)
            report['domain_checks'].append(domain_checks(device))
            report['benchmarks'].extend(benchmark(device, [int(v) for v in args.batch_sizes.split(',')],
                                                   args.repeats, args.warmup))
            print(json.dumps({'finished_device': str(device), 'qualification_rows': len(q)}, allow_nan=False), flush=True)
        timing_index = {(r['device'], r['dtype'], r['batch'], r['mode']):r['median_seconds']
                        for r in report['benchmarks']}
        report['measured_cpu_to_cuda_ratios'] = [
            {'dtype':dtype, 'batch':batch, 'mode':mode,
             'cpu_seconds_divided_by_cuda_seconds':seconds/timing_index[('cuda',dtype,batch,mode)]}
            for (device,dtype,batch,mode),seconds in timing_index.items()
            if device=='cpu' and ('cuda',dtype,batch,mode) in timing_index]
        gates = {'fp64_value_and_derivatives': all(max(r['forward_scaled_error'], r['jvp_scaled_error'],
                    r['vjp_scaled_error']) < 2e-8 for r in report['qualification'] if r['dtype']=='torch.float64'),
                 'fp32_value_and_derivatives': all(max(r['forward_scaled_error'], r['jvp_scaled_error'],
                    r['vjp_scaled_error']) < 8e-4 for r in report['qualification'] if r['dtype']=='torch.float32'),
                 'probability_and_mass': all(max(r['mass_error'], r['derivative_mass_error'],
                    r['probability_violation']) < 2e-5 for r in report['qualification']),
                 'independent_gradcheck': all(r['pass'] for r in report['gradchecks']),
                 'domain_rejections': all(len(r['rejected'])==r['expected'] for r in report['domain_checks']),
                 'nonempty_qualification': bool(report['qualification'])}
        report['gates'], report['all_pass'] = gates, all(gates.values())
    except Exception as error:
        report['all_pass'] = False
        report['error'] = type(error).__name__+': '+str(error)
    report['seconds'] = time.perf_counter()-start
    (args.output_dir/'qualification.json').write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    print(json.dumps({k:report[k] for k in ('all_pass', 'seconds', 'gates', 'error') if k in report}, allow_nan=False), flush=True)
    if not report['all_pass']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
