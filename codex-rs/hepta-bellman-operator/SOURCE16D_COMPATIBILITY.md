# Source16d Bellman numerical profile

This crate retains the current root API and its `authoritative` module. The
`legacy_source16d_v1` namespace provides the numerical and serialized identities
from source commit `16d1daa65192b152b232d3536f0a87d1fea7b11f`. Its public model,
profile, control, prediction, and artifact types are distinct Rust types. No
implicit type alias converts a historical artifact into a current artifact.

## Features and default behavior

Cargo's default feature list remains empty. The historical namespace is present
by default so that its original owner-bound training, controlled work, reference
qualification, and pinned loading APIs remain reachable. Within that namespace,
the original `compatibility-api` conditions still gate the generic target
builders, generic V2 dataset verification, and compatibility prediction APIs.
The source's `cfg(test)` alternatives are also retained.

The current root API keeps its existing feature availability. Its independent
`qualification-unverified-input` feature, `authoritative` code, public exports,
and doctest setting remain in place. Enabling `compatibility-api` adds the
historical optional API; it does not switch the root implementation or rewrite
an artifact identity.

## Numerical and format boundaries

| Surface | Historical namespace | Current root |
| --- | --- | --- |
| Compatibility target multiplication | Original nearest rounding with half ticks away from zero; artifact v1 identity | Existing nearest ties to even; artifact v2 identity |
| Tabular artifact | Original source v1 identity and original source fitting/reading behavior | Existing v2 identity including the executed minimum-support parameter and stronger public-statistics checks |
| Reference sensor core | Original floor coverage/mesh calculation and v1 identity | Existing conservative coverage/mesh calculation and complete-candidate v2 identity |
| Controlled sensor core | Original floor calculation and v2 identity | Existing conservative calculation, bounded scans, portable index conversion, and v3 identity |
| Reference receipt | Original v1 input/target binding | Existing v2 full source-grid binding |
| Transition model | Original source v1 model/estimate identities and prediction behavior | Existing v2 exact-row identities and validation before prediction |

These are separate historical profiles, not equivalent digests or a data
migration. Existing versioned input and artifact bytes are not relabelled. The
historical loaded values and predictions retain their original deny-all
posture; compatibility does not activate an artifact or grant policy effects.

## Owner and final-use successor

The historical numerical module deliberately uses the current owner guards
when handling a real LedgerWriter. Historical `prepare_pinned_payload` and
`into_loaded` calls now supply the actual owner and current time. Both sides of
serialization/loading revalidate the retained dataset and work control.
Terminal-cell fitting retains the current frozen-at check and rejects a fit
that predates its freeze, as well as stale or corrected owner evidence.

This is an explicit guarded API successor, not a claim that the original
zero-argument handoff is unchanged. The original positive source tests keep
their data and assertions while passing owner/time; the four current late
preparation, final-load, cancellation, and empty-admission tests also run against
the historical numerical namespace. The current root handoff and all its tests
are preserved unchanged.

The source `memory_training.rs` module and its eight exports are restored at
the root using the original implementation. Its original seven owner-training
tests keep the source run-snapshot and unit-profile fixture identities. Those
fixtures live in their own integration binary so they cannot accidentally use
the different current-parent fixture bindings.

## Executable qualification scope

The default Cargo suite retains every current test and adds the original
source owner tests in `final_use_source16d`, the original controlled-sensor
integration tests, and the historical namespace's unit tests. The explicit
`source16d_compatibility` integration binary requires `compatibility-api` and
includes the original source owner tests, source sensor tests, and the four
current final-handoff regressions.

The historical subprocess-loading test launches its own fully qualified
`legacy_source16d_v1::loaded::tests::loaded_process_predicts_only_the_host_pinned_candidate`
selector. Its distinct-process, payload pin, generation, rollback, and
prediction assertions remain; it does not silently launch the current decoder.

Bazel's test-only library enables `compatibility-api` alongside the existing
qualification feature. Both new integration targets select that library and
the existing qualified Ledger dependency; their child test sources are
explicit macro inputs. The production library and both explicit Eval-host
dependency variants retain their existing features and dependency identities.

Required original validation on the coherent assembled tree includes:

- The complete Bellman package fix, format, test, and strict checks.
- The complete Cargo suite with `--features compatibility-api`, including
  `source16d_compatibility`; default-feature tests remain required as well.
- The generated Bazel unit target and both
  `hepta-bellman-operator-final_use_source16d-test` and
  `hepta-bellman-operator-source16d_compatibility-test` targets.
- The original source subprocess-loading and source numerical tests, all
  current stronger validation tests, and both new profile-boundary tests.

Static formatting and full syntax correspondence are not runtime
qualification. Runtime results must be attached to the final assembled source
and dependency identities.
