"""A full-law, boundary-only temporal neuron with exact local QVI fields.

The instantaneous cost is c(b), the inverse of the proved reset-QVI boundary.
The continuous physical process is Brownian with fixed mu/sigma, a moving
absorbing threshold, a fixed physical reset level, and a refractory delay.
The numerical law uses centered finite-volume transport and C2 B-spline
deposition. Its adjoint is the exact derivative of this finite discretization,
not a claim that the continuous QVI fields solve its discrete Bellman equation.

All cross-cell signals are scalar boundaries. Current-law C/R observations
are local; an upper cell cannot access raw input or another cell's law.
"""
import math

import torch
from torch import nn
from torch.nn import functional as F


LOWER, CELLS, CLASSES = 4, 8, 10
DRIFT, VOLATILITY, DISCOUNT, REWARD = -.5, .25, .5, 1.
RESET, DELAY, LENGTH, SPACING, DT = .2, .1, 2., .05, .0125
BOUNDARY_LOW, BOUNDARY_HIGH, RELAXATION = -.45, -.05, 1.5
GRID, AGES = round(LENGTH/SPACING), round(DELAY/DT)
EDGES = tuple((i,i) for i in range(CELLS)) + tuple(
    (i,j) for i in range(LOWER,CELLS) for j in range(LOWER))


def constants(spacing=SPACING, age_cells=AGES):
    dt = DELAY/age_cells
    k = 2*DISCOUNT/(math.hypot(DRIFT, math.sqrt(2*DISCOUNT)*VOLATILITY)-DRIFT)
    delta = math.exp(-DISCOUNT*DELAY)
    missing = -math.expm1(-DISCOUNT*DELAY)
    max_wall_speed = RELAXATION*(BOUNDARY_HIGH-BOUNDARY_LOW)
    max_relative_drift = abs(DRIFT)+max_wall_speed
    diffusion = .5*VOLATILITY**2
    minimum_rate = diffusion/spacing**2-max_relative_drift/(2*spacing)
    cfl = dt*(3*diffusion/spacing**2+max_relative_drift/(2*spacing))
    if minimum_rate <= 0 or cfl >= 1 or RELAXATION*dt > 1:
        raise ValueError("The declared centered transport domain is not positive")
    if RESET-BOUNDARY_HIGH <= 2*spacing or RESET-BOUNDARY_LOW >= LENGTH-2*spacing:
        raise ValueError("The full B-spline reset support must lie inside the grid")
    return dict(kappa=k, delta=delta, missing=missing, diffusion=diffusion,
                max_wall_speed=max_wall_speed, max_relative_drift=max_relative_drift,
                minimum_rate=minimum_rate, cfl=cfl)


