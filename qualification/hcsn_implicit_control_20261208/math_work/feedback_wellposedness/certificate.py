"""Finite constants for the proved local feedback contraction.

This calculates a conservative sufficient proof window. It neither simulates
a law nor tests a PDE or autograd implementation. The assumptions and proofs
are in README.md and SEMIDISCRETE.md. No training checkpoint is used.
"""
from dataclasses import asdict, dataclass
import hashlib
import json
import math
from pathlib import Path


@dataclass(frozen=True)
class Contract:
    drift: float = -.5
    volatility: float = .25
    discount: float = .5
    reward: float = 1.
    reset: float = .2
    delay: float = .1
    boundary_low: float = -.45
    boundary_high: float = -.05
    relaxation: float = 1.5
    call_reference_length: float = 2.

    def constants(self):
        data = asdict(self)
        if not all(math.isfinite(x) for x in data.values()):
            raise ValueError("All contract parameters must be finite")
        if min(self.volatility,self.discount,self.reward,self.delay,
               self.relaxation,self.call_reference_length) <= 0:
            raise ValueError("Positive diffusion/discount/reward/delay/scales required")
        if not self.boundary_low < self.boundary_high < self.reset:
            raise ValueError("The whole boundary interval must lie below reset")
        mu, sigma, r, q, tau = (self.drift,self.volatility,self.discount,
                                self.reward,self.delay)
        radical=math.hypot(mu,math.sqrt(2*r)*sigma)
        k=2*r/(radical-mu) if mu <= 0 else (radical+mu)/sigma**2
        delta=math.exp(-r*tau)
        missing=-math.expm1(-r*tau)
        def call(y):return q/(r*k)*(k*y+math.expm1(-k*y))
        scale=call(self.call_reference_length)
        span=self.boundary_high-self.boundary_low
        speed=self.relaxation*span
        offset=sigma*sigma*k/(2*r)
        endpoints=[]
        for b in (self.boundary_low,self.boundary_high):
            g=self.reset-b
            I=q/r*(b+offset)
            ua=I+call(g)
            cost=delta*ua-I
            endpoints.append(dict(boundary=b,gap=g,call_at_reset=call(g),
                                  reset_value=ua,cost=cost))
        if min(x["cost"] for x in endpoints) <= 0:
            raise ValueError("This certificate is for the declared positive-cost QVI branch")
        # C(g) is monotone in g, c(b) decreases in b, and U_b(a) increases in b.
        age_call_max=max(max(x["call_at_reset"],x["cost"]) for x in endpoints)/scale
        age_call_time=r*max(abs(x["reset_value"]) for x in endpoints)/scale
        slope=q/(r*scale)
        risk_boundary=k/(2*missing)
        crossing_A=2.5*(abs(mu)+speed)/sigma**2
        crossing_B=2/sigma
        values=dict(kappa=k,delta=delta,missing=missing,call_scale=scale,
                    span=span,maximum_wall_speed=speed,
                    minimum_reset_gap=self.reset-self.boundary_high,
                    call_slope=slope,age_call_maximum=age_call_max,
                    age_call_boundary_lipschitz=slope,
                    age_call_time_lipschitz=age_call_time,
                    risk_boundary_lipschitz=risk_boundary,
                    age_risk_maximum=1.,age_risk_time_lipschitz=r,
                    crossing_A=crossing_A,crossing_B=crossing_B,
                    positive_relative_drift=max(mu+speed,0.),
                    endpoint_contracts=endpoints)
        for key,value in values.items():
            if key!="endpoint_contracts" and not math.isfinite(value):
                raise ArithmeticError("Certificate constants exceed finite arithmetic")
        return values


def moment_bounds(contract, duration):
    if not math.isfinite(duration) or not 0 < duration < contract.delay:
        raise ValueError("A proof window must satisfy 0 < h < delay")
    z=contract.constants()
    h=duration
    A,B=z["crossing_A"],z["crossing_B"]
    c,sigma=z["positive_relative_drift"],contract.volatility
    K=1+4*c*math.sqrt(h)/(sigma*math.sqrt(2*math.pi))+2*c*c*h/sigma**2
    I1=A*h+2*B*math.sqrt(h)
    I2=.5*A*h*h+(4/3)*B*h**1.5
    EC=(z["call_slope"]*(1+K)+2*z["age_call_boundary_lipschitz"])*h
    EC+=z["age_call_maximum"]*I1+z["age_call_time_lipschitz"]*I2
    ER=3*z["risk_boundary_lipschitz"]*h+2*I1+contract.discount*I2
    if not all(math.isfinite(x) for x in (K,I1,I2,EC,ER)):
        raise ArithmeticError("Integrated bound exceeds finite arithmetic")
    return dict(duration=h,killed_first_moment_factor=K,crossing_integral=I1,
                crossing_double_integral=I2,call_integrated_lipschitz=EC,
                risk_integrated_lipschitz=ER)


