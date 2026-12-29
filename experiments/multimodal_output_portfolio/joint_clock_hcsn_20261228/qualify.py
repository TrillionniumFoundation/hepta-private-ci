"""Synthetic numerical contracts for simultaneous HCSN service allocation."""
import hashlib
import json
import math
from pathlib import Path
import platform
import time

import torch

from .model import JointClockPortfolio, joint_feature_cost, finite_input_root_cost
from tools.hcsn.direct_stem_20261227.upstream.model import channels


DIRECTORY = Path(__file__).resolve().parent


def identity(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def data(dimension=3):
    generator = torch.Generator().manual_seed(281602)
    latent = torch.randn(15, 3, dtype=torch.float64, generator=generator)
    projection = torch.randn(4, 3, dimension, dtype=torch.float64, generator=generator)
    features = torch.tanh(torch.einsum('bi,mid->bmd', latent, projection))
    masks = torch.tensor([[bool(bits & (1 << mode)) for mode in range(4)]
                          for bits in range(1, 16)], dtype=torch.bool)
    return features, masks


def matrix_reference(model, features, masks):
    """Independent augmented matrix exponential for the triangular ODE."""
    context, state = model.encode(features, masks)
    cap = model.service_budget/model.horizon
    remaining = features.new_full((len(features),), model.service_budget)
    idle = features.new_zeros(len(features))
    states, shares = [state], []
    for step in range(model.horizon):
        inputs = model.state_features(context, state, masks, step, remaining)
        allocation = (inputs @ model.actor.weight.T+model.actor.bias).softmax(-1)
        updated = []
        for mode in range(4):
            layer = model.rates[mode]
            drive, clock = (inputs @ layer.weight.T+layer.bias).chunk(2, -1)
            call, put, hit = channels(.825-drive)
            duration = cap*allocation[:, mode:mode+1]*(.05+.75*torch.sigmoid(clock))
            matrix = features.new_zeros((len(features), model.width, 3, 3))
            matrix[..., 0, 0] = -.75
            matrix[..., 0, 1] = .75*.25*hit
            matrix[..., 0, 2] = .75*(3*call+9*put)/16
            matrix[..., 1, 1] = -(.5+hit)
            matrix[..., 1, 2] = .5
            vector = torch.cat((state[:, mode].transpose(1, 2),
                                torch.ones_like(state[:, mode, 0, :, None])), -1)
            result = torch.matrix_exp(matrix*duration[..., None, None]) @ vector[..., None]
            updated.append(result[..., :2, 0].transpose(1, 2))
        state = torch.stack(updated, 1)
        idle = idle+allocation[:, 4]
        remaining = cap*((model.horizon-step-1)+idle)
        states.append(state)
        shares.append(allocation)
    return torch.stack(states, 1), torch.stack(shares, 1)


def structural_checks():
    features, masks = data()
    records = []
    for horizon, budget in [(1, 8.0), (5, 1.0), (64, .25)]:
        model = JointClockPortfolio(3, width=3, horizon=horizon, service_budget=budget).double()
        with torch.no_grad():
            actual = model(features, masks)
            reference, reference_shares = matrix_reference(model, features, masks)
            state_error = float((actual.states-reference).abs().max())
            share_error = float((actual.allocations-reference_shares).abs().max())
            ledger_error = float((actual.remaining_service[:, -1]+actual.spent_service-budget).abs().max())
            assert state_error < 2e-12 and share_error < 2e-12 and ledger_error < 2e-12
            assert float(actual.states.min()) >= 0 and float(actual.states.max()) <= 1
            assert float(actual.remaining_service.min()) >= 0
            assert float(actual.remaining_service.max()) <= budget*(1+2e-14)
            assert bool((actual.remaining_service[:, 1:] <= actual.remaining_service[:, :-1]+2e-14).all())
            for replacement in [float('nan'), 1e6]:
                altered = features.clone()
                altered[~masks] = replacement
                alternate = model(altered, masks)
                for name in ('predictions', 'states', 'allocations', 'remaining_service'):
                    assert torch.equal(getattr(actual, name), getattr(alternate, name))
            idle = features.new_zeros((len(features), horizon, 5)); idle[:, :, 4] = 1
            idle_run = model(features, masks, forced_allocations=idle)
            assert torch.equal(idle_run.states, idle_run.states[:, :1].expand_as(idle_run.states))
            assert bool((idle_run.spent_service == 0).all())
            one = features.new_zeros((len(features), horizon, 5)); one[:, :, 0] = 1
            one_run = model(features, masks, forced_allocations=one)
            assert torch.equal(one_run.states[:, :, 1:], one_run.states[:, :1, 1:].expand_as(one_run.states[:, :, 1:]))
            assert float((one_run.spent_service-budget).abs().max()) < 2e-12
            records.append({'horizon':horizon, 'service_budget':budget, 'masks':15,
                            'max_matrix_exp_state_error':state_error,
                            'max_matrix_exp_allocation_error':share_error,
                            'max_ledger_residual':ledger_error,
                            'state_minimum':float(actual.states.min()), 'state_maximum':float(actual.states.max()),
                            'hidden_nan_and_large_replacement_invariant':True,
                            'idle_identity_and_onehot_unchanged_modes':True})
    # Bad declarations must not be silently projected into a different contract.
    rejected = 0
    model = JointClockPortfolio(3, width=3, horizon=2).double()
    for kind in ('empty_mask', 'observed_nan', 'invalid_simplex', 'negative_share'):
        bad_features, bad_mask = features.clone(), masks.clone()
        allocation = features.new_full((15, 2, 5), .2)
        if kind == 'empty_mask': bad_mask[0] = False
        if kind == 'observed_nan': bad_features[0, 0, 0] = float('nan')
        if kind == 'invalid_simplex': allocation[0, 0, 0] = .4
        if kind == 'negative_share': allocation[0, 0, 0] = -.1
        try:
            model(bad_features, bad_mask, forced_allocations=allocation)
        except ValueError:
            rejected += 1
        else:
            raise AssertionError(kind)
    numerical_rejections = []
    probes = {
        'python_cap_underflow':lambda:JointClockPortfolio(3, horizon=4, service_budget=math.ulp(0.0)),
        'f32_cap_subnormal':lambda:JointClockPortfolio(3, horizon=64, service_budget=8e-38)(features.float(), masks),
    }
    tiny_allocation = features.new_zeros((15, 2, 5))
    tiny_allocation[:, :, 0] = 1e-320
    tiny_allocation[:, :, 4] = 1
    probes['allocated_service_subnormal'] = lambda:model(features, masks, forced_allocations=tiny_allocation)
    for name, probe in probes.items():
        try:
            probe()
        except (ValueError, ArithmeticError):
            numerical_rejections.append(name)
        else:
            raise AssertionError(name)
    try:
        huge_mean = finite_input_root_cost(torch.tensor([1.7e308, 1.7e308], dtype=torch.float64), 0)
    except ArithmeticError:
        mean_probe = 'explicit_rejection'
    else:
        assert math.isfinite(float(huge_mean)) and math.isclose(float(huge_mean), 1.7e308, rel_tol=1e-14)
        mean_probe = 'finite_result'
    return {'profiles':records, 'invalid_contracts_rejected':rejected,
            'numerical_contract_rejections':numerical_rejections, 'large_eta_zero_reduction':mean_probe}


def gradient_checks():
    features, masks = data()
    model = JointClockPortfolio(3, width=3, horizon=3, seed=281603).double()
    targets = features.detach().clone()
    target_mask = torch.ones_like(masks)
    named = list(model.named_parameters())
    generator = torch.Generator().manual_seed(281604)
    directions = []
    for _, parameter in named:
        direction = torch.randn(parameter.shape, generator=generator, dtype=torch.float64)
        directions.append(direction/torch.linalg.vector_norm(direction))
    def objective(eta, inputs=features, forced=None):
        run = model(inputs, masks, forced_allocations=forced)
        cost = joint_feature_cost(run, targets, target_mask, service_price=.07)
        return finite_input_root_cost(cost, eta)
    records = []
    for eta in (0.0, 1e-8, 1.0):
        value = objective(eta)
        gradients = torch.autograd.grad(value, [p for _, p in named])
        details = []
        for (name, parameter), direction, gradient in zip(named, directions, gradients):
            exact = float((gradient*direction).sum())
            before = parameter.detach().clone()
            epsilon = 2e-5
            values = []
            with torch.no_grad():
                for scale in (-2, -1, 1, 2):
                    parameter.copy_(before+scale*epsilon*direction)
                    values.append(float(objective(eta)))
                parameter.copy_(before)
            difference = (values[0]-8*values[1]+8*values[2]-values[3])/(12*epsilon)
            error = abs(exact-difference)
            assert error < 2e-8+2e-6*abs(exact), (eta, name, exact, difference)
            details.append({'parameter':name, 'directional_autograd':exact,
                            'five_point_difference':difference, 'absolute_error':error,
                            'gradient_norm':float(torch.linalg.vector_norm(gradient))})
        records.append({'eta':eta, 'finite_input_root_cost':float(value.detach()),
                        'parameter_tensors':len(named), 'directions_checked':len(details),
                        'maximum_absolute_error':max(d['absolute_error'] for d in details),
                        'directions':details})
    inputs = features.clone().requires_grad_()
    input_gradient, = torch.autograd.grad(objective(1.0, inputs), inputs)
    hidden_gradient = float(input_gradient[~masks].abs().max())
    assert hidden_gradient == 0
    full = model(features, masks)
    # Same realized allocations and predictions, but a deliberately wrong derivative.
    frozen = full.allocations.detach()
    correct_gradient = torch.autograd.grad(objective(1.0), [p for _, p in named])
    incorrect_gradient = torch.autograd.grad(objective(1.0, forced=frozen),
                                             [p for _, p in named], allow_unused=True)
    with torch.no_grad():
        same_prediction = model(features, masks, forced_allocations=frozen).predictions
    assert torch.equal(full.predictions.detach(), same_prediction)
    actor_indices = [i for i, (name, _) in enumerate(named) if name.startswith('actor.')]
    assert all(incorrect_gradient[i] is None for i in actor_indices)
    actor_norm = math.sqrt(sum(float(correct_gradient[i].square().sum()) for i in actor_indices))
    assert actor_norm > 1e-10
    return {'finite_difference':records, 'hidden_input_gradient_maximum':hidden_gradient,
            'detached_allocation_ablation':{'identical_forward_predictions':True,
                'correct_actor_gradient_norm':actor_norm, 'incorrect_actor_gradient_absent':True}}


def simultaneous_calibration():
    """Pinned renewal analytic example with a joint terminal target."""
    model = JointClockPortfolio(1, width=1, horizon=1, seed=281605).double()
    with torch.no_grad():
        for parameter in model.parameters(): parameter.zero_()
        initial = torch.tensor([.25, 4/9]*4, dtype=torch.float64)
        model.initializer.bias.copy_(torch.logit(initial))
        for layer in model.rates: layer.bias.copy_(torch.tensor([.825, 0.0], dtype=torch.float64))
        for layer in model.readouts: layer.weight[0, 0] = 1
        interior = torch.tensor([.2475]*4+[.01], dtype=torch.float64)
        model.actor.bias.copy_(interior.log())
    features = torch.zeros((1, 4, 1), dtype=torch.float64)
    masks = torch.tensor([[True, False, False, False]])
    target_boundary = 91/144-(55/144)*math.exp(-(.75)*(.425)*(.25))
    targets = torch.full_like(features, target_boundary)
    def cost(allocation=None):
        forced = None if allocation is None else torch.tensor(allocation, dtype=torch.float64).reshape(1, 1, 5)
        run = model(features, masks, forced_allocations=forced)
        value = float(joint_feature_cost(run, targets, torch.ones_like(masks), service_price=0).detach()[0])
        return value, run
    balanced, balanced_run = cost([.25, .25, .25, .25, 0])
    endpoints = [cost([float(m == mode) for m in range(5)])[0] for mode in range(4)]
    finite_softmax, interior_run = cost()
    assert balanced < 1e-28 and min(endpoints) > 1e-6
    assert finite_softmax < min(endpoints) and float(interior_run.allocations.min()) > 0
    expected_boundary = 91/144-(55/144)*math.exp(-(.75)*(.425)*(.2475))
    analytic_error = float((interior_run.predictions-expected_boundary).abs().max())
    assert analytic_error < 2e-14
    return {'scope':'Synthetic exact renewal calibration, not natural output quality or empirical portfolio optimality',
            'initial_boundary':.25, 'initial_ready':4/9, 'drive':.825, 'time_pre':0,
            'target_boundary':target_boundary, 'relative_face_interior_allocation':[.25]*4+[0],
            'relative_face_interior_cost':balanced, 'onehot_costs':endpoints,
            'random_onehot_equal_cost':sum(endpoints)/4,
            'finite_five_softmax_allocation':interior_run.allocations.detach().tolist()[0][0],
            'finite_five_softmax_cost':finite_softmax, 'finite_softmax_analytic_state_error':analytic_error,
            'balanced_spent_service':float(balanced_run.spent_service.detach()[0]),
            'finite_softmax_spent_service':float(interior_run.spent_service.detach()[0])}


def finite_input_training():
    """Small full finite-input optimization, retaining every measured iterate."""
    features, masks = data()
    target_mask = torch.ones_like(masks)
    records = []
    for seed in (281606, 281607):
        model = JointClockPortfolio(3, width=4, horizon=4, seed=seed).double()
        optimizer = torch.optim.SGD(model.parameters(), lr=.05)
        history, gradient_counts = [], []
        started = time.perf_counter()
        for step in range(26):
            run = model(features, masks)
            cost = joint_feature_cost(run, features, target_mask, service_price=.07)
            loss = finite_input_root_cost(cost, 1.0)
            history.append({'step':step, 'root_cost':float(loss.detach()),
                            'mean_service_spent':float(run.spent_service.detach().mean())})
            if step == 25:
                break
            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            parameters = list(model.parameters())
            assert all(p.grad is not None and bool(torch.isfinite(p.grad).all()) for p in parameters)
            gradient_counts.append(sum(p.grad is not None for p in parameters))
            optimizer.step()
        records.append({'seed':seed, 'uniform_input_count':15, 'update_count':25,
                        'optimizer':{'name':'SGD','learning_rate':.05,'momentum':0,'weight_decay':0},
                        'objective_eta':1.0,'service_price':.07,
                        'parameter_tensor_count':len(list(model.parameters())),
                        'gradient_tensor_counts':gradient_counts, 'history':history,
                        'final_cost_improved':history[-1]['root_cost'] < history[0]['root_cost'],
                        'root_cost_increases':sum(b['root_cost'] > a['root_cost']
                                                  for a,b in zip(history,history[1:])),
                        'elapsed_seconds':time.perf_counter()-started})
    return {'scope':'Optimize the declared 15 synthetic training inputs; no held-out or natural-model efficacy claim',
            'runs':records}


def main():
    torch.set_num_threads(1)
    start = time.perf_counter()
    root = DIRECTORY.parents[2]
    source = {name:identity(DIRECTORY/name) for name in ('model.py','qualify.py')}
    dependencies = {path:identity(root/path) for path in (
        'tools/hcsn/direct_stem_20261227/upstream/model.py',
        'tools/hcsn/direct_stem_20261227/upstream/config.py')}
    result = {'schema':'hepta.joint-clock-hcsn.qualification.v1',
              'scope':'Simultaneous deterministic HCSN features with a service simplex and fixed finite input law',
              'source_sha256':source, 'dependency_sha256':dependencies,
              'runtime':{'python':platform.python_version(),'torch':str(torch.__version__),
                         'device':'cpu','dtype':'float64','threads':torch.get_num_threads()},
              'structural':structural_checks(), 'gradient':gradient_checks(),
              'simultaneous_calibration':simultaneous_calibration(),
              'finite_input_training':finite_input_training(),
              'limitations':[
                  'Outputs are feature vectors, not text tokens, waveforms, pixels or video frames.',
                  'Service budget is a dynamics resource. Every interval evaluates four rate heads; this is not measured MAC or latency.',
                  'Finite-input entropic differentiation uses the declared empirical law; minibatch root gradients generally have ratio bias.',
                  'No jumps, stochastic path sampling, first-passage/reset, adaptive STOP, global optimum or unseen natural quality is qualified.',
                  'Matrix-exponential and directional differences are numerical checks, not uniform floating-point error bounds.']}
    result['elapsed_seconds'] = time.perf_counter()-start
    result['passed'] = True
    assert source == {name:identity(DIRECTORY/name) for name in source}
    path = DIRECTORY/'QUALIFICATION.json'
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)+'\n')
    print(json.dumps({'passed':True,'qualification':str(path.relative_to(root)),
                      'source_sha256':source,'elapsed_seconds':result['elapsed_seconds'],
                      'matrix_state_error':max(p['max_matrix_exp_state_error'] for p in result['structural']['profiles']),
                      'directional_gradient_error':max(p['maximum_absolute_error'] for p in result['gradient']['finite_difference']),
                      'calibration':result['simultaneous_calibration'],
                      'training_cost_pairs':[[run['history'][0]['root_cost'],run['history'][-1]['root_cost']]
                                             for run in result['finite_input_training']['runs']]}, indent=2))


if __name__ == '__main__':
    main()
