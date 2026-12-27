# T6: observed trajectories → PRED → actual-step interval gate

This is a bounded development experiment, not a production provider or an RSI acceptance test. Source preparation performs no training, native invocation or new statistical coverage experiment. The root reviewer freezes the source with `python3 -B build_bundle.py`, then runs the resulting `cloud_entry_t6.py` in the declared runtime. `build_bundle.py --check` only prepares an in-memory bundle preview; it creates no source lock or executable entry.

## Fixed data and comparison

Use environment seeds276001..276024, twelve of each gamma sign, H10. Each environment produces32768 complete behavior episodes from one continuous RNG stream with seed `environment_seed+17600000`. Actual action propensity is exactly1/2. Rewards and terminal feedback are Bernoulli signs scaled by1/5. The256/2048/8192/32768 budgets share prefixes of this same stream.

All786432 episodes and7864320 transitions are retained in `TRAJECTORIES.bin`:9-byte MAGIC followed by12 bytes per episode, exactly9437193 bytes on completion. The file and all24 world blocks have offsets, sizes and SHA-256 identities. Each prefix retains full counts, point model, confidence box and their identities, and the original prefix's digest. No trajectory subsampling or summary-only substitution occurs.

At each budget each world starts three independent fits from zero: `observed_unconstrained`, `observed_guarded`, `oracle`. Each uses16 full recursive-gradient steps, aggregate L2 normalization and eta=S/64. All288 fits generate4608 proposals and9216 actual native calls. Oracle repeats the same true-model fit at each budget for the explicit equal native/iteration comparison; it is not a same-information deployable baseline.

The observed fits receive no environment spec or true model. Known structural beta=3/5 and gamma=±3/20 are supplied. The oracle explicitly uses truth while fitting. These are source-level interfaces in one operator-controlled process; there is no independent data custody or security-isolation claim.

## Actual-step controls and records

The immutable native image is SHA-25689f1f72ae942c163dc481579fb56ccaf75512ae69a81641d7c512f514d27f099. A single fixed-rate `JournaledNativeUpdates` instance retains fsynced intent/return records. Before both calls, `PROPOSALS.jsonl` fsyncs the proposal's full identity, model/box digests, gradient/control, exact native arguments and sequence numbers. Completed rows record before, actual candidate, acceptance and next parameters. Zero gradients have a separate counter.

The actual integer delta must satisfy the squared L2 interval with tolerance4 raw Q32 units. Delta clipping or parameter projection aborts. The guarded arm computes `actual_step_lower_bound(box,before,candidate,H10,gamma)` and accepts exactly when numerator*100000000>denominator. Both other arms adopt the same actual candidate directly. Rejected candidates still incurred both native calls and their full guard computation. Guard/rejection CPU and wall costs are recorded through the decision; total fit cost also includes log writes and final fsync.

All fits, proposal records and native receipts are durable before `FIT_COMMIT.json` is written. Assessment rereads those persisted files and verifies their identities, including the complete binary trajectories. Only then are exact11-component model coverage and true-model gains diagnosed. Oracle truth access occurred earlier by explicit design.

## Assessment and uncertainty

Evaluation is binary64 expected Bellman NDU in the same fixed true model, not performance in unseen worlds. Retain all288 final rows, all96 eleven-component coverage checks and every guarded proposal's true gain/lower bound. Report false accepts, rejected but beneficial candidates, and any lower-vs-binary64 discrepancy using the declared1e-12 diagnostic tolerance. Statistical negative outcomes remain results.

The primary endpoint is largest-budget observed_guarded gain over zero. Report every other budget/arm and same-budget guarded-minus-unconstrained. Use one common10000-replicate bootstrap plan, seed776001, resampling twelve families separately within each seed-parity stratum; linear-interpolated2.5/97.5 percentiles are descriptive development intervals. Secondary comparisons have no multiplicity correction. Different accepted-update counts and extra guard work remain visible; no equal-FLOPs or full-system net-benefit claim is made.

## Limits and failures

The launcher uses child CPU220s, wall240s, address space1GiB, per-file32MiB, core dumps disabled; the caller uses outer300s and profile600s. Source bundle:<=1MiB and64 regular files; cloud entry:<=262144 bytes. Source hash, member validation and protocol limits are checked before execution.

Python exceptions produce `FAILURE.json`; native traps or timeout are reported by the outer process. The outer launcher archives raw stdout/stderr, protocol/lock and every available result file even for failure, then exits nonzero. An unresolved native intent is never retried or counted as zero. No replacement seeds, silent reruns or fallback success path are provided.
