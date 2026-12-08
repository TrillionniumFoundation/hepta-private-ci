"""Exact age-FIFO observation optimization of the pinned temporal Network.

The full delay line remains present as individual hit tensors. Only its
two needed linear observations are updated recursively between exact FIFO
rebases. No detach, surrogate gradient, two-moment state closure, or change
to the active finite-volume update is introduced.
"""
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
_manifest = json.loads((HERE/'UPSTREAM_MANIFEST.json').read_text())
_source = HERE/'upstream/neuron.py'
_expected = _manifest['files']['upstream/neuron.py']['sha256']
if hashlib.sha256(_source.read_bytes()).hexdigest() != _expected:
    raise RuntimeError('Changed pinned temporal Network')
if 'neuron' in sys.modules:
    base = sys.modules['neuron']
    if hashlib.sha256(Path(base.__file__).read_bytes()).hexdigest() != _expected:
        raise RuntimeError('An incompatible neuron module is already imported')
else:
    _spec = importlib.util.spec_from_file_location('neuron', _source)
    base = importlib.util.module_from_spec(_spec)
    sys.modules['neuron'] = base
    _spec.loader.exec_module(base)

torch, F = base.torch, base.F


class Network(base.Network):
    """Same parameters/buffers/API, with O(1) age observations per step."""

    def _local_age_coefficients(self, b):
        pricing_boundary = (b if self.arm == 'qvi' else torch.zeros_like(b)
                            +(base.BOUNDARY_LOW+base.BOUNDARY_HIGH)/2)
        gap = base.RESET-pricing_boundary
        kg = self.kappa*gap
        hit = torch.exp(-kg)
        psi_reset = 2*hit-hit.square()
        denominator = self.missing+self.delta*(1-hit).square()
        amplitude = self.missing/denominator
        offset = base.VOLATILITY**2*self.kappa/(2*base.DISCOUNT)
        intervention = base.REWARD/base.DISCOUNT*(pricing_boundary+offset)
        advantage_reset = base.REWARD/(base.DISCOUNT*self.kappa)*(kg+torch.expm1(-kg))
        reset_value = intervention+advantage_reset
        return amplitude, intervention, reset_value, amplitude*psi_reset

    def _law_step_release(self, active, escape, b, b_dot, release):
        # Arithmetic/order of the active law is copied exactly from the
        # pinned law_step; only the age[...,:1] access becomes release[...,None].
        relative = base.DRIFT-b_dot
        plus = self.diffusion/self.spacing**2+relative/(2*self.spacing)
        minus = self.diffusion/self.spacing**2-relative/(2*self.spacing)
        flux = plus[...,None]*active[...,:-1]-minus[...,None]*active[...,1:]
        derivative = torch.cat((-flux[...,:1],flux[...,:-1]-flux[...,1:],flux[...,-1:]),dim=-1)
        hit = (2*self.diffusion/self.spacing**2)*active[...,0]
        far = (2*self.diffusion/self.spacing**2)*active[...,-1]
        active_new = active+self.dt*(derivative-hit[...,None]*self.first-far[...,None]*self.last)
        active_new = active_new+release[...,None]*self.reset_deposition(b+self.dt*b_dot)
        return active_new,escape+self.dt*far,self.dt*hit

    def forward(self, inputs, diagnostics=False, cut=False, return_features=False):
        if self.arm == 'memory':
            result = super().forward(inputs, diagnostics=(diagnostics or return_features), cut=cut)
            return result['features'] if return_features else result
        if inputs.ndim != 3 or inputs.shape[-1] != 5 or inputs.shape[1] < 1:
            raise ValueError('Expected batch by sequence by five features')
        batch, steps, _ = inputs.shape
        span = base.BOUNDARY_HIGH-base.BOUNDARY_LOW
        b0 = base.BOUNDARY_LOW+span*torch.sigmoid(self.initial_boundary)
        b = b0[None,:].expand(batch,-1)
        link = torch.zeros((base.CELLS,base.CELLS),dtype=inputs.dtype,device=inputs.device)
        values = self.links
        if cut:
            values = torch.cat((values[:base.CELLS],torch.zeros_like(values[base.CELLS:])))
        link = link.index_put((self.edge_rows,self.edge_cols),values)
        gain = F.softplus(self.raw_gains)*self.raw_gains.new_tensor([-1.,1.])
        accumulated = torch.zeros_like(b[:,base.LOWER:])
        active = self.reset_deposition(b)
        zero_age = inputs.new_zeros((batch,base.CELLS))
        # Shared zero tensor is immutable. Assignments replace Python-list
        # entries, never tensor storage needed by autograd.
        fifo = [zero_age]*self.ages
        mass = zero_age
        weighted = zero_age
        escape = inputs.new_zeros((batch,base.CELLS))
        advance = math.exp(base.DISCOUNT*self.dt)
        first_wait, last_wait = self.wait[0], self.wait[-1]
        if diagnostics:
            event_count = inputs.new_zeros((batch,base.CELLS))
            mass_error = inputs.new_zeros(())
            minimum_mass = inputs.new_ones(())
            max_rebase_mass_error = inputs.new_zeros(())
            max_rebase_weighted_error = inputs.new_zeros(())
        for index in range(steps):
            normalized = self.boundary_normalize(b)
            amplitude, intervention, reset_value, reset_risk = self._local_age_coefficients(b)
            call = active@self.active_call+(reset_value*weighted-intervention*mass)/self.call_scale
            risk = amplitude*(active@self.active_psi)+reset_risk*weighted
            observations = torch.stack((call,risk),dim=-1)
            raw = inputs[:,index]@self.input.T
            drive = torch.cat((raw,torch.zeros_like(raw)),dim=-1)+self.bias
            drive = drive+(gain*observations).sum(dim=-1)+normalized@link.T
            target = base.BOUNDARY_LOW+span*torch.sigmoid(drive)
            b_dot = base.RELAXATION*(target-b)
            slot = index % self.ages
            release = fifo[slot]
            active,escape,hit = self._law_step_release(active,escape,b,b_dot,release)
            fifo[slot] = hit
            mass = mass-release+hit
            weighted = advance*(weighted-first_wait*release)+last_wait*hit
            if (index+1) % self.ages == 0:
                # The pointer is zero here, so list order is the logical
                # increasing-remaining-time order. Do not detach any hit.
                rebased_age = torch.stack(fifo,dim=-1)
                rebased_mass = rebased_age.sum(dim=-1)
                rebased_weighted = (rebased_age*self.wait).sum(dim=-1)
                if diagnostics:
                    max_rebase_mass_error = torch.maximum(max_rebase_mass_error,
                        torch.max(torch.abs(mass-rebased_mass)))
                    max_rebase_weighted_error = torch.maximum(max_rebase_weighted_error,
                        torch.max(torch.abs(weighted-rebased_weighted)))
                mass, weighted = rebased_mass, rebased_weighted
            if diagnostics:
                event_count = event_count+hit
                # Same real-arithmetic mass diagnostic; recurrence rounding
                # differs from an every-step dense-age sum. Final true FIFO
                # mass and rebase discrepancy are reported separately below.
                mass_error = torch.maximum(mass_error,
                    torch.max(torch.abs(active.sum(-1)+mass+escape-1)))
                minimum_mass = torch.minimum(minimum_mass,
                    torch.minimum(active.min(),hit.min()))
                # Every noninitial age entry has already appeared as a hit;
                # initial zero entries survive only in this initial window.
                if index < self.ages-1:
                    minimum_mass = torch.minimum(minimum_mass,inputs.new_zeros(()))
            b = b+self.dt*b_dot
            accumulated = accumulated+self.boundary_normalize(b[:,base.LOWER:])
        features = torch.cat((accumulated/steps,self.boundary_normalize(b[:,base.LOWER:])),dim=-1)
        if return_features:
            return features
        logits = features@self.readout+self.offset
        if not diagnostics:
            return logits
        pointer = steps % self.ages
        age = torch.stack(fifo[pointer:]+fifo[:pointer],dim=-1)
        final_mass = age.sum(-1)
        final_weighted = (age*self.wait).sum(-1)
        return dict(logits=logits,features=features,boundary=b,
            contract_cost=self.contract_cost(b),parameters=self.parameter_count,
            boundary_min=b.min(),boundary_max=b.max(),active=active,age=age,escape=escape,
            event_count=event_count,maximum_mass_error=mass_error,minimum_probability=minimum_mass,
            final_true_mass_error=torch.max(torch.abs(active.sum(-1)+final_mass+escape-1)),
            maximum_rebase_mass_discrepancy=max_rebase_mass_error,
            maximum_rebase_weighted_discrepancy=max_rebase_weighted_error,
            final_mass_observer_discrepancy=torch.max(torch.abs(mass-final_mass)),
            final_weighted_observer_discrepancy=torch.max(torch.abs(weighted-final_weighted)),
            age_rebase_count=steps//self.ages)
