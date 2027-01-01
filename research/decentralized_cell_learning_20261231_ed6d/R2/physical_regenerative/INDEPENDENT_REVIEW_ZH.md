{
  "schema": "hepta.r19.regenerative.independent-theory-review.v1",
  "reviewer": "chain_audit",
  "theory_blob": "6b61fd2e290a8590f49c51bb4f212296a1d8d422",
  "theory_bytes": 22577,
  "projection_table_blob": "6b22bd7dabea801dc8deaf4d9b1223d39c2427d7",
  "decision": "No required mathematical correction found under the explicitly fixed model and reward assumptions",
  "scope": "Full theory and projection table read; no solver or scientific execution",
  "findings": [
    {
      "topic": "cycle_and_residual",
      "result": "E[tau]=s*a/beta and T=h+s*a/beta are correct. Positive beta is essential. Bounded rewards imply integrable absolute cycle rewards; iid integrable cycle lengths C_n/n tend to zero almost surely, controlling the unfinished cycle. Bounded time averages also permit dominated convergence. No finite-T rate is implied."
    },
    {
      "topic": "Green_units_and_flux",
      "result": "K0=(s/beta)(exp(-b*(y-a)_+)-exp(-b*y)), b=beta/D, has time/length units and integral s*a/beta. Activity density K0/T and age density 1/T normalize. Derivative jump at a is -s/(D*T); multiplying by D/s cancels the +delta_a/T reset source. Boundary outgoing flux is 1/T."
    },
    {
      "topic": "q_limit",
      "result": "The full reset denominator is zero at q=0; B_q=q*T+o(q), F_q to U, G_q to G0 correctly give q*r_q to physical reward average. A finite projected Q is a different process and does not generally preserve continuous stationary cell masses."
    },
    {
      "topic": "cache_derivative",
      "result": "Positive P0/S0 scans retain the full tail. S0 is continuous and locally absolutely continuous; differentiating U cancels the f terms and gives U'=(s/D)*S0 everywhere. The distinction between exact declared piecewise rewards and approximations to another reward is preserved."
    },
    {
      "topic": "physical_tail_and_error",
      "result": "For a<=L, tail occupation is s*D/beta^2*(1-exp(-b*a))*exp(-b*(L-a)). Finite-grid, tail and age errors have the correct occupation weights. The quotient bound includes numerator/denominator errors and the entire actual arithmetic graph, with a verified positive denominator."
    },
    {
      "topic": "random_reset",
      "result": "Cycle means mix before taking the ratio. Physical time weight is p*T1/((1-p)*T0+p*T1); for the declared endpoint example p=1/2 gives 2/3, distinct from q=2 resolvent weight31/59. A random-reset contract is not the original deterministic reset."
    },
    {
      "topic": "optimization",
      "result": "In each fixed reward cell, R=A*a+B*exp(b*a)+C with A=s*f_j/beta and B=s*xi/beta. H=R'*T-(s/beta)*R has H'=R''*T. Nonzero B gives at most one isolated objective stationary root; B=0 may produce a whole flat cell. Each fixed average-threshold constraint is affine plus one exponential and has at most two isolated roots, or an explicitly handled affine/identically-zero degeneracy."
    },
    {
      "topic": "global_feasibility",
      "result": "Finite common partition and nonstrict constraints give a closed feasible subset of a compact positive interval. Keep endpoints, tangential isolated feasible points, objective roots and flat-cell representatives. Finite root count is not a machine zero test; certified isolation, unrepresentable roots, overlapping objective enclosures and budget exhaustion retain unknown/refusal states."
    },
    {
      "topic": "objective_boundary",
      "result": "The root-count result applies to a single additive long-run reward ratio and linear mean thresholds. General nonlinear NDU scalarization, squared multi-goal loss or a raw-parameter penalty needs a new derivative/root analysis."
    }
  ],
  "projection_comparison": {
    "source_result": "5ffb8c87f7e5f0a566ded160856c96d8e5eae3ff",
    "method": "Read previously independently checked original saved stationary components; manual exact differences, no recomputation of stationary solutions",
    "rows": [
      {
        "case": "reset_a0",
        "projected": "289/547",
        "physical": "1/2",
        "difference": "31/1094"
      },
      {
        "case": "reset_a1",
        "projected": "578/1973",
        "physical": "1/4",
        "difference": "339/7892"
      },
      {
        "case": "reset_mid",
        "projected": "289/774",
        "physical": "1/3",
        "difference": "31/774"
      },
      {
        "case": "random_reset_extension",
        "projected": "1156/3067",
        "physical": "1/3",
        "difference": "401/9201"
      }
    ],
    "conclusion": "All four table differences are correct. They show projection bias for these cases, not failure of the original exact finite-Q controls or a universal bias direction. The indicator is measurable; no unverified smooth fixed-T theorem is invoked."
  },
  "optional_stable_coefficient": "B_tilde=(s/beta)*(S0(u_j)-f_j/b) equals B*exp(b*u_j), so a nonpositive-exponent expression can avoid first constructing a growing exponential. Cache/subtraction errors still require bounds.",
  "activity": {
    "scientific_runs": 0,
    "factory_evaluations": 0,
    "root_solves": 0,
    "native": 0,
    "models": 0,
    "owner_writes": 0,
    "source_changes": 0,
    "ref_updates": 0
  },
  "remaining": "No numerical root/cache implementation, finite-time utility, unknown-reward learning, feedback-cell or online-switching theorem, native adoption or PoUW reward qualification."
}
