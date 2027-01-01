{
  "schema": "hepta.r19.projected-physical.stationary-bridge.independent-review.v1",
  "reviewer": "chain_audit",
  "source_blob": "80673b86942db5337094be0e2172f00d9c23ce6d",
  "decision": "No required correction found under the stated common-model, projection, bounded-reward and verified-coefficient assumptions",
  "source_scope": "Full theory text read; fixed original R19 constant-clock smoothing identities checked algebraically; no numerical rho or solver evaluation",
  "proof_checks": [
    {
      "topic": "residual_identity_and_norm",
      "detail": "With nu=mu*Pi and Q=(Tq*Pi)|S, nu*Q*r=mu*Pi*Tq*Pi*r. Invariance gives nu*r=mu*Tq*Pi*r, hence the residual is mu*(Pi-I)*Tq*Pi*r. Sup over ||r||infinity<=1 is the row L1 norm; no total-variation half-factor belongs in rho."
    },
    {
      "topic": "activity_Lipschitz",
      "detail": "Write A=a_minus, B=a_plus, c=A+B. The killed kernel gives q*integral|partial_x K|=2*A*B/c-A*exp(-A*x)+2*A^2/c*exp(-c*x). The complete reset boundary term adds A*exp(-A*x), so the full coefficient is at most2*A. It is Tq*Pi*r that is smoothed; r itself need not be smooth."
    },
    {
      "topic": "age_Lipschitz",
      "detail": "For bounded g, full resolvent readout H=Tq*g satisfies H'=q*(H-g_R) almost everywhere on the age edge. Markov contraction ||H||infinity<=||g||infinity yields Lip_R<=2*q*||g||infinity. This applies to a bounded age indicator after Tq smoothing."
    },
    {
      "topic": "midpoint_weights",
      "detail": "Half-cell distances multiply the two Lipschitz constants, giving A*Delta_x*mu_A,in and q*Delta_z*mu_R. A finite-node vector with sup norm<=1 lifts through Pi with the same bound."
    },
    {
      "topic": "exact_tail_improvement",
      "detail": "For a<=L, the original continuous stationary tail conditional on y>=L has Z=y-L distributed Exp(b), b=beta/D. The tail difference is at most2*min(1,A*Z). E[min(1,A*Z)]=integral_0^1 exp(-b*t/A)dt=(A/b)*(1-exp(-b/A)). Thus the exact displayed factor2*m_tail*(A/b)*(1-exp(-b/A)) is correct, including the coefficient2 and clipping pointZ=1/A. The simpler coefficient min(1,A/b) is a valid upper bound."
    },
    {
      "topic": "true_mass_inputs",
      "detail": "mu_R=h/T, m_tail=U_tail/T and mu_A,in=(s*a/beta)/T-m_tail are the true regenerative occupation masses. Interval calculations must bind common parameters and keep actual lower/upper bounds; these are not measured or newly evaluated in this review."
    },
    {
      "topic": "Dobrushin_denominator",
      "detail": "Q=W+u*w gives gap>=delta=minu. For e=nu-pi_Q, e=eQ-(nuQ-nu), yielding ||e||1<=rho/delta and the probability bound min(2,rho/delta). If an activity representative isL, all others are<=L and ages are in[0,h), the exact minimum is exp(-q*h-A*L): activity u decreases with x, and every age u>=exp(-q*h)."
    },
    {
      "topic": "reward_conversion",
      "detail": "The difference row has mass zero, so subtracting the midpoint of r gives the correct factor span(r)/2. For another true bounded state reward F, add mu|F-Pi*r|. General per-event rewards are not automatically ordinary state vectors and retain their separately declared regenerative contract."
    }
  ],
  "limitations": [
    "Fixed physical model, q, grid and projection identity are required.",
    "The current certificate can be vacuous if delta is small; that does not prove the actual bias is large.",
    "No uniform-grid convergence rate, fixed-T error, general signed matrix or machine-format linearity certification is obtained.",
    "Strict coefficient/mass intervals, rho upper bound and positive delta lower bound are obligations of a future implementation.",
    "No actual rho, numerical bound, native runtime, model, training, owner adoption or user utility was computed."
  ],
  "activity": {
    "scientific_runs": 0,
    "factory_evaluations": 0,
    "root_solves": 0,
    "numerical_residual_evaluations": 0,
    "native": 0,
    "models": 0,
    "owner_writes": 0,
    "source_changes": 0,
    "ref_updates": 0
  },
  "related_independent_regenerative_review": "5485eeb1e2f9e67594dfbd7eaecb62368f7e56e7"
}
