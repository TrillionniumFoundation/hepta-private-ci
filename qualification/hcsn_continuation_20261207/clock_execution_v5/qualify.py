"""Qualification only; never fits task parameters or generates held-out seeds."""
import argparse
import copy
import hashlib
import json
import platform
import sys
import time
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent


def scaled_error(a, b):
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    if not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ArithmeticError('nonfinite comparison')
    return float(np.max(abs(a-b)/(1+abs(b))))


def source_hashes(renewal_root):
    names = ['THEORY.md', 'PROTOCOL.md', 'DESIGN_SEAL.json', 'model.py', 'data.py',
             'analytic_head.py', 'qualify.py', 'run_task.py', 'archive_verify.py']
    own = {n: hashlib.sha256((HERE/n).read_bytes()).hexdigest() for n in names}
    primitive = {n: hashlib.sha256((renewal_root/n).read_bytes()).hexdigest()
                 for n in ['torch_renewal.py', 'PROTOCOL.md']}
    design = json.loads((HERE/'DESIGN_SEAL.json').read_text())
    if any(own[n] != h for n,h in design['sha256'].items()):
        raise ValueError('design changed after design seal')
    return {'source': own, 'primitive': primitive}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--renewal-root', type=Path, default=HERE.parent/'renewal_accelerator')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--device', default='cpu')
    args = parser.parse_args()
    sys.path.insert(0, str(args.renewal_root.resolve()))
    from model import OrbitNetwork, ARMS, SLICES, PARAMETER_COUNT, CLOCK_MIN, CLOCK_MAX
    from data import population
    from analytic_head import fit
    torch.set_num_threads(1)
    torch.set_float32_matmul_precision('highest')
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    device = torch.device(args.device)
    if device.type == 'cuda' and not torch.cuda.is_available():
        raise RuntimeError('CUDA qualification requested but unavailable')
    args.output.mkdir(parents=True, exist_ok=False)
    seal = source_hashes(args.renewal_root)
    (args.output/'SOURCE_SEAL.json').write_text(json.dumps(seal, indent=2)+'\n')
    report = {'device': str(device), 'torch': torch.__version__, 'numpy': np.__version__,
              'python': platform.python_version(), 'source_hashes': seal,
              'task_fit_executed': False, 'heldout_generated': False, 'rows': []}
    report['arithmetic'] = {'float32_matmul_precision':'highest','allow_tf32':False}
    if device.type == 'cuda':
        report['cuda_device'] = torch.cuda.get_device_name(device)
    arrays = {}
    start = time.perf_counter()
    try:
        pop = population(880101, 2)
        x = torch.tensor(pop['inputs'][:, :8], dtype=torch.float64, device=device)
        y = torch.tensor(pop['target'], dtype=torch.float64, device=device)
        for arm in ARMS:
            net = OrbitNetwork(arm, seed=880103, dtype=torch.float64).to(device)
            if sum(p.numel() for p in net.parameters()) != PARAMETER_COUNT:
                raise AssertionError('121-parameter budget not satisfied')
            initial = net.parameters_flat.detach().clone()
            def loss():
                out = net(x, validate=False)['prediction']
                return .5*((out-y)**2).mean()
            analytic = torch.autograd.grad(loss(), net.parameters_flat)[0].detach().cpu().numpy()
            numerical = np.empty(PARAMETER_COUNT)
            for index in range(PARAMETER_COUNT):
                delta = 1e-5*(1+abs(float(initial[index].detach().cpu())))
                with torch.no_grad():
                    net.parameters_flat.copy_(initial)
                    net.parameters_flat[index] += delta
                    plus = float(loss().detach().cpu())
                    net.parameters_flat.copy_(initial)
                    net.parameters_flat[index] -= delta
                    minus = float(loss().detach().cpu())
                    numerical[index] = (plus-minus)/(2*delta)
            with torch.no_grad():
                net.parameters_flat.copy_(initial)
            fd_error = scaled_error(analytic, numerical)
            arrays[arm+'__analytic'] = analytic
            arrays[arm+'__finite_difference'] = numerical
            # A distinct full-length directional qualification.
            pfull = population(880107, 2)
            xf = torch.tensor(pfull['inputs'], dtype=torch.float64, device=device)
            yf = torch.tensor(pfull['target'], dtype=torch.float64, device=device)
            direction = np.random.default_rng(880107).normal(size=PARAMETER_COUNT)
            direction /= np.linalg.norm(direction)
            d = torch.tensor(direction, dtype=torch.float64, device=device)
            fullout = net(xf, diagnostics=True)
            fullgrad = torch.autograd.grad(.5*((fullout['prediction']-yf)**2).mean(), net.parameters_flat)[0]
            analytic_direction = float((fullgrad*d).sum().detach().cpu())
            with torch.no_grad():
                net.parameters_flat.copy_(initial+1e-5*d)
                plus = float((.5*((net(xf, validate=False)['prediction']-yf)**2).mean()).cpu())
                net.parameters_flat.copy_(initial-1e-5*d)
                minus = float((.5*((net(xf, validate=False)['prediction']-yf)**2).mean()).cpu())
                net.parameters_flat.copy_(initial)
            direction_error = scaled_error(analytic_direction, (plus-minus)/2e-5)
            gate_gradients, gauge_error = None, 0.
            if arm != 'tanh_rnn':
                ga = torch.ones((), dtype=torch.float64, device=device, requires_grad=True)
                gs = torch.ones((), dtype=torch.float64, device=device, requires_grad=True)
                gated = net(xf, gates=(ga,gs), validate=False)['prediction']
                gate_gradients = [float(v.detach().cpu()) for v in torch.autograd.grad((gated*torch.tensor([.7,-.2],dtype=torch.float64,device=device)).sum(), (ga,gs))]
                base = net(xf, diagnostics=True, validate=False)
                base_gradient = torch.autograd.grad(base['prediction'].sum(), net.parameters_flat)[0]
                for beta in (.10, 0.):
                    net.physical_beta.fill_(beta)
                    changed = net(xf, diagnostics=True, validate=False)
                    changed_gradient = torch.autograd.grad(changed['prediction'].sum(), net.parameters_flat)[0]
                    for key in ('prediction','features','final_state'):
                        if not torch.equal(base[key], changed[key]):
                            raise AssertionError('gauge changed task computation')
                    if not torch.equal(base_gradient, changed_gradient):
                        raise AssertionError('gauge changed parameter derivative')
                net.physical_beta.fill_(.05)
            # Same rounded inputs and parameters for native FP32 vs FP64.
            low = OrbitNetwork(arm, seed=880103, dtype=torch.float32).to(device)
            high = copy.deepcopy(low).to(dtype=torch.float64)
            xlow = xf.to(torch.float32)
            out32 = low(xlow, diagnostics=True)
            out64 = high(xlow.double(), diagnostics=True)
            grad32 = torch.autograd.grad(out32['prediction'].sum(), low.parameters_flat)[0]
            grad64 = torch.autograd.grad(out64['prediction'].sum(), high.parameters_flat)[0]
            precision = max(scaled_error(out32['prediction'].detach().cpu(), out64['prediction'].detach().cpu()),
                            scaled_error(grad32.detach().cpu(), grad64.detach().cpu()))
            invariant = max(float(out32['state_bound_error'].detach().cpu()),
                            float(out32.get('mass_error', torch.tensor(0.)).detach().cpu()),
                            float(out32.get('probability_error', torch.tensor(0.)).detach().cpu()))
            if arm != 'tanh_rnn':
                clocks = out32['final_state'][:, :4]
                invariant = max(invariant, float(torch.clamp(CLOCK_MIN-clocks, min=0).max().detach().cpu()),
                                float(torch.clamp(clocks-CLOCK_MAX, min=0).max().detach().cpu()))
            open_loop_errors = {}
            for dtype in (torch.float64, torch.float32):
                held = OrbitNetwork(arm, seed=880103, dtype=dtype).to(device)
                with torch.no_grad():
                    held.parameters_flat[SLICES['input']].zero_()
                    held.parameters_flat[SLICES['recurrent']].zero_()
                    held.parameters_flat[SLICES['bias']].copy_(torch.linspace(-.5,.5,8,dtype=dtype,device=device))
                    states = [held(torch.zeros((1,int(round(1/dt)),5),dtype=dtype,device=device),dt=dt)['final_state']
                              for dt in (.025,.0125,.00625)]
                open_loop_errors[str(dtype)] = max(float((v-states[0]).abs().max().cpu()) for v in states[1:])
            rejected = 0
            invalid = [(torch.zeros((1,51,5),dtype=torch.float64,device=device),.025),
                       (torch.zeros((1,2,4),dtype=torch.float64,device=device),.025),
                       (torch.zeros((1,2,5),dtype=torch.float32,device=device),.025),
                       (torch.full((1,2,5),float('nan'),dtype=torch.float64,device=device),.025),
                       (torch.zeros((1,2,5),dtype=torch.float64,device=device),-.025)]
            for bad, dt in invalid:
                try:
                    net(bad,dt=dt)
                except (ValueError,TypeError):
                    rejected += 1
            row = {'arm':arm,'parameter_count':PARAMETER_COUNT,'logical_state_size':8,
                   'all_coordinate_fd_scaled_error':fd_error,'full_direction_scaled_error':direction_error,
                   'native_fp32_scaled_error':precision,'invariant_error':invariant,
                   'gate_gradients':gate_gradients,'gauge_error':gauge_error,
                   'open_loop_subdivision_errors':open_loop_errors,'domain_rejections':rejected}
            row['pass'] = bool(fd_error<5e-5 and direction_error<5e-5 and precision<1e-3 and invariant<2e-5
                               and (gate_gradients is None or min(abs(v) for v in gate_gradients)>1e-9)
                               and open_loop_errors['torch.float32']<2e-6
                               and open_loop_errors['torch.float64']<2e-12 and rejected==5)
            report['rows'].append(row)
            print(json.dumps(row), flush=True)
        # Independent elementary checks of the analytic constrained head.
        design = np.array([[-1.,0.],[1.,0.],[0.,-1.],[0.,1.]])
        head = fit(design, 3*design[:,0], 1.)
        constant = fit(np.zeros((4,2)), np.ones(4)*2, 10.)
        report['head_checks'] = {'active_cap_coefficient_error':float(np.linalg.norm(head['coefficients']-np.array([1.,0.]))),
                                'active_cap_stationarity':head['stationarity_norm'],
                                'constant_intercept_error':abs(constant['intercept']-2.),
                                'constant_coefficient_norm':constant['raw_norm']}
        report['all_pass'] = all(r['pass'] for r in report['rows']) and max(report['head_checks'].values())<1e-10
    except Exception as error:
        report['all_pass'] = False
        report['error'] = type(error).__name__+': '+str(error)
    report['seconds'] = time.perf_counter()-start
    np.savez_compressed(args.output/'qualification_arrays.npz', **arrays)
    (args.output/'QUALIFICATION.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps({k:report[k] for k in ('all_pass','seconds','error') if k in report}), flush=True)
    if not report['all_pass']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
