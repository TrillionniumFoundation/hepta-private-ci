# Terminal weight edits and matched gradients: fresh all-cost validation

The terminal-preserving 61-word edit passes the complete TRAIN64 linear and
all-nonnegative-cost NDU retention guards. That property does not extend to
the fresh 256-world batch studied here. All four frozen candidates fail
state retention in both new domains, and all four OOD finite means are
negative for both objectives. All 28 simultaneous 95% population intervals
contain zero. These are dimensionless benchmark utilities, not realized
market returns.

## Finite results

Each domain contains 128 schedules drawn after all four final candidate
bytes and the protocol were frozen. The table gives rounded mean differences
against the original checkpoint. The NDU mean is at extra cost C = 0; its
separate retention guard covers every C >= 0 through complete breakpoint
enumeration. Exact aggregate endpoints remain in `SUMMARY.json`.

| Frozen candidate | IID linear | OOD linear | IID NDU at C = 0 | OOD NDU at C = 0 |
| --- | ---: | ---: | ---: | ---: |
| Terminal Q61 | +0.001341504366 | -0.004110585616 | +0.001085579525 | -0.008093336063 |
| Joint Q91 | +0.012523246143 | -0.006088513807 | +0.013135034517 | -0.010903762317 |
| Terminal FISTA | +0.001243848116 | -0.006654655902 | +0.001028809610 | -0.010081499448 |
| Terminal Adam | +0.003830002075 | -0.010318794531 | +0.003709510395 | -0.011900618936 |

![Finite cohort mean differences](COMPARISON.png)

The linear domains have 56,068 IID states and 56,570 OOD states per candidate.
NDU knot counts depend on each baseline/candidate policy pair. They must not
be treated as a common statistical sample denominator. The exact negative,
unresolved and total counts are retained for all eight candidate/domain
combinations and both objectives.

Positive finite means do not satisfy the state-retention guard. Tight
numerical enclosures of finite means also do not imply population confidence.
The predeclared simultaneous Hoeffding half widths are approximately 0.924896
for IID linear utility, 1.131724 for OOD linear utility and 0.707107 for NDU.
This batch certifies neither positive population gain nor a ranking of the
methods. The analysis retains every fixed candidate, including failed ones.

## Comparison contract

All four candidates start from the same 4,324-word network. Only 147 Q-readout
coordinates can change; all other 4,177 words and non-network structure are
protected. The T61 compiler permits the old action or an immediate SUBMIT
whose baseline advantage is certified nonnegative for both linear utility
and zero-cost NDU. A concavity argument plus reverse-DAG induction gives
all-cost preservation on the frozen training domain. That proof does not
establish preservation under an unobserved schedule or a changed law.

T61 changes 61 words with parameter L1 displacement about 1.027833366178.
Both matched gradient controls use the same target, 34,878 affine constraints,
147-coordinate domain, zero increment start, infinity budget 16 and L1
budget 128. FISTA and Adam use their final iterates at the fixed 50,000-step
limit. They leave 13 and 38 original margin violations, respectively. The
direct method minimizes L1 edit cost subject to hard action constraints;
the gradient methods minimize squared constraint violations. The controlled
comparison therefore does not establish superiority over all training
algorithms or an identical loss-function comparison.

The complete terminal compiler search took 69.873 seconds, including
19 primary LP solves and five certificate searches. Matched FISTA and Adam
training took 90.741 and 91.385 seconds. Construction, exact verification and
model evaluation are recorded separately in the preserved private evidence.
Q91 is a historical comparator with a different joint target, rather than
a matched terminal-target method. Its finite cost-closure result does not
imply all-real-cost retention: the separate TRAIN64 check has 229 negative
NDU knots. The all-cost Runtime owner accepts the qualified T61 training
case and rejects Q91, including full byte restoration in an isolated store.

## Execution and evidential limits

The original evaluation made 128 feature-reader, 512 linear-reader and 512
all-cost NDU-reader calls, taking 306.263 seconds. Its producer performed
6,862,250 graph/value checks. A separate raw-call auditor reopened all 5,762
original evaluation files and passed 138,722 identity/statistic checks in
10.920 seconds, without repeating network forward or policy dynamic
programming. This scope correction performs no additional scientific run.

The draw excluded 17,652 recovered historical schedules. An unrecovered
512-schedule history remains a limitation; the fixed conditional collision
upper bound is about 0.00000194293. This is not proof that the unrecovered
history was excluded. All four candidate outputs existed before the draw;
no candidate was chosen using these outcomes.

## Current public scope

The repository is public. An earlier publication incorrectly treated its
name as evidence of privacy and included raw models, execution receipts and
operational paths. The current directory is narrowed to aggregate results,
their existing figures, a generic plotting script, documentation and an
integrity checker. The five retained aggregate/plot files are byte-identical
to their original versions. Original models, raw observations, host/account
metadata and the lossless compact reconstruction package remain in a
separately preserved private archive. Its identity is recorded in
`PRIVATE_EVIDENCE_REFERENCE.json`; no personal access link is published.

`python verify_public_scope.py` checks this directory's manifest and the
aggregate accounting. It does not rerun the original models, reconstruct
the raw graph evidence, or independently prove the reported experiment.
The old public reconstruction command no longer applies to this narrowed
directory. The private original archive preserves that earlier capability.

This ordinary descendant commit does not erase previous commits or copies.
`PUBLICATION_CORRECTION.md` records that unresolved history limitation.

Related research: [terminal compiler and matched controls, PR 8039](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8039),
[joint compiler, PR 8034](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8034),
[native all-cost transactions, Runtime PR 399](https://github.com/TrillionniumFoundation/hepta-runtime/pull/399).
