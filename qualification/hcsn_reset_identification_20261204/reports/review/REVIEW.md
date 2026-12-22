# Independent source review of reset identification

Reviewed the new `reset_mixture.py`, `test_reset_mixture.py`, `gpu_experiment.py`, and prospective protocol without modifying those files. Also read the current-main `hcsn_pen_phase.rs`, `hcsn_pen_model.rs`, and `hcsn_candidate.rs`. Source identities and independent counterexample replays are in `regression.json`. The four research-source identities were rechecked after the parent froze its first cloud run and are identical to those in the independent regression record. This review does not change the frozen implementation or reinterpret later reproduction as original cloud output.

## Concrete defects found and repaired by the parent implementation

1. **An invalid event mark could become a true event.** Direct conversion to bool accepted NaN. The initial call with times=[1], events=[NaN], speeds=[1], support=[.25,.65], sigma=.6 returned valid-looking event likelihoods. The revised code validates the raw indicator domain before conversion; the same input is rejected.
2. **A valid event could fail due to an unused survival calculation.** The initial kernel computed survival for event rows. At time=1e10, speed=1, support=[.25,.65], sigma=.6, density logs are finite but survival subtraction is unresolved in binary64. The revised code computes survival only on censor rows; the event example now succeeds. Extremely ill-conditioned censor survival remains a declared numerical refusal, not a silently clamped probability.
3. **Invalid kernel matrices could produce apparently usable NaN results.** Negative entries, NaNs, and empty matrices were accepted by the initial evaluator. The revised input validation rejects these cases before an optimizer can return a NaN gap.
4. **A feasible line search could abort on a zero-probability trial.** The minimal concrete example is `A=np.repeat(np.eye(3), [1,3,6], axis=0)`. Near convergence, the fallback initially tried a vertex, at which some observed rows have zero probability; the evaluator raised instead of backtracking. The repaired solver treats that trial as infinite loss, backtracks, and returns weights [.1,.3,.6] within the declared gap tolerance.
5. **An integer-typed valid vertex failed NLL evaluation.** The initial `np.full_like` inherited integer dtype, so weights=[1,0] failed in `np.log`. The revised code converts and validates weights before computing the log mixture.
6. **Unused Hessians inflated iterative reference costs.** The initial EM and SLSQP paths unnecessarily constructed Hessians on every objective/gradient evaluation. The revised code separates Hessian construction and pairs SLSQP objective/gradient evaluation. This is necessary for a fair timing reference.

The receipt records rechecks of the actual repaired source, rather than merely checking that the textual changes exist.

## GPU protocol and implementation assessment

The candidate loss is current: each update is followed by a fresh loop-top objective/gap evaluation before termination. No stale final-loss bug was found. The fitter receives only the kernel matrix constructed from observed time, event/censor mark, and known drift. Latent reset category and uncensored future time are not supplied to any solver; true weights are used only for generation and evaluation.

The initial implementation used only the CUDA gap for the pass decision despite recomputing a CPU gap. The revised implementation records CPU and CUDA status, checks objective/gap agreement, and requires both gaps to pass. Import duration is now explicitly measured. The public warmup is bounded to twelve updates per method and its outcomes are retained. Fit timing now includes final weight export; whole-entry timing remains a separate scope.

Every method uses the same known kernel and uniform weights. Softmax Adam and L-BFGS operate in a different coordinate system from direct-simplex Newton/EM; the CPU SLSQP comparison makes this distinction visible. It is a practical reference, not a same-device speed comparison. One timing per fixed panel remains exploratory and must not be summarized as a generally reliable hardware speedup.

**Remaining first-run artifact limitation:** the correct-support and misspecified-support CPU control fits share the generated training/held observations at seeds 65131/66131, but the frozen implementation does not archive those control arrays. It records final control weights, gap, steps and held NLL, but does not retain the complete control Newton traces. The primary six panel train/held arrays and primary CUDA traces are archived by the implementation. The first run must not be described as having preserved every control's original raw data and trace. A subsequent exact-version regeneration can supply a separately identified reproduction, but cannot become an original cloud artifact retrospectively. This limitation was identified during review and retained when the first source was frozen.

The protocol correctly restricts the convex problem to observed post-reset intervals with known support, drift, noise and refractory duration. It must retain the first-only zero-information and hidden-renewal nonconvex counterexamples in its report. Fitting this synthetic model does not establish a repaired arbitrary-landmark transition kernel or an advantage of the original financial prices.

## Current native integration boundary

`hcsn_pen_phase.rs` parses exactly 10,664 bytes under HCSNPD01. It implements 24 deterministic phase cells, eight coordinate pairs, analytic threshold hits and reset to zero, and ten class logits. The binary format has no fields for a stochastic reset mixture, its support, physical diffusion noise or the proposed refractory parameter. The new learned distribution therefore cannot be represented as a valid patch to that model family.

`hcsn_pen_model.rs` binds that fixed family to signed artifact ownership, current registry and dataset/Replay lineage, and revalidates before actual prediction. Its output has `DENY_ALL` authority. This is read-only consumption of a registered frozen model, not a trainer or adoption mechanism for the new reset law.

`hcsn_candidate.rs` admits only the TaskLossBackpropagation handoff with positive optimizer-step count, 2–16 logical cells, and matching nonzero gradient metadata. A direct reset-likelihood solver must not fabricate such a BP receipt. Supporting the new model would require an explicit versioned model/observation family and appropriate analytic-learning outcome, followed by real independent evaluation, NoUpdate/adoption, serialization, cold load and use tests.

The new qualification directory can be published as research with no changes to existing runtime schemas or permissions. This read-only review does not assert that generic daemon, model deployment, CI, or multi-modal training blockers are closed.
