# Equal-draw stratified OCE diagnostic

Frozen before this pilot, after seeing the earlier calibration and oracle runs. This is an adaptive mechanism follow-up, not a preregistered generalization study.

## Fixed inputs and comparison

- Reuse the exact v2 manifest, first 512 training inputs, retained initial generator/controller, reward, cost, gamma=5, and CPU float64 implementation. Do not read validation or test targets.
- Seeds 4103/5207/6301; each arm runs 60 model updates, batch 32, identical seed-indexed input batches, generator Adam 1e-4 and controller Adam 3e-4. All Adam state starts fresh.
- `oracle_iid5_zero`: five independent with-replacement draws from the complete law, weight 1/5 for each, zero score baseline.
- `oracle_family5_zero`: one conditional draw from each exact model route family STOP/T/TI/I/IT, widths 10/100/100/10/100, weighted by that family's probability. Family weights are detached; the full selected log probability retains derivatives. A zero-mass family contributes exactly zero.
- Both arms use the exact current conditional CE5 as a detached oracle critic. No critic is trained. The same sampling seed+10000 defines separate random streams; different sampling constructions do not imply identical sampled paths.
- Both arms differentiate selected reward and log probability before any optimizer step. Do not use a different leave-one-out baseline per family: its score expectation need not vanish within a family.

## Scope and accounting

The comparison isolates this stratification choice at five selected draws and the same zero baseline. The earlier oracle K4 leave-one-out arm is not a matched stratification control. Every fit still enumerates and differentiates the complete 320-leaf graph and computes an exact oracle value. There is no sparse-execution, wall-time, FLOP, MAC, or end-to-end speedup claim.

Report 6 fits, 360 model/controller updates, zero critic-only updates, 57,600 sampled paths, all per-step family counts, per-trainable-array parameter deltas, Adam step clocks, sampling RNG state, and exact final CE0/CE5 on these same 512 training inputs. Retain every result, including inferior arms and unchanged arrays. Whole-tree forward work, diagnostics and oracle work must not be represented as five cheap executions.

## Independent finite-law diagnostic

On the first 32 training inputs at the common initial model, calculate the exact variance of the gradient estimator for the existing shared controller parameter beta[0], the STOP logit bias at every decision node. Derive its trajectory score from all visited decisions, verify its law-weighted expectation is zero and the mean OCE score gradient equals autodiff of exact CE5 to 1e-10. Compute the independent-input batch-mean variance analytically for iid5 and one draw per family. This single-coordinate, initial-state comparison does not establish the full gradient covariance or variance throughout optimization.

For scalar contribution g, one-per-family variance is sum_f P_f^2 Var(g|f); iid-F variance is Var(g)/F. Unequal family probabilities can make stratification worse. Tests must include a counterexample rather than asserting universal reduction.

## Stopping rule

Run the fixed six fits once after objective qualification succeeds. Do not select a best seed, extend a weak arm, or tune to the observed final values. A failed qualification starts no training; retain any failed receipt separately. Source, protocol and input digests are fixed in the source bundle before launch.
