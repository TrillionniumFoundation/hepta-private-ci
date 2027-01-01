"""Predeclared algebraic cases, with no data-dependent selection."""
BASE = dict(delta=1.0, rho=0.02, lam=0.005, beta=0.1, bound=4.0, rate_bound=0.02)
CASES = [
    dict(name="nonuniform_joint", profile=BASE,
         y=[-0.2, -1.1, -3.0], logits=[0.4, -0.3, 0.1], rate=-0.012, gradcheck=True),
    dict(name="zero_risk_coefficient", profile=dict(BASE, beta=0.0),
         y=[-0.3, -0.8, -1.7, -3.2], logits=[0.1, 0.3, -0.5, 0.7], rate=-0.009, gradcheck=True),
    dict(name="small_delta_unequal_support", profile=dict(BASE, delta=0.001, rho=0.2, lam=0.05, beta=0.25, rate_bound=0.05),
         y=[-0.1, -0.5, -2.0, -3.8], logits=[3.1, -3.1, 1.0, -1.0], rate=-0.021, gradcheck=True),
    dict(name="large_delta", profile=dict(BASE, delta=4.0, rho=0.5, lam=0.1, beta=0.2, rate_bound=0.1),
         y=[-0.7, -2.3], logits=[0.1, -0.2], rate=-0.04, gradcheck=True),
    dict(name="zero_variance", profile=BASE,
         y=[-1.0, -1.0, -1.0], logits=[0.1, -0.2, 0.3], rate=-0.01, gradcheck=True),
    dict(name="single_atom", profile=dict(BASE, lam=0.0),
         y=[-1.2], logits=[0.7], rate=-0.007, gradcheck=True),
    dict(name="maximum_atom_count", profile=BASE,
         y=[-0.2 - 3.5*i/63 for i in range(64)],
         logits=[(i-31.5)/8 for i in range(64)], rate=-0.011, gradcheck=False),
]
SHARED_THETA = [0.2, -0.15, 0.1]
GATES = dict(value_absolute=2e-12, derivative_absolute=2e-10,
             derivative_relative=2e-9, gradcheck_eps=1e-6,
             gradcheck_atol=2e-7, gradcheck_rtol=2e-5,
             logit_sum_absolute=2e-13, probability_omission_minimum=1e-3)
