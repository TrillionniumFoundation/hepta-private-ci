# Persistent local HCSN renewal kernel

This continuation introduces `HcsnRenewalConfigV1` as a real implementation of
the existing sealed `CellKernelV1` contract in `codex-hepta-neuron`. It implements
the local two-state Direct Stem renewal profile with full Q56 state and a
deterministic fixed-duration flow, distinct from existing linear Temporal kernels
and the separate legacy `x/v/b` phase implementation.

## State and ownership

The existing generic owner and typed journal retain authority. No additional
state store, journal format, migration authority or test configuration is
introduced. The durable journal stores its original typed ticks and receipts;
cold reopen reconstructs the complete Q56 checkpoint by deterministic replay.
Replay of an existing completed request returns its recorded receipt without
re-encoding input or invoking the model fixture again.

The checkpoint includes `[boundary, ready]`, fixed configuration identity,
scope/objective/body identities, predecessor and complete input bindings,
sequence, monotonic physical ordering time, accumulated model time and its
digest. Q56 low bits remain part of the next step and checkpoint digest. Public
Q24 activations are projections for the output contract and do not replace the
high precision recurrence state.

| Contract | Behavior |
| --- | --- |
| Fixed model duration | Q24 in `[1,2^24]`, independent of physical event ordering |
| Model clock | Checked `sequence * model_step_q24`; overflow rejects before stepping |
| Physical clock | Strictly increasing, positive monotonic microseconds |
| Input identity | Binds complete drive/prediction vectors and their original digests |
| Parameter identity | Binds model, normalization, generation, width, duration and initial states |
| Reset | Resets both states and model time through the existing reset path and fences prepared work |
| Cold reopen | Replays deterministic ticks and checks original receipt/state identities |
| Configuration mismatch | Changed duration, initial state or model binding cannot reopen an old journal |

The configuration can be supplied directly to the generic owner or role wrapper.
It is not added to `CellMixedKernelV1` in this slice; that public enum needs
coordinated consumer updates.

## Numerical statement

[NUMERICS.md](NUMERICS.md) identifies the channels and local ODE, Q56 exponential
approximation, all rounding choices, the `nu = 3/2` uniformization map, 24
retained Poisson terms plus the `P^24` remaining-mass assignment, and the positive
remaining-mass cap. It proves box preservation separately from the one-step
continuous-flow error bound of `2^-36` on the declared domain. The bound uses
explicit global inequalities rather than a fit to numerical samples. It does
not establish dense learned-feedback stability or model quality.

The independent Decimal experiment uses 90 digits of precision, 320 channel/flow
cases and 24 endpoint cases. It covers `H=0`, `H=1`, equal rates, shortest/longest
duration, extreme states and three cases that trigger the weight cap. Maximum
observed state error was approximately `2.492e-16`.
[ERROR_BOUND_CHECK.json](ERROR_BOUND_CHECK.json) checks the separate rational
inequalities in the global derivation. Full cases and measurements remain under
`numeric_run_01`.

## Rust validation

The parent coordinator ran actual ROG validation. V1 failed to compile because
two nested test modules needed explicit `pretty_assertions::assert_eq` imports;
that failure is retained. After those imports, V2 completed with **422 tests
passed and one skipped entry point**. Twelve new normal tests actually passed.
The ignored entry point is explicitly invoked by the subprocess parent test.

The parent recovery test launched seed/resume processes with PIDs 1260367 and
1260369, from parent PID 1260365. It compared complete Q56 state, model clock,
checkpoint identity and the next actual result against continuous execution.
Replay of an existing committed request produced zero model-fixture readbacks.
These tests use a recorded model test double; they exercise the real numerical
kernel/journal/recovery path and do not establish model training or intelligence
gains.

The parent-owned run is ROG job `1a2c790cc43-49c7-2411c`, exit zero. Its full log is
`/home/qian-qi/hepta-cell-main-0a2c-20261230/continuation-rust/neuron-full-v2.log`.
[SOURCE_OBSERVATION.json](SOURCE_OBSERVATION.json) records the reported run,
source identities, V1 failure and parent ownership of final `fix`/`fmt`. The
child does not claim a duplicate Rust run.

## HIA continuation and remaining boundary

[The Q56 HIA continuation](../hia_q56/README.md) implements exact positive
multiplication and two affine `P` components with bounded u64 limbs. Its three
actual emitted ELFs matched the independent reference on all 768 frozen native
calls. Core admission and encoding passed. Independent all-input native
refinement remains unsupported by the installed shift/division proof profile;
no native production qualification or adoption is claimed.

This kernel does not implement a trained dense backbone, learned duration,
parameter learning, automatic state-schema migration, closed-loop model/learner
gain certification, or a complete RSI system. Those require separate evidence.
The closure here is the bounded local renewal kernel with full precision state,
checked time, existing typed ownership, real reset/reopen tests and independent
process next-result reproducibility.
