# Observed-action credit: actual-source replay v1

## Outcome

The masked update and its actual checkpoint/next-use path work on the retained
software sources. The resulting policy is **worse on the original development
pairs**, and the ordinary same-mask SVD produces the same result. This study
therefore closes a numerical/source/state mechanism and supplies a negative
policy result. It does not qualify adoption, calibration, a native cell, an
autonomous agent, or recursive self-improvement.

The protocol was committed at `9d988c711` before reconstruction or fitting.
Its SHA-256 is
`3447d4958a558c119318f701082a59b35158bab8bc85828e1db8db88b1c4b05b`.
The formatted source was sealed at
`a7995311fa428e63344b36325365adec90abfb87`, followed by the execution-freeze
receipt commit `152f0e1d8`. There was one run, no grid, no fit retry and no
development-driven change to features, lambda or stopping.

## Exact data and information boundary

All original 60 TRAIN and 60 DEVELOPMENT records pass `check_record` against
their actual feature and independent-program-execution operations. The reader
parses 724 original journal rows through `op/724`, exactly 1,999,179 prefix
bytes, recovering the 240 required feature/outcome operations. It stops before
confirmation and records zero parsed confirmation rows. The complete journal
is hashed as bytes only. The prefix SHA-256 is
`0fd78730ac48dbead8498eb417238630f297264c3fb5e08b8e295c6b2afb8ad7`.

The original Qwen3-0.6B basis retains all eight encoder identity fields,
including model revision, weight/tokenizer/template/backend hashes and hidden
layer/normalization conventions. Neither model inference nor normalization is
changed. The fixed original raw two-head selector creates twelve TRAIN pairs
from seed 911001/slot 0 and twelve DEVELOPMENT pairs from seed 911003/slot 16.
Each split contains two groups for each of six controlled program families.
These are parameterized templates, not independent natural repository bugs.

The six inputs are exactly left raw risk, right raw risk, their difference,
and three public-context indicators. A bias is appended. The parents select
the two raw scores directly. Lambda is one. Neither task IDs, template family
names nor actual outcome values enter the feature vector. Public task digests
are used only for the original deterministic tie break.

Selected-only and ordinary SVD each receive twelve TRAIN targets: four left
and eight right, with two actual errors. Full oracle receives 24: twelve per
action, with twelve errors. The other selected-only target remains JSON null
(`None`) in every pair and contributes to neither Gram nor RHS. Full oracle is
an **information upper bound with twice the incremental feedback**, not a
same-budget control and not a guarantee of better realized performance.

The frozen parent readouts already trained on the original sixty TRAIN
programs. This replay is not novel online feedback: its twelve-target mask
limits only the new update, not everything the parent has ever learned.
New encoder forwards, new training-feedback acquisitions and new independent
source units are all zero. Development is descriptive; no original or new
confirmation targets enter this study.

## Actual results

| Method | Incremental visible TRAIN targets | TRAIN raw MSE | TRAIN chosen errors | DEV raw MSE | DEV chosen errors |
|---|---:|---:|---:|---:|---:|
| Frozen parent | 0 | 0.29169550 | 2/12 | 0.28845423 | 2/12 |
| Selected-only masked Gram | 12 | 0.19313758 | 1/12 | 0.24261250 | 4/12 |
| Ordinary same-mask augmented SVD | 12 | 0.19313758 | 1/12 | 0.24261250 | 4/12 |
| Full oracle, twice the feedback | 24 | 0.08968586 | 2/12 | 0.17721633 | 5/12 |

The selected-only and ordinary parameter arrays differ by at most
`1.27675647831893e-15`, and their feedback source digests are identical. This
is the same unique regularized linear estimator under two numerical solvers.
The naming or ownership of a cell creates no extra learning advantage here.

The improvement in raw MSE does not imply improved action choice. Development
errors rise from 2/12 to 4/12 or 5/12. The masked linear predictions are not
calibrated probabilities; one TRAIN prediction is approximately -0.000551.
No clipping or fitted calibration is silently applied. The counts are a
single small descriptive result, not a significance or generalization claim.

### What selected feedback can identify

| Method on DEV | Choices changed from logging policy | Unobserved policy mass | Finite-context error bounds under selected feedback | Actual complete-source error, diagnostic only |
|---|---:|---:|---:|---:|
| Parent | 0/12 | 0 | [1/6, 1/6] | 2/12 |
| Selected-only / ordinary | 6/12 | 1/2 | [0, 1/2] | 4/12 |
| Full-oracle policy | 7/12 | 7/12 | [0, 7/12] | 5/12 |

The bounds continue to use the original logging mask even for the full-oracle
policy. Complete original outcomes are separately available to the evaluator;
they do not retrospectively become observed selected-only feedback. These
intervals are sharp finite-context identification bounds, not confidence
intervals, propensity corrections or guarantees about new tasks.

