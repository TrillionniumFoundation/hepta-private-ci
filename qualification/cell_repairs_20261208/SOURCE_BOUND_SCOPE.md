# Source-bound observed GoalError research inference

Base: `e98dfdd9f74bbc25d63601eb73de0c7e9ab5fc8e` (PR #8195 after the numerical repair).
The new `ObservedGoalErrorModelV1::estimate_semantic_candidate_v1` consumes an
existing validated `SoftwarePredictionObservationV1` and a candidate ID. Before
numerical inference it checks the model's frozen encoder, base, and original
checkpoint identities. It finds the candidate's own tensor inside that observation
and calls the real full 1024-coordinate signed-FP32 model. Callers cannot supply
an independent tensor alongside a different source.

The parser already checked each feature operation's base; this change retains
that checked base in the observation for the cross-module comparison. Its source
framing and bytes are unchanged. Model normalization, target, base identity and
all owner/adoption rights are unchanged. The returned value remains an
**uncalibrated research estimate of observed-program GoalError**, never calibrated
confidence, selected utility, an independent outcome, or adoption permission.

## Actual native validation

The isolated Rog Linux workspace compiles 12 complete Agentd source files
(9 production modules and 3 test modules) plus the original `hepta-types` source.
It contains the real semantic source parser, complete process module, numerical
model/fit, and durable storage module. No source/model/storage function is stubbed
or replaced. The process file's original storage I/O helpers are exercised;
the external model subprocess is not started. Numerical and transport fixtures
are explicitly artificial and do not establish encoder execution or task benefit.

The emitted native binary passed **12/12**, zero ignored or filtered tests:

- Four new cross-module tests cover coordinate 1023, candidate-ID selection under
  wire reordering, absent candidates, same-width foreign encoder/base/checkpoint,
  14/64-dimensional projection, identity checks preceding feature arithmetic,
  and a changed target.
- Six complete mathematical/storage tests include the three numerical-tail
  regressions and the existing real cold-restoration test. The latter now also
  compares source-bound estimates before and after actual binary-parameter
  persistence/recovery.
- Two original public-wire tests remain included.

The original low-level `estimate_goal_error(&[f32])` deliberately knows no source
identity. The negative controls demonstrate that it can calculate on a tensor
from a foreign but internally valid observation, while the new source-bound
entry refuses the mismatch. This is a missing research integration contract;
it is not presented as an exploited production vulnerability.

## Retained unsuccessful attempts

The first isolated build omitted the process module's direct `sha2` dependency.
It failed before executing tests; its complete source and diagnostics are retained
in `native-v1-build-failure.tar.gz`. Only the isolated manifest was corrected.
Review also identified the need to retain/check the parser's verified base pin;
that correction and its foreign-base control preceded the successful build.

The second build succeeded, but its first run passed 11 tests and the cold-storage
test returned OS error 122, `QuotaExceeded`, from the default temporary directory.
The identical compiled binary was rerun with `TMPDIR` set to this task's own
directory. No source, assertion, or model parameter changed. All 12 then passed
in 0.082626 seconds; that build took 6.792656 seconds. The original
quota failure and corrected run are both preserved in `native-v2-validation.tar.gz`.

Before publication, checking the actual Agentd manifest found that the new tests
imported `pretty_assertions`, which this crate does not depend on. The isolated
harness's extra dependency had hidden that integration failure. No such version
was published. The import and the isolated dependency were both removed, retaining
the existing Agentd tests' standard `assert_eq!` macros. Production Cargo manifests
and locks were not changed. A new independent target then compiled and passed all
12 tests with the corrected dependency boundary: build 7.329937 seconds, tests
0.093428 seconds. The final source and output are in `native-v3-validation.tar.gz`;
earlier source, dependency locks and results remain separately archived.

Final tested binary SHA-256:
`ec5826ea878ab873d0a3fc1f017548264cca0922b4196c2b9b387101b4eec8dc`.
Final tested source archive SHA-256:
`aebae7ff1f96b2935b6fb1b17a4abff5edbcd68c3089f4ab7796228aa89a5eb3`.
Rust/Cargo 1.100.0 used an independent target, `cargo build --offline --tests`,
and the emitted test executable. The isolated manifest and full Cargo.lock are
retained; this dependency graph is not the original full workspace lock.

## Final source and limits

Pinned Rust 1.96.0 rustfmt ran the repository's per-file edition/config arguments
on all five changed files, then `--check`; both exited 0. Original stable-toolchain
warnings about the nightly import option remain in the formatter logs. The only
post-test differences are whitespace, three optional trailing commas, and ordering
of two adjacent test-module declarations. `source-whitelist.json` and
`mechanical-source-check.json` record final identities and this comparison.
No test run after the final formatter or full-repository `just fmt` success is
claimed. The v2 formatter is retained as history; the v3 formatter is the final one.

This is library cross-module validation, **not full Agentd/full CI**. Memory,
Replay/ModelUpdate admission, signed Artifact selection, current-use authority,
calibration/OOD and the ordinary daemon next-task caller are not supplied by
this helper. Historical cold recovery remains `ResearchCandidateOnly / NO_ADOPTION`.
The separate 14D Q24 path and the research contract bounded to 64 features do not
become compatible with this 1024D model. No production adoption, recursive RSI,
or measured task-quality gain follows from these tests.
