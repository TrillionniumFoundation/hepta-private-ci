# Hepta Continuous Spiking Network: audit and continuing research

This work audits the existing HCSN implementation and tests a specific proposal: use an endogenous reset boundary, same-generator value/risk channels, and continuous boundary messages to build a trainable regenerative network. It retains proofs, counterexamples, source identities, prospective protocols, failed hypotheses, complete results and independent recounts. The research branch is separate from the default branch.

The main explanation is [REPORT_ZH.md](REPORT_ZH.md). The exact scope of each mathematical model is recorded in [MODEL_REGISTRY.md](MODEL_REGISTRY.md); results from different generators, boundary conditions or transmission delays must not be combined into one theorem. [BLOCKERS.json](BLOCKERS.json) distinguishes scoped completions, refuted universal claims, observed negative results, active work and remaining goals. It does **not** say that the original large-model goal has been completed.

## Current findings

Same-generator value, discounted first-passage risk, regenerative counting and an optimal reset boundary can be constructed. An elementary family gives an exact cost sensitivity `dU/dK = -N`. A separate engineered nonlinear family makes two analytic channels appear in the actual drift, with important restrictions described in its proof. A new gauge family preserves a prescribed linear reward while extending the actual generator, elementary value/risk, stationary rate, delayed continuum flow and alpha derivative consistently. Its three-equilibrium and outer-branch spectral conclusions persist on an unquantified nonzero-alpha neighborhood. Complete density/age numerical operators support full JVP and VJP; a positive transmission delay also permits a global continuum existence and uniqueness theorem under the stated conditions. A scoped finite-time continuum Fréchet theorem now treats compatible initial data, boundary shapes, forcing and controller parameters. Another analytic reward family permits four exact conditional readout moments, while retaining the memoryful absorption-flux problem.

Two strong shortcuts are false. A boundary and two ordinary moments do not determine arbitrary population transients. A guard and positive refractory period do not guarantee a continuously finite instantaneous-feedback flux for every admissible initial law. Explicit counterexamples are retained. Adding positive transmission delay changes the model and resolves the second issue in a declared class; it does not retrospectively qualify the zero-delay audio experiment.

The first full population audio comparison completed three frozen seeds on one actual HeptaRuntime-managed Colab CPU allocation. At 30 process-CPU seconds per model/seed, its mean new-domain development accuracy was **12.9861%**, compared with 76.2500% for leaky, 77.6389% for LIF and 67.7778% for the small Transformer. All population parameters changed and numerical gates passed, but the task result is negative. A separately preregistered compiled-only follow-up has also completed all three seeds on that allocation: 69–70 updates instead of 32, and mean new-domain accuracy **21.3889%**. Actual update throughput increased **2.1075 times**; the task still trails the retained baselines. Its source/protocol was published before fitting at `c967b29e665ef5f1a31994957a3e727b67442f6c`; all outcomes and further mathematical qualifications are at `af2c20585fc2cb973a23521aaa3a5f67c5b914d6`. The original negative endpoints are immutable.

## Evidence index

| Question | Evidence |
|---|---|
| What was actually read and implemented in the repository? | [Audit scope](audit/SCOPE.json), [main implementation](audit/MAIN_IMPLEMENTATION_AUDIT.md), [additional WSP branches](audit/WSP_PROGRESS_ADDENDUM.md) |
| Can the value, risk, boundary and generator be consistent? | [Nonlinear optimal-reset calculation](theory/README.md), [elementary dual channels](theory/dual_channel_closed_form/README.md), [actual nonlinear force construction](theory/nonlinear_force_channels/README.md), [unified nonlinear gauge family](theory/gauge_nonlinear_generator/README.md) |
| What happens for a moving boundary and repeated reset? | [Affine-boundary analysis](theory/README.md), [full population operator](theory/population_operator/README.md) |
| Can two channels or finitely many ordinary moments close the exact state? | [Finite-closure obstruction](theory/no_finite_closure/README.md) |
| Does positive feedback generate the intended phases? | [Regenerative stationary/spectral analysis](theory/regenerative/README.md), [guarded feedback](theory/guarded_feedback/README.md) |
| Are all instantaneous-feedback transients globally regular? | [Zero-delay obstruction](theory/zero_delay_obstruction/README.md) |
| What model has a global existence theorem and full numerical gradients? | [Positive-delay theorem](theory/transmission_delayed_guard/README.md), [delayed implementation](theory/delayed_population_operator/README.md) |
| Is the complete continuum solution differentiable? | [Function spaces, proof and fixed direction check](theory/continuous_frechet/README.md) |
| Can analytic readouts be evaluated through fewer observables? | [Conditional moments and their limits](theory/analytic_readout_moments/README.md) |
| Can weights be written directly under stronger supervision? | [Trajectory compiler](theory/operator_programming/README.md), [delayed parameter identifiability](theory/delayed_controller_identifiability/README.md) |
| Does hidden-weight editing beat BP on the retained audio task? | [Receiver experiments](receiver/README.md) and report section 7 |
| Does the full population train and win on real audio? | [All three seed results](audio_population/results/RESULTS.md), [independent recount](audio_population/results/INDEPENDENT_RECOUNT.json), [actual execution costs](audio_population/cloud/CLOUD_EXECUTION_RESULTS.md) |
| What is faster, and has it improved training? | [Equivalent CPU helpers](theory/population_acceleration/README.md), [all compiled training outcomes](audio_population/stage2_compiled/results/RESULTS.md), [full-step C candidate](theory/population_step_compiled/README.md) |
| Did the mathematics actually run through the requested cloud service? | [First cloud replay](cloud/PROTOCOL.md), [second cloud replay artifacts](cloud/population_results/) |

The code and scientific records are the deliverable. Native runtime integration of this new complete model, large-scale/all-modal quality, and a measured complete-training advantage remain separate goals. This directory is not a security audit or a claim that every line in every remote branch has been semantically reviewed. No 20-hour completion claim or scheduled continuation task is implied by a commit.

[REPRODUCE.md](REPRODUCE.md) gives verified entry points, separate-output requirements, source identity checks and the scope of reproducing a CPU-budgeted experiment. Native integration work has its own [source audit](audit/NATIVE_POPULATION_INTEGRATION_REVIEW.md).
