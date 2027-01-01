{
  "schema": "hepta.fixed_polynomial_moment_reset.theory_handoff.v1",
  "status": "THEORY_ONLY_NO_NUMERICAL_QUALIFICATION",
  "repository": "TrillionniumFoundation/hepta-private-ci",
  "artifacts": [
    {
      "suggested_filename": "POLYNOMIAL_MOMENT_RESET_THEORY.md",
      "git_blob_sha": "0f9389f22c38f747488e705bfd752b3481bbac62",
      "utf8_bytes": 23184,
      "exact_git_readback": true
    }
  ],
  "source_pins": {
    "continuous_regenerative_theory": "6b61fd2e290a8590f49c51bb4f212296a1d8d422",
    "independent_regenerative_review": "5485eeb1e2f9e67594dfbd7eaecb62368f7e56e7",
    "independent_projection_bridge_review": "df9a5837c4d71b5ca454c0af9e2b4459aa496b50"
  },
  "theorem_contract": {
    "physical_parameters": "D,beta,s,h > 0; b=beta/D; kappa=s/beta; T=h+kappa*a > 0",
    "domain": "fixed compact positive interval with finite common reward partition",
    "inputs": "known fixed moments eta_i=R_i/T; R_i=A_i*a+B_i*exp(b*a)+C_i on each cell",
    "target": "fixed polynomial P of declared total degree <= d, integer d>=0",
    "numerator_degree": "N=sum_{j=0}^d exp(j*b*a)*p_j; deg p_j <= d-j",
    "derivative_degree": "q_0 degree <= d-1; q_j degree <= d-j+1 for j>=1",
    "nonflat_stationary_root_bound": "d*(d+5)/2-1, with multiplicity; d=1 has the sharper bound 1",
    "protection_boundary_root_bound": "(e+1)*(e+2)/2-1 for each nonzero cleared degree-e constraint numerator",
    "flat_cases": "d=0 and H identically zero are classified separately; constant-degree constraints have constant truth status",
    "mean_variance": "stationary state-observable moments only; d=2 containing dimensions 2+3+2, hence <=6 nonflat stationary roots per cell",
    "root_bound_is_not": "numerical isolation, coefficient zero decision, complete cost, or encoded candidate feasibility"
  },
  "analytic_examples": [
    "D=beta=s=h=1, a in [1/4,1], fixed activity indicator y>=1 and age reward 0: p=exp(-1)*(exp(a)-1)/(1+a)",
    "lambda=2 mean-minus-variance F=2*p^2-p: one formal interior minimum, no numerical root computed",
    "P(p)=p^3/3-9*p^2/40+p/20: exactly two formal interior stationary points, disproving transfer of the single-ratio one-root rule",
    "G(p)=-(p-1/5)^2>=0: one real feasible tangent point, no encoded feasibility claim"
  ],
  "execution_accounting": {
    "new_scientific_execution_attempts": 0,
    "new_numerical_root_solves": 0,
    "new_source_model_evaluations": 0,
    "new_native_executions": 0,
    "new_model_executions": 0,
    "new_real_user_observations": 0,
    "frozen_experiment_reruns": 0,
    "production_writes": 0,
    "git_ref_updates": 0,
    "measured_cpu_rss_latency_claims": false,
    "note": "Only text authoring and immutable Git blob preservation/readback. Formal cost bounds are not measured counters."
  },
  "remaining_requirements": [
    "root/zero/multiplicity certificates under frozen arithmetic and resource limits",
    "complete source, tail, age and coefficient provenance",
    "actual encoded value and every protection revalidation",
    "global objective bounds retained for all feasible regions",
    "independent next-use benefit and current owner authorization"
  ],
  "preservation": {
    "local_executor_status": "offline at authoring",
    "local_file_written": false,
    "root_library_handoff_pending": true,
    "immutable_git_blobs_only": true
  }
}
