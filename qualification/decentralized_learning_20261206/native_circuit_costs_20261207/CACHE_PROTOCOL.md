# Authenticated observation reuse cost protocol
Frozen before implementation and optimized measurements.
Base local source: 3750f7b706e2dad404ceb9a31c125b6b3887b2a2; formatted codex-rs a86b58bd67e41ae60a1c85f4011ff42752915a44.
Unchanged release baseline protocol: 3063496f108547cc74e109d0196bf39211209c11.
Actual baseline release binary SHA256 02011625251bbf85186c3923364327887446d8141b7dd0b20d68f5c5ab268af1.
Initial two-request control completed with all non-timing fields exactly equal to frozen debug models; no fresh data used.

## Hypothesis and scope
Repeated simulation of the same source in every candidate dominates the measured native search. Within a single immutable, bounded, synthetic FitRequest, construct private numerical observations by actually invoking the original authenticated transport on canonical pairs [0,1], [2,3], [4,5], [0,6]. Cache each source's received state and packet counters for each exact episode/policy/fault, then assemble the two-source numeric feature vector for each of 21 candidate pairs.
There is no raw input-to-state shortcut. Every cached numeric value must come from the actual native receiver after its existing checks. The duplicate source 0 must agree in values and counts across the two different profile domains. All four canonical pair executions are charged.
The original source state, fault selection, sequence checks and accepted values are per-source. Different profile hashes affect actual packet authentication but not the resulting valid per-source numeric value. A proof and all-pair edge-case comparison must establish that limited factorization. This does not make a packet authenticated under one profile valid under another.
The cache is private, process-local, not deserializable, and scoped to this immutable request. It supplies numerical training features, never Replay, ModelUpdate, consent, Evaluation, adoption, current authority or reward. Public synthetic keys and DENY_ALL remain unchanged. Existing inference still executes the original transport.

## Frozen workloads and comparisons
Use only two previously fixed fit requests: task66231 SHA256 00cada4b0032a55aff2129a94ecfb612dcc8796b92e86a1230f3a3432d7d8e63 and task66323 SHA256 d583b374d342269448ea0b88f6e05b4f0e66a7bf71b779074644ad7705abd60c.
Preserve all 84 candidates, original 168 fits per request, original ridge objective and native decoder, exact validation criteria, heads, plan/training digests and selection. No new hyperparameter search or labels.
Compare every model field other than elapsed timing and actual whole-search wire cost fields exactly. Separately require the cached receipt's logical full-candidate wire counters to equal the baseline wire counters. Its physical-execution counters must record only the actual canonical-cover executions, including duplicate source 0; never substitute logical deployment counters for work actually performed.
Cached complete_fit timing must include cache construction, table lookup, native fits and selection. The outer command also includes parsing, serialization and file output. Report full child CPU, wall time, RSS, binary/source/input hashes, raw logs, compile time and comparison overhead. Timing fields are nested and not additive.
No new fresh predictions or quality claims are needed for this cost experiment: exact candidate artifact and validation parity is the primary gate.

## Verification before measurement
1. Compare the original transport with the factorized observation for all 21 pairs, four policies and all three original fault modes on edge-case episodes with absent, zero, negative, repeated, early and last-tick arrivals. Compare full values and all packet counts.
2. Compare complete original and cached fitted candidate objects on a small independently authored request, ignoring only the documented elapsed fields and actual physical wire cost differences. Preserve and compare logical full-candidate counts separately.
3. Scoped just test; retain failed attempts. Build the actual release candidate before measurement. Retain the tested source and binary. Final fix/fmt follows repository guidance and is recorded separately, without a purely stylistic test rerun.

## Measurement order and interpretation
Use the same newly built release binary for both original fit (A) and fit-cached (B).
Task66231 order A1 B1 B2 A2; task66323 order B1 A1 A2 B2. Two executions per mode/task, eight processes and 1,344 actual fits in this measured comparison. Keep first launches, failures and signing/startup costs; no warm-up discard or retry. Original source data and frozen baseline model remain the reference.
Assert numerical identity for every run before claiming a speed difference. Report both raw per-run wall/CPU and paired aggregate ratios; this small bounded experiment is not a general performance distribution or BP comparison. Report build and all earlier qualification costs separately.
Failures remain failures and all numerical mismatches block the optimized claim. No test data, selection rule, regularization or tolerances may change after inspection. No external model calls, GPU work, network throughput or useful-work settlement is claimed.