def certificate(contract,gain_call,gain_risk,maximum_link_absolute_row_sum,
                target_coefficient=.5):
    """Use uniform gain/row-sum bounds, independent of initial law and time."""
    weights=(gain_call,gain_risk,maximum_link_absolute_row_sum)
    if not all(math.isfinite(x) and x>=0 for x in weights):
        raise ValueError("Finite nonnegative absolute coefficient bounds required")
    if not math.isfinite(target_coefficient) or not 0<target_coefficient<1:
        raise ValueError("The target contraction coefficient must be in (0,1)")
    h=contract.delay/2
    span=contract.boundary_high-contract.boundary_low
    for iteration in range(1100):
        if h==0:
            raise ArithmeticError("A positive sufficient window is below this float format")
        bounds=moment_bounds(contract,h)
        Q=contract.relaxation*(.5*maximum_link_absolute_row_sum*h
            +span/4*(gain_call*bounds["call_integrated_lipschitz"]
                     +gain_risk*bounds["risk_integrated_lipschitz"]))
        if math.isfinite(Q) and Q<=target_coefficient:
            return dict(gain_call_bound=gain_call,gain_risk_bound=gain_risk,
                        maximum_link_absolute_row_sum=maximum_link_absolute_row_sum,
                        contraction_coefficient=Q,
                        residual_to_path_error_factor=1/(1-Q),
                        halvings=iteration,**bounds)
        h/=2
    raise ArithmeticError("No representable certificate found")


def finite_grid_certificate(contract,spacing=.05,age_cells=8,physical_length=2.):
    """Physical cap length is independent of the Call normalization length."""
    if not math.isfinite(spacing) or spacing<=0 or not isinstance(age_cells,int) or age_cells<1:
        raise ValueError("A positive grid and age count are required")
    if not math.isfinite(physical_length) or physical_length<=0:
        raise ValueError("A finite positive physical cap length is required")
    grid_cells=round(physical_length/spacing)
    if grid_cells<2 or abs(grid_cells*spacing-physical_length)>1e-12:
        raise ValueError("Physical cap length must be an integer number of spatial cells")
    D=contract.volatility**2/2
    M=contract.relaxation*(contract.boundary_high-contract.boundary_low)
    V=abs(contract.drift)+M
    dt=contract.delay/age_cells
    minimum_rate=D/spacing**2-V/(2*spacing)
    maximum_spatial_outflow=3*D/spacing**2+V/(2*spacing)
    full_reset_support=(contract.reset-contract.boundary_high>2*spacing
                        and contract.reset-contract.boundary_low<physical_length-2*spacing)
    return dict(spacing=spacing,physical_length=physical_length,grid_cells=grid_cells,
                age_cells=age_cells,dt=dt,full_reset_spline_support=full_reset_support,
                minimum_centered_rate=minimum_rate,
                maximum_spatial_outflow=maximum_spatial_outflow,
                finite_markov_exit_rate=max(maximum_spatial_outflow,1/dt),
                spatial_outflow_cfl=dt*maximum_spatial_outflow,
                boundary_convex_weight=contract.relaxation*dt,
                age_courant=1.,
                semidiscrete_positive=(minimum_rate>=0 and full_reset_support),
                fully_discrete_positive=(minimum_rate>=0 and full_reset_support
                                         and dt*maximum_spatial_outflow<=1
                                         and contract.relaxation*dt<=1))


def main():
    p=Contract()
    examples=[certificate(p,math.log(2),math.log(2),2.),
              certificate(p,2.,2.,4.),certificate(p,10.,10.,20.)]
    output=dict(schema="hcsn.feedback-wellposedness-certificate.v1",
                scope="Algebraic sufficient proof windows; not simulations, trained weights, or step-size recommendations",
                contract=asdict(p),constants=p.constants(),
                finite_grid=[finite_grid_certificate(p),finite_grid_certificate(p,.025,32)],
                illustrative_finite_weight_bounds=examples,
                proof_input="Borovkov-Novikov author PDF Theorem 1 plus derived moment estimates",
                source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    dest=Path(__file__).with_name("CERTIFICATE.json")
    if dest.exists():
        raise FileExistsError("Preserve the previous certificate before rerunning")
    dest.write_text(json.dumps(output,indent=2)+"\n")
    print(json.dumps({"examples":[{key:row[key] for key in
              ("gain_call_bound","gain_risk_bound","duration","contraction_coefficient")}
             for row in examples],"finite_grid":output["finite_grid"]},indent=2))


if __name__=="__main__":
    main()
