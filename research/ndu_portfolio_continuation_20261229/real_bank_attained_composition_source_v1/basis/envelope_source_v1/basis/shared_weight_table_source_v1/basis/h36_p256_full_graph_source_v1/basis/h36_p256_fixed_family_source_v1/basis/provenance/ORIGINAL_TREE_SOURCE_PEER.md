{
  "candidate_imports": 0,
  "candidate_source_freeze": {
    "bytes": 5083,
    "path": "/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/causal_information_tree_solver_source_v1/SOURCE_FREEZE_V1.json",
    "sha256": "1cd986cd05e65b1c05df85153b49c2d01adbedfd6f09a456ef029299875a60e4"
  },
  "findings": [],
  "limitations": [
    "This is source/mathematical review, not a scientific qualification result; finite-root termination/precision/error paths and all counters remain to be actually qualified.",
    "The valid-domain intersections use declared prior knowledge. An arbitrary Interval, conditionally_known_fee flag or returned policy does not establish real data, budget or owner authority.",
    "The uniform TV/fee/terminal error bounds must be proved externally on all common histories/actions. Unknown errors may not be replaced with zeros.",
    "The policy guarantee requires a fully observable perfect-recall history tree; hidden-state aliases, action-set changes, random unmodelled fees and unequal event clocks are outside scope.",
    "Global mutable WORK diagnostics are counters in a trusted sequential run, not complete CPU accounting or concurrent budget control.",
    "No numerical root, ODE, model, native, media or provider action was performed."
  ],
  "manual_checks": [
    {
      "detail": "Exact Problem/Node/Action/Branch/Interval nominal types, tuple sizes, 64-bit nonnegative rational probability fields, exact sum-one, ASCII bounded distinct per-node action names, nonempty actions and declared conditionally known fees are checked.",
      "id": "T01",
      "result": "PASS",
      "topic": "Finite immutable grammar"
    },
    {
      "detail": "Every nonroot has exactly one incoming branch including probability-zero branches; reachability and depth queue reject disconnected cycles and merging. All leaves are exactly horizon 0..4. Arbitrary input numbering is handled by reverse depth order.",
      "id": "T02",
      "result": "PASS",
      "topic": "Full histories and fixed clock"
    },
    {
      "detail": "Terminal and fee intersections are sound when the Problem denotes actual terminals in [-4,0] and conditionally known fees in [0,1/32], as declared. These are mathematical input assumptions, not real-owner or data-provenance checks. Empty intersections reject.",
      "id": "T03",
      "result": "PASS_WITH_SCOPE",
      "topic": "Prior domain information"
    },
    {
      "detail": "For the exact frozen beta and M=4, beta*M<=1. Partial derivative of Phi is p_j*(1-beta*(v_j-mu)/sqrt(1+variance)), nonnegative on the closed box, and the derivative row sum is one. Constant vectors give endpoints -4 and 0, so Phi maps the box into it.",
      "id": "T04",
      "result": "PASS",
      "topic": "Full-box coordinate monotonicity"
    },
    {
      "detail": "Nonnegative rational weight intervals and integer-grid point intervals enclose true exact-law mean and second moment. Taking mean into [-4,0] and second into [0,16] preserves truth. square() correctly handles negative interval orientation.",
      "id": "T05",
      "result": "PASS",
      "topic": "Outward moments at endpoints"
    },
    {
      "detail": "v_lo=max(0,m2_lo-(mu^2)_hi), v_hi=min(4,m2_hi-(mu^2)_lo) encloses variance because the range width is4 and Popoviciu gives4. The incoherent rectangle is allowed; clipping its computed Phi enclosure to [-4,0] preserves the true risk of each endpoint vector.",
      "id": "T06",
      "result": "PASS",
      "topic": "Variance and risk clipping"
    },
    {
      "detail": "Lower vector risk lower minus fee upper and upper vector risk upper minus fee lower bracket the action backup by coordinate monotonicity and fee antitonicity. All targets are in [-4-1/32,0]. The same original inverse additionally proves its entire target interval lies in the image before returning.",
      "id": "T07",
      "result": "PASS",
      "topic": "Complete action targets"
    },
    {
      "detail": "The exact frozen parameters satisfy rho=4*lambda and the fixed closed-box fee condition. logcosh(4)<=4 yields h(-4)<=-4-4*(rho-lambda), strictly below -4-1/32. Executable arithmetic still uses the original outward h endpoint and rejects if it cannot establish the image condition; this review does not replace its runtime gate.",
      "id": "T08",
      "result": "PASS_WITH_SCOPE",
      "topic": "Invariance margin"
    },
    {
      "detail": "Inductively each child lower bounds the recursively constructed child's policy. Selecting the maximal action lower then using those same child policies gives one complete policy with value at least the returned lower. The upper is max over action upper bounds and covers the optimum. The returned upper is not advertised as that chosen policy's own tighter upper.",
      "id": "T09",
      "result": "PASS",
      "topic": "One actual lower policy"
    },
    {
      "detail": "For every one consistent true assignment covered by the declared intervals, the same selected policy lower and optimal upper hold. No simultaneous independent attainment of different interval corners is assumed.",
      "id": "T10",
      "result": "PASS",
      "topic": "Uncertain terminal and fee intervals"
    },
    {
      "detail": "At most64 action backups/inverse calls,128 risk-point calls,1024 accumulated probability terms. In this strict tree a tighter edge-derived bound is possible but unnecessary. Validation/Fraction/formatting/host CPU is not included in these counters; actual resource qualification remains pending.",
      "id": "T11",
      "result": "PASS",
      "topic": "Bounded work"
    },
    {
      "detail": "Zero total mass gives |E_p f-E_q f|<=osc(f)*TV. Evaluating Var_p=min_c E_p(v-c)^2 at q's mean and reversing the comparison gives |Var_p-Var_q|<=M^2*TV. Both means lie in[-M,0], so that minimization range suffices.",
      "id": "T12",
      "result": "PASS",
      "topic": "Total-variation moment bound"
    },
    {
      "detail": "sqrt(1+x) is1/2-Lipschitz for x>=0. Thus Phi difference <=(M+beta*M^2/2)*TV. With same in-domain child vector, known fees and g Lipschitz C, the backup perturbation is C*((M+beta*M^2/2)*TV+fee_error).",
      "id": "T13",
      "result": "PASS",
      "topic": "One-node model perturbation"
    },
    {
      "detail": "model_error_bound reverses root-to-leaf error tuples, applies outward C=1/(1+rho-lambda) and factor4+8*beta, adds each layer's deterministic fee error, and safely clips each sup bound to4 because both actual values remain in the box.",
      "id": "T14",
      "result": "PASS",
      "topic": "Layer recurrence and code"
    },
    {
      "detail": "Same history space, legal actions, clock and a common feasible policy class are necessary. Max preserves the uniform E_n bound. For the returned policy, true optimal regret <=(U-L)+2E0, and min(4,...) is sound. No implicit calibration or feasibility alignment is supplied by the helper's Interval argument types.",
      "id": "T15",
      "result": "PASS_WITH_SCOPE",
      "topic": "Optimal values and policy transfer"
    },
    {
      "detail": "Zero-weight branches remain distinct histories with legal continuations and a complete policy; they cannot break sum-one or monotonicity. max over input-order action indices gives a deterministic first-tie rule.",
      "id": "T16",
      "result": "PASS",
      "topic": "Zero probabilities and tie handling"
    },
    {
      "detail": "The three P256 source files are declared exact copies and are physically rehashed by this review writer. The old census risk_backup restricted to[-1,0] is not reused. This abstract tree solver does not read media, owner state, train bank or actual future observations and does not change any8+1 experiment.",
      "id": "T17",
      "result": "PASS_WITH_SCOPE",
      "topic": "Dependency and scope separation"
    }
  ],
  "mechanical_readback": {
    "all_source_and_basis_exact": true,
    "candidate_imports": 0,
    "files": 20,
    "identities": [
      {
        "bytes": 5083,
        "path": "/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/causal_information_tree_solver_source_v1/SOURCE_FREEZE_V1.json",
        "sha256": "1cd986cd05e65b1c05df85153b49c2d01adbedfd6f09a456ef029299875a60e4"
      },
      {
        "bytes": 83,
        "path": "/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/causal_information_tree_solver_source_v1/science_repo/causal_information_tree_v1/__init__.py",
        "sha256": "951fb8d0ed5307a54735732ff4ab2bc49c3993af623fd2dce451a5268c74aeb5"
      },
      {
        "bytes": 5071,
        "path": "/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/causal_information_tree_solver_source_v1/science_repo/causal_information_tree_v1/tree_contract.py",
        "sha256": "0b74ac4a3422f841d1ee8bab09096d8cce34a3259c38f3cf1f631aa7e10b849b"
      },
      {
        "bytes": 5034,
        "path": "/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/causal_information_tree_solver_source_v1/science_repo/causal_information_tree_v1/tree_solver.py",
        "sha256": "f0e8a86f1a599b40d201bccf504a2e3884e3c5de87a33743181cac81dc834ed4"
      },
      {
        "bytes": 6146,
        "path": "/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/causal_information_tree_solver_source_v1/MODEL_ERROR_AND_SOLVER_V1_ZH.md",
        "sha256": "6ec877ca32f35a14635ec30289f1a46c9557e822186315206f06b0654843c6e6"
      },
      {
        "bytes": 929,
        "path": "/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/causal_information_tree_solver_source_v1/DECLARED_SCOPE_V1.json",
        "sha256": "2213c8e45099f6d6e1aa314cd0bd5227eeb64d02ce517e535b6dd7210d243a70"
      },
      {
        "bytes": 3433,
        "path": "/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/causal_information_tree_solver_source_v1/SOURCE_PINS_V1.json",
        "sha256": "4a58aa44738894ba97daf497455eabea2a6de29130b67a514f6cbfcf933f1340"
      },
      {
        "bytes": 2574,
        "path": "/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/causal_information_tree_solver_source_v1/WRITE_SOURCE_ONLY_V1.py",
        "sha256": "6f8fa98f2c32390326be29c553865f8f7e4bf8fca6a1cb7e48d3f47fe3e7d4f0"
      },
      {
        "bytes": 63,
        "path": "/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/causal_information_tree_solver_source_v1/science_repo/finite_census_interval_v2/__init__.py",
        "sha256": "4a9eb6400ec935af0ab3557639ac74c961c74276380644c913256605b6086fbe"
      },
      {
        "bytes": 4212,
        "path": "/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/causal_information_tree_solver_source_v1/science_repo/finite_census_interval_v2/interval_fixed.py",
        "sha256": "d68df2c2bf362c7e3bece5b2a5beb6d828573f36b7ca77fb5c89883d521ece05"
      },
      {
        "bytes": 3927,
        "path": "/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/causal_information_tree_solver_source_v1/science_repo/finite_census_interval_v2/elementary.py",
        "sha256": "c489e78bc1a1ffe638ce1c78d96e49e8c594f0527ae28811c7871f47872d0c2c"
      },
      {
        "bytes": 8292,
        "path": "/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/causal_information_tree_solver_source_v1/SOURCE_READBACK_V1.json",
        "sha256": "f3c2846c8b862ae47703711e9a975372bfc4dbc4c0eda6a0c3441a6ce10baf51"
      },
      {
        "bytes": 63,
        "path": "/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/finite_census_interval_source_v2/science_repo/finite_census_interval_v2/__init__.py",
        "sha256": "4a9eb6400ec935af0ab3557639ac74c961c74276380644c913256605b6086fbe"
      },
      {
        "bytes": 4212,
        "path": "/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/finite_census_interval_source_v2/science_repo/finite_census_interval_v2/interval_fixed.py",
        "sha256": "d68df2c2bf362c7e3bece5b2a5beb6d828573f36b7ca77fb5c89883d521ece05"
      },
      {
        "bytes": 3927,
        "path": "/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/finite_census_interval_source_v2/science_repo/finite_census_interval_v2/elementary.py",
        "sha256": "c489e78bc1a1ffe638ce1c78d96e49e8c594f0527ae28811c7871f47872d0c2c"
      },
      {
        "bytes": 5421,
        "path": "/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/finite_census_interval_source_v2/SOURCE_FREEZE_V2.json",
        "sha256": "af1c7f320e0ba178e0bc9bbbc582536318261ae6c216f42f9bed849e4e37e1ce"
      },
      {
        "bytes": 13289,
        "path": "/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/causal_information_tree_ndu_source_v2/CAUSAL_INFORMATION_TREE_NDU_V2_ZH.md",
        "sha256": "3ea17fc564744d84b56b16f158d0d4b2223ee322f024e843720625159c2472d7"
      },
      {
        "bytes": 2335,
        "path": "/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/causal_information_tree_ndu_source_v2/SOURCE_FREEZE_V2.json",
        "sha256": "491993eb5e1398221b30c1dd73bb8c5e85d4715daa0f69c307864a238ff12377"
      },
      {
        "bytes": 3274,
        "path": "/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/natural_inputs/causal_information_tree_source_review_v2/DELTA_REVIEW_V2.json",
        "sha256": "b64250e5600f9c1f2ba66c9b66536fed744e3f3f67376527b7676ae0ca434a99"
      },
      {
        "bytes": 8292,
        "path": "/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/natural_inputs/finite_census_interval_source_review_v2/DELTA_REVIEW_V2.json",
        "sha256": "4fe5fd3954b102a7062573f5a5133854cf9a7abcaaeaa78a16ab1b223b3d0622"
      }
    ],
    "numeric_evaluations": 0,
    "original_sources_unchanged": true,
    "source_freeze_identity": {
      "bytes": 5083,
      "path": "/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/causal_information_tree_solver_source_v1/SOURCE_FREEZE_V1.json",
      "sha256": "1cd986cd05e65b1c05df85153b49c2d01adbedfd6f09a456ef029299875a60e4"
    }
  },
  "media_reads": 0,
  "model_calls": 0,
  "native_calls": 0,
  "numeric_evaluations": 0,
  "original_source_changes": 0,
  "proof_summary": {
    "lower_policy": "L_i <= B_a(pi_descendants) <= V_i^star <= U_i. The chosen a maximizes its outward lower; every descendant policy is the one already stored in the same Solution.",
    "transfer": "V_true^star - V_true^pi <= (V_est^star + E) - (V_est^pi - E) <= U-L+2E.",
    "tv_variance": "Var_p(v)-Var_q(v) <= E_p[(v-mu_q)^2]-E_q[(v-mu_q)^2] <= M^2 TV; exchange p,q for the absolute bound."
  },
  "reviewed_files": {
    "DECLARED_SCOPE_V1.json": {
      "bytes": 929,
      "path": "/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/causal_information_tree_solver_source_v1/DECLARED_SCOPE_V1.json",
      "sha256": "2213c8e45099f6d6e1aa314cd0bd5227eeb64d02ce517e535b6dd7210d243a70"
    },
    "MODEL_ERROR_AND_SOLVER_V1_ZH.md": {
      "bytes": 6146,
      "path": "/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/causal_information_tree_solver_source_v1/MODEL_ERROR_AND_SOLVER_V1_ZH.md",
      "sha256": "6ec877ca32f35a14635ec30289f1a46c9557e822186315206f06b0654843c6e6"
    },
    "SOURCE_PINS_V1.json": {
      "bytes": 3433,
      "path": "/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/causal_information_tree_solver_source_v1/SOURCE_PINS_V1.json",
      "sha256": "4a58aa44738894ba97daf497455eabea2a6de29130b67a514f6cbfcf933f1340"
    },
    "elementary.py": {
      "bytes": 3927,
      "path": "/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/causal_information_tree_solver_source_v1/science_repo/finite_census_interval_v2/elementary.py",
      "sha256": "c489e78bc1a1ffe638ce1c78d96e49e8c594f0527ae28811c7871f47872d0c2c"
    },
    "interval_fixed.py": {
      "bytes": 4212,
      "path": "/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/causal_information_tree_solver_source_v1/science_repo/finite_census_interval_v2/interval_fixed.py",
      "sha256": "d68df2c2bf362c7e3bece5b2a5beb6d828573f36b7ca77fb5c89883d521ece05"
    },
    "tree_contract.py": {
      "bytes": 5071,
      "path": "/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/causal_information_tree_solver_source_v1/science_repo/causal_information_tree_v1/tree_contract.py",
      "sha256": "0b74ac4a3422f841d1ee8bab09096d8cce34a3259c38f3cf1f631aa7e10b849b"
    },
    "tree_solver.py": {
      "bytes": 5034,
      "path": "/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/causal_information_tree_solver_source_v1/science_repo/causal_information_tree_v1/tree_solver.py",
      "sha256": "f0e8a86f1a599b40d201bccf504a2e3884e3c5de87a33743181cac81dc834ed4"
    }
  },
  "reviewer": "general_ndu_solver",
  "schema": "hepta.causal-information-tree-solver-independent-review.v1",
  "scientific_executions": 0,
  "scope": "Independent full read of tree_contract.py, tree_solver.py and model-error proof; read exact inherited fixed-grid and elementary primitives. No candidate import or evaluation.",
  "status": "PASS_SOURCE_WITH_SCOPE"
}
