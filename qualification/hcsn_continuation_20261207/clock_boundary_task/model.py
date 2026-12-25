"""Eight-state, 121-parameter orbit, linear-clock, and leaky-RNN models.

The moving absolute coordinate is gauge-equivalent to a fixed wall with an
auxiliary controller. Only relative-law/clock behavior is used for task output.
"""
import math

import numpy as np
import torch
from torch import nn

from torch_renewal import TorchFiniteRenewal


ARMS = ('renewal_clock', 'linear_clock', 'tanh_rnn')
CELLS, HIDDEN, INPUT_DIM, PARAMETER_COUNT = 4, 8, 5, 121
HORIZON_MAX, CLOCK_MIN, CLOCK_MAX, CLOCK_SCALE, LEAK = 1.25, .05, 2.5, 3.125, 2.
SLICES = {'input': slice(0, 40), 'recurrent': slice(40, 104), 'bias': slice(104, 112),
          'readout': slice(112, 120), 'offset': slice(120, 121)}


def initial_parameters(seed):
    rng = np.random.default_rng(seed)
    return np.concatenate([rng.normal(0., .3, 40), rng.normal(0., .15/np.sqrt(8), 64),
                           np.zeros(8), rng.normal(0., .1, 8), np.zeros(1)])


class OrbitNetwork(nn.Module):
    def __init__(self, arm, seed=880211, dtype=torch.float32):
        super().__init__()
        if arm not in ARMS or dtype not in (torch.float32, torch.float64):
            raise ValueError('declared arm and FP32/FP64 arithmetic required')
        self.arm = arm
        self.parameters_flat = nn.Parameter(torch.tensor(initial_parameters(seed), dtype=dtype))
        self.register_buffer('center', torch.zeros(HIDDEN, dtype=dtype))
        self.register_buffer('scale', torch.ones(HIDDEN, dtype=dtype))
        self.register_buffer('margin', torch.tensor([.08, .12, .16, .20], dtype=dtype))
        self.register_buffer('mu', torch.tensor([-.50, -.65, -.80, -1.], dtype=dtype))
        self.register_buffer('sigma', torch.tensor([.35, .50, .65, .80], dtype=dtype))
        self.register_buffer('reset_margin', torch.tensor([.12, .18, .24, .32], dtype=dtype))
        self.register_buffer('delay', torch.tensor([.05, .08, .12, .16], dtype=dtype))
        self.register_buffer('physical_beta', torch.tensor(.05, dtype=dtype))
        self.renewal = TorchFiniteRenewal()

    def blocks(self):
        p = self.parameters_flat
        return {'input': p[SLICES['input']].view(HIDDEN, INPUT_DIM),
                'recurrent': p[SLICES['recurrent']].view(HIDDEN, HIDDEN),
                'bias': p[SLICES['bias']], 'readout': p[SLICES['readout']],
                'offset': p[SLICES['offset']][0]}

    def validate_inputs(self, inputs, dt, initial_state=None):
        p = self.parameters_flat
        if not isinstance(inputs, torch.Tensor) or inputs.ndim != 3 or inputs.shape[-1] != INPUT_DIM:
            raise TypeError('batch by intervals by five input channels required')
        if inputs.dtype != p.dtype or inputs.device != p.device:
            raise TypeError('input and model arithmetic/device differ')
        if p.dtype not in (torch.float32, torch.float64):
            raise TypeError('only FP32/FP64 qualified')
        if inputs.shape[0] == 0 or inputs.shape[1] == 0 or not bool(torch.isfinite(inputs).all()):
            raise ValueError('nonempty finite input required')
        if dt not in (.025, .0125, .00625):
            raise ValueError('undeclared internal step')
        if inputs.shape[1]*dt > HORIZON_MAX+1e-12:
            raise ValueError('physical horizon exceeds the sealed kernel admission')
        if initial_state is not None:
            if initial_state.shape != (inputs.shape[0], HIDDEN) or initial_state.dtype != p.dtype or initial_state.device != p.device:
                raise ValueError('initial state shape/dtype/device mismatch')
            if not bool(torch.isfinite(initial_state).all()):
                raise ValueError('finite initial state required')
            if self.arm == 'tanh_rnn':
                valid = initial_state.abs().max() <= 1+1e-7
            else:
                a, s = initial_state[:, :CELLS], initial_state[:, CELLS:]
                valid = (a.min() >= 0) & (a.max()+CLOCK_MAX*inputs.shape[1]*dt <= CLOCK_SCALE+1e-7) & (s.abs().max() <= 1+1e-7)
            if not bool(valid):
                raise ValueError('initial state cannot stay within the admitted horizon')

    def reference_flow(self, clock):
        return self.renewal(clock, self.margin, self.mu, self.sigma,
                            self.reset_margin, self.delay, validate=False)

    def observation(self, state, gates=(1., 1.)):
        if self.arm == 'tanh_rnn':
            # No physical-law attribution is made to halves of the RNN state.
            return state
        a, s = state[:, :CELLS], state[:, CELLS:]
        first = (2*self.reference_flow(a)['refractory']-1 if self.arm == 'renewal_clock'
                 else 2*a/CLOCK_SCALE-1)
        eta_a = torch.as_tensor(gates[0], dtype=state.dtype, device=state.device)
        eta_s = torch.as_tensor(gates[1], dtype=state.dtype, device=state.device)
        return torch.cat([-1+eta_a*(first+1), eta_s*s], dim=-1)

    def forward(self, inputs, dt=.025, *, initial_state=None, gates=(1., 1.),
                trajectory=False, diagnostics=False, validate=True):
        if validate:
            self.validate_inputs(inputs, dt, initial_state)
        p = self.blocks()
        state = (torch.zeros((inputs.shape[0], HIDDEN), dtype=inputs.dtype, device=inputs.device)
                 if initial_state is None else initial_state)
        if self.arm != 'tanh_rnn':
            # Integrate the affine clock coordinate r=A-A_initial-c_mid*t.
            # This is the same two-coordinate ODE, with no compensation state
            # or FP64 arithmetic. Centered increments reduce positive-sum
            # rounding drift under a refined control mesh.
            initial_clock = state[:, :CELLS]
            clock_residual = torch.zeros_like(initial_clock)
            clock_midpoint = .5*(CLOCK_MIN+CLOCK_MAX)
        history = [state] if trajectory else None
        retain = math.exp(-LEAK*dt)
        for index in range(inputs.shape[1]):
            observed = self.observation(state, gates)
            pre = inputs[:, index]@p['input'].T+observed@p['recurrent'].T+p['bias']
            if self.arm == 'tanh_rnn':
                state = retain*state+(1-retain)*torch.tanh(pre)
            else:
                clock, auxiliary = state[:, :CELLS], state[:, CELLS:]
                speed = CLOCK_MIN+(CLOCK_MAX-CLOCK_MIN)*torch.sigmoid(pre[:, :CELLS])
                target = torch.tanh(pre[:, CELLS:])
                clock_residual = clock_residual+dt*(speed-clock_midpoint)
                clock = initial_clock+clock_midpoint*((index+1)*dt)+clock_residual
                state = torch.cat([clock, retain*auxiliary+(1-retain)*target], dim=-1)
            if trajectory:
                history.append(state)
        features = self.observation(state, gates)
        prediction = ((features-self.center)/self.scale)@p['readout']+p['offset']
        result = {'prediction': prediction, 'features': features, 'final_state': state}
        if trajectory:
            result['trajectory'] = torch.stack(history, dim=1)
        if diagnostics:
            if self.arm == 'tanh_rnn':
                result['state_bound_error'] = torch.clamp(state.abs()-1, min=0).max()
            else:
                a, s = state[:, :CELLS], state[:, CELLS:]
                flow = self.reference_flow(a)
                result.update({f'flow_{key}':value for key,value in flow.items()})
                result['physical_boundary'] = torch.exp(self.physical_beta*s)
                result['state_bound_error'] = torch.clamp(s.abs()-1, min=0).max()
                result['mass_error'] = (flow['active']+flow['refractory']-1).abs().max()
                result['probability_error'] = torch.maximum(torch.clamp(-flow['refractory'], min=0),
                                                            torch.clamp(flow['refractory']-1, min=0)).max()
        return result

    @torch.no_grad()
    def set_normalization(self, center, scale):
        self.center.copy_(torch.as_tensor(center, dtype=self.center.dtype, device=self.center.device))
        self.scale.copy_(torch.as_tensor(scale, dtype=self.scale.dtype, device=self.scale.device))
        if not bool(torch.isfinite(self.center).all() & torch.isfinite(self.scale).all() & (self.scale > 0).all()):
            raise ValueError('finite normalizers with positive scale required')

    @torch.no_grad()
    def set_raw_head(self, coefficients, intercept, cap=1000.):
        a = torch.as_tensor(coefficients, dtype=self.parameters_flat.dtype, device=self.parameters_flat.device)
        self.parameters_flat[SLICES['readout']].copy_(a*self.scale)
        # Keep the coordinate conversion out of a cancellation-prone FP32 sum.
        a64 = torch.as_tensor(coefficients, dtype=torch.float64, device=a.device)
        b64 = torch.as_tensor(intercept, dtype=torch.float64, device=a.device)
        self.parameters_flat[SLICES['offset']].copy_((b64+a64@self.center.double()).to(a.dtype).reshape(1))
        self.project_head(cap)

    @torch.no_grad()
    def project_head(self, cap=1000.):
        weight = self.parameters_flat[SLICES['readout']]
        before = torch.linalg.vector_norm(weight/self.scale)
        # Leave a rounding margin so the FP64 readback of stored FP32 a is <=cap.
        safe_cap = cap*(1-16*torch.finfo(weight.dtype).eps)
        factor = torch.clamp(safe_cap/torch.clamp(before, min=torch.finfo(weight.dtype).tiny), max=1.)
        weight.mul_(factor)
        return before, torch.linalg.vector_norm(weight/self.scale)

    def gradient_blocks(self, gradient):
        win = gradient[SLICES['input']].view(HIDDEN, INPUT_DIM)
        rec = gradient[SLICES['recurrent']].view(HIDDEN, HIDDEN)
        head = gradient[SLICES['readout']]
        values = {'input_first': win[:CELLS], 'input_second': win[CELLS:],
                  'recurrent_first_first': rec[:CELLS, :CELLS],
                  'recurrent_first_second': rec[:CELLS, CELLS:],
                  'recurrent_second_first': rec[CELLS:, :CELLS],
                  'recurrent_second_second': rec[CELLS:, CELLS:],
                  'bias': gradient[SLICES['bias']], 'readout_first': head[:CELLS],
                  'readout_second': head[CELLS:], 'offset': gradient[SLICES['offset']]}
        return {key: torch.linalg.vector_norm(value) for key,value in values.items()}