`DERIVATION.md` proves why each output needs a separately masked Gram and RHS.
Using every input in a shared Gram while omitting missing RHS targets would
implicitly add zero labels and can change a completely unobserved output.

## Persistent state and actual next use

Each arm writes its full parameters, parent, source observations, feature
profile and numerical state. The masked arms retain separate per-output
Gram/RHS/counts; the ordinary checkpoint retains its same-mask data and
independent augmented-SVD reconstruction. A fresh Python process reads each
checkpoint, reconstructs its state, then reads only the first deterministic
DEV pair's six features and public tie-break digests. Targets never cross this
inference boundary.

All three cold predictions reproduce the warm results. For the frozen first
DEV pair, the parent risks are `[0.845378530500181, 0.8399168829236789]`.
Selected-only produces `[0.8414490223342975, 0.11074938341295987]`;
ordinary SVD differs only at rounding precision; full oracle produces
`[0.9714175153877211, 0.09221838431873058]`. Parent and every updated arm choose
the right program on this predeclared input.

After each predictor process exits, two independently isolated Python program
subprocesses execute its parent and updated choice. All six executions match
the original actual successful outcome. These are **six repeats of one
original program**, not six independent tasks and not evidence that an
action-changing update succeeded. The repeated outcome is never used for a
second fit. There are three real cold recoveries and zero new independent N.

The original report preserves two parent hashes with numerically identical
values: protocol JSON encodes integers, while the effective training array
encodes float64 values. `EVIDENCE_CHECK.json` records both exact encodings and
their equality. No hash or historical output was rewritten to hide this
representation difference. The source capsule preserves the implementation
needed to restore these exact checkpoints.

## Actual costs

| Method | Fit process CPU | Cold-process wall | Cold numerical reconstruction CPU | Two actual program replays wall |
|---|---:|---:|---:|---:|
| Selected-only | 1.078 ms | 155.640 ms | 1.892 ms | 50.782 ms |
| Ordinary SVD | 0.873 ms | 164.107 ms | 1.202 ms | 37.906 ms |
| Full oracle | 1.428 ms | 136.013 ms | 2.491 ms | 39.265 ms |

These are single sequential measurements, not a timing benchmark or evidence
of a speed advantage. Cold process time includes interpreter/import/startup
and reconstruction, so it does not represent a normally resident predictor.

Selected-only performs twelve 7-by-7 outer products (588 scalar
multiplications), twelve seven-element RHS products (84), and two solves.
Full oracle doubles those statistic-update counts. Ordinary SVD independently
uses augmented designs of shapes 11-by-7 and 15-by-7. Actual solver FLOPs are
left unspecified; allocations, additions and library details are reflected
in measured CPU/wall rather than a fabricated dense-MAC count.

The full runner interval uses 520.758 ms parent CPU, 579.732 ms child CPU and
1,104.862 ms wall. It starts after module imports and excludes final result
serialization. Source authentication alone uses 340.469 ms CPU. Phase numbers
are nested diagnostics and must not be added to the complete interval again.
Artifact packing occurs separately. Original reused feature costs remain
separate: 120 feature operations, 18,956 prompt tokens, 190.562 seconds wall
and 750.765 seconds process CPU. The complete upstream model-load, score and
head-training ledger remains in the original source archive; none of that
work is newly incurred or erased by this replay.

## Gates and retained evidence

Before formatting, nine scoped checks pass: four new missing-feedback/source
prefix/cold-process checks, three original masked-credit checks and two
original software-source linkage checks. The real repository `just fmt`
recipe then succeeds against the exact native base `6b682626ba2a9e2284f5e99485eda26c2d504a50`.
All five changed Python files retain their AST; 1,531 protected original
files remain byte-identical. Tests are not rerun after formatting.

The original evidence manifest verifies all 35 listed files. The compressed
archive also includes that manifest. The source capsule preserves 104 exact
source files.

- `EVIDENCE.tar.gz`: 1,682,739 bytes, SHA-256
  `68b755a1b7a7794ea69792a2643f70f35acd43b6244c6ecf12d795801cd32a48`.
- `SOURCE_CAPSULE.tar.gz`: 222,743 bytes, SHA-256
  `bf8c1de19ff4344c6d2d65b28107798e4b444003ee501e4600d41144aba232bc`.
- Original evidence manifest SHA-256:
  `220f8eb5cce4f10b2b928bbd35fb7f147eb19305fe563c98da9367306504406a`.

The observed-action schema conveys source commitments only. It is not a
native registered-outcome ABI, decision/ACK binding, adoption token or FinalUse
permission. The policy degradation and absent independent confirmation keep
scientific and native adoption closed. No further tuning on these same DEV
pairs is justified by this result.