class Network(nn.Module):
    def __init__(self, arm="qvi", seed=0, dtype=torch.float64, device="cpu",
                 spacing=SPACING, age_cells=AGES):
        super().__init__()
        if arm not in ("qvi","frozen","memory"):
            raise ValueError("Unknown temporal-network arm")
        self.arm = arm
        if (not math.isfinite(spacing) or spacing <= 0 or not isinstance(age_cells,int)
                or age_cells < 1 or abs(round(LENGTH/spacing)*spacing-LENGTH)>1e-12):
            raise ValueError("A finite uniform spatial grid and positive integer age count are required")
        self.spacing, self.ages = float(spacing), age_cells
        self.dt, self.grid = DELAY/age_cells, round(LENGTH/spacing)
        c = constants(self.spacing,self.ages)
        self.kappa, self.delta, self.missing = c["kappa"], c["delta"], c["missing"]
        self.diffusion = c["diffusion"]
        self.domain = c
        generator = torch.Generator(device="cpu").manual_seed(int(seed))
        def random(shape, scale):
            return torch.randn(shape, generator=generator, dtype=torch.float64).mul(scale).to(dtype=dtype,device=device)
        self.input = nn.Parameter(random((LOWER,5),.7))
        self.bias = nn.Parameter(random((CELLS,),.15))
        self.raw_gains = nn.Parameter(random((CELLS,2),.1))
        self.links = nn.Parameter(random((len(EDGES),),.4))
        self.initial_boundary = nn.Parameter(random((CELLS,),.2))
        self.readout = nn.Parameter(random((2*LOWER,CLASSES),.1))
        self.offset = nn.Parameter(torch.zeros(CLASSES,dtype=dtype,device=device))
        centers = (torch.arange(self.grid,dtype=dtype,device=device)+.5)*self.spacing
        remaining = (torch.arange(self.ages,dtype=dtype,device=device)+.5)*self.dt
        # Values here approximate continuous-age fields by midpoint quadrature.
        self.register_buffer("centers",centers)
        self.register_buffer("wait",torch.exp(-DISCOUNT*remaining))
        self.register_buffer("first",F.one_hot(torch.tensor(0,device=device),self.grid).to(dtype))
        self.register_buffer("last",F.one_hot(torch.tensor(self.grid-1,device=device),self.grid).to(dtype))
        self.register_buffer("edge_rows",torch.tensor([i for i,j in EDGES],device=device))
        self.register_buffer("edge_cols",torch.tensor([j for i,j in EDGES],device=device))
        ky = self.kappa*centers
        call = REWARD/(DISCOUNT*self.kappa)*(ky+torch.expm1(-ky))
        self.call_scale = REWARD/(DISCOUNT*self.kappa)*(self.kappa*LENGTH+math.expm1(-self.kappa*LENGTH))
        self.register_buffer("active_call",call/self.call_scale)
        h = torch.exp(-ky)
        self.register_buffer("active_psi",2*h-h*h)

    @property
    def parameter_count(self):
        return sum(p.numel() for p in self.parameters())

    def boundary_normalize(self,b):
        return 2*(b-BOUNDARY_LOW)/(BOUNDARY_HIGH-BOUNDARY_LOW)-1

    def reset_deposition(self,b):
        """C2, positive, unit-mass deposition at the fixed physical reset a."""
        signed = (RESET-b[...,None]-self.centers)/self.spacing
        distance = torch.abs(signed)
        weights = torch.where(distance<1, 2/3-signed.square()+.5*distance.pow(3),
                              torch.where(distance<2,(2-distance).pow(3)/6,torch.zeros_like(distance)))
        return weights/weights.sum(dim=-1,keepdim=True)

    def local_fields(self,b):
        """Exact continuous reset-QVI fields, sampled on the current moving grid."""
        pricing_boundary = b if self.arm == "qvi" else torch.zeros_like(b)+(BOUNDARY_LOW+BOUNDARY_HIGH)/2
        gap = RESET-pricing_boundary
        kg = self.kappa*gap
        hit = torch.exp(-kg)
        psi_reset = 2*hit-hit.square()
        denominator = self.missing+self.delta*(1-hit).square()
        normalized_amplitude = self.missing/denominator
        offset = VOLATILITY**2*self.kappa/(2*DISCOUNT)
        intervention_value = REWARD/DISCOUNT*(pricing_boundary+offset)
        advantage_reset = REWARD/(DISCOUNT*self.kappa)*(kg+torch.expm1(-kg))
        reset_value = intervention_value+advantage_reset
        call_age = (self.wait*reset_value[...,None]-intervention_value[...,None])/self.call_scale
        risk_age = self.wait*(normalized_amplitude*psi_reset)[...,None]
        return normalized_amplitude,call_age,risk_age

    def contract_cost(self,b):
        """Positive cost whose true optimal reset boundary is exactly b."""
        gap = RESET-b
        kg = self.kappa*gap
        offset = VOLATILITY**2*self.kappa/(2*DISCOUNT)
        excess = kg+torch.expm1(-kg)
        return REWARD/DISCOUNT*(self.missing*gap+self.delta/self.kappa*excess
                               -self.missing*(RESET+offset))

    def law_step(self,active,age,escape,b,b_dot):
        relative = DRIFT-b_dot
        plus = self.diffusion/self.spacing**2+relative/(2*self.spacing)
        minus = self.diffusion/self.spacing**2-relative/(2*self.spacing)
        flux = plus[...,None]*active[...,:-1]-minus[...,None]*active[...,1:]
        derivative = torch.cat((-flux[...,:1],flux[...,:-1]-flux[...,1:],flux[...,-1:]),dim=-1)
        hit = (2*self.diffusion/self.spacing**2)*active[...,0]
        far = (2*self.diffusion/self.spacing**2)*active[...,-1]
        active_new = active+self.dt*(derivative-hit[...,None]*self.first-far[...,None]*self.last)
        # End-of-step release belongs to the new moving coordinate, so its
        # physical first moment is exactly RESET, not RESET+dt*b_dot.
        active_new = active_new+age[...,:1]*self.reset_deposition(b+self.dt*b_dot)
        age_new = torch.cat((age[...,1:],(self.dt*hit)[...,None]),dim=-1)
        return active_new,age_new,escape+self.dt*far,self.dt*hit

    def forward(self,inputs,diagnostics=False,cut=False):
        if inputs.ndim != 3 or inputs.shape[-1] != 5 or inputs.shape[1] < 1:
            raise ValueError("Expected batch by sequence by five features")
        batch,steps,_ = inputs.shape
        span = BOUNDARY_HIGH-BOUNDARY_LOW
        b0 = BOUNDARY_LOW+span*torch.sigmoid(self.initial_boundary)
        b = b0[None,:].expand(batch,-1)
        link = torch.zeros((CELLS,CELLS),dtype=inputs.dtype,device=inputs.device)
        values = self.links
        if cut:
            values = torch.cat((values[:CELLS],torch.zeros_like(values[CELLS:])))
        link = link.index_put((self.edge_rows,self.edge_cols),values)
        gain = F.softplus(self.raw_gains)*self.raw_gains.new_tensor([-1.,1.])
        accumulated = torch.zeros_like(b[:,LOWER:])
        if self.arm == "memory":
            short = (b-BOUNDARY_LOW)/span
            long = short
        else:
            active = self.reset_deposition(b)
            age = inputs.new_zeros((batch,CELLS,self.ages))
            escape = inputs.new_zeros((batch,CELLS))
            event_count = inputs.new_zeros((batch,CELLS))
            mass_error = inputs.new_zeros(())
            minimum_mass = inputs.new_ones(())
        for index in range(steps):
            normalized = self.boundary_normalize(b)
            if self.arm == "memory":
                observations = torch.stack((1-short,long),dim=-1)
            else:
                amplitude,call_age,risk_age = self.local_fields(b)
                call = active@self.active_call+(age*call_age).sum(dim=-1)
                risk = amplitude*(active@self.active_psi)+(age*risk_age).sum(dim=-1)
                observations = torch.stack((call,risk),dim=-1)
            raw = inputs[:,index]@self.input.T
            drive = torch.cat((raw,torch.zeros_like(raw)),dim=-1)+self.bias
            drive = drive+(gain*observations).sum(dim=-1)+normalized@link.T
            target = BOUNDARY_LOW+span*torch.sigmoid(drive)
            b_dot = RELAXATION*(target-b)
            if self.arm == "memory":
                short = short+(self.dt/.1)*((b-BOUNDARY_LOW)/span-short)
                long = long+(self.dt/.4)*((b-BOUNDARY_LOW)/span-long)
            else:
                active,age,escape,hit = self.law_step(active,age,escape,b,b_dot)
                if diagnostics:
                    event_count = event_count+hit
                    mass_error = torch.maximum(mass_error,torch.max(torch.abs(active.sum(-1)+age.sum(-1)+escape-1)))
                    minimum_mass = torch.minimum(minimum_mass,torch.minimum(active.min(),age.min()))
            b = b+self.dt*b_dot
            accumulated = accumulated+self.boundary_normalize(b[:,LOWER:])
        features = torch.cat((accumulated/steps,self.boundary_normalize(b[:,LOWER:])),dim=-1)
        logits = features@self.readout+self.offset
        if not diagnostics:
            return logits
        result = dict(logits=logits,features=features,boundary=b,
                      contract_cost=self.contract_cost(b),parameters=self.parameter_count,
                      boundary_min=b.min(),boundary_max=b.max())
        if self.arm != "memory":
            result.update(active=active,age=age,escape=escape,event_count=event_count,
                          maximum_mass_error=mass_error,minimum_probability=minimum_mass)
        return result
