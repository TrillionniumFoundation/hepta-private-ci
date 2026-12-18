# Joint linear/NDU editing versus matched gradients on a new blind batch

The 91-word joint edit retains every original TRAIN64 linear-value state and
finite NDU cost-closure state. This new batch shows that this guarantee does not
extend to new schedules. All four fixed candidates fail all-state retention in
both new domains. The joint edit improves the IID finite mean, while its OOD
linear and NDU finite means are negative. All 28 simultaneous 95% population
intervals contain zero.

The values below are dimensionless utility under the fixed benchmark reference
law. They are not observed market returns or a production NDU guarantee.

## Complete finite results

Each domain contains 128 previously excluded-from-development schedules. Values
shown are rounded finite mean differences relative to the original checkpoint.
Full exact rational endpoints, all root signs, confidence intervals and the
per-world native reports are retained in the semantic records.

| Frozen candidate | IID linear mean | OOD linear mean | IID NDU mean | OOD NDU mean |
| --- | ---: | ---: | ---: | ---: |
| Joint Q91 direct edit | +0.012470453711 | -0.001646301548 | +0.012217722122 | -0.011315997731 |
| Linear Q79 direct edit | +0.000994633322 | -0.007960093434 | +0.002481801683 | -0.011098875214 |
| Joint FISTA, 50,000 steps | +0.005596287901 | +0.000425821102 | +0.003916677433 | -0.007273365466 |
| Joint Adam, 50,000 steps | +0.010126322991 | +0.000050066011 | +0.008089090712 | -0.005281486604 |

| Frozen candidate | IID linear negative / unresolved | OOD linear negative / unresolved | IID NDU negative / unresolved | OOD NDU negative / unresolved |
| --- | ---: | ---: | ---: | ---: |
| Joint Q91 | 634 / 96 | 804 / 23 | 3,122 / 61 | 3,830 / 80 |
| Linear Q79 | 478 / 77 | 471 / 24 | 2,311 / 75 | 2,251 / 107 |
| Joint FISTA | 604 / 49 | 487 / 16 | 2,987 / 22 | 2,326 / 63 |
| Joint Adam | 576 / 84 | 1,167 / 17 | 2,935 / 29 | 5,647 / 65 |

Linear state denominators are 61,074 IID and 59,786 OOD per candidate. NDU
denominators are 417,573 IID and 389,487 OOD augmented states per candidate.
NDU covers the complete all-legal-action cost closure seeded at zero in every
native state; it is not a certificate for every nonnegative real-valued extra
cost. A positive root mean does not satisfy the all-state retention requirement.

Joint Q91 exceeds the other three finite IID means for both objectives. In OOD,
its linear finite mean exceeds Q79 but is below both gradient candidates; its
NDU finite mean is below all three. The simultaneous population intervals do
not certify any of these rankings or any positive population gain.

## What was frozen before entropy

The single execution plan has SHA256
`e17d22402db88cdf2e41a0599cab9b1550995c28513a41a3d0f27123224bfcac`.
It fixes all four serialized candidates, their complete shape and protected
word contract, all three native binaries and implementation sources, the
reference law, the sampling marginal, exclusions, evaluation order and 28
contrasts. The same original 4,324-word network is used throughout; the 147
editable Q-readout words are the first three 48-weight readouts and their three
biases. All 4,177 other words remain bit-identical.

Joint Q91 changes 91 words; Q79 changes 79; FISTA and Adam each change 147.
Their exact patches reconstruct the complete original serialized candidate
bytes. No network word, fit, candidate, target or threshold was selected from
this batch. These two gradient candidates were trained on the same joint
31,797-row affine system with the same coordinate and norm budgets. They
minimize a squared violation objective, whereas the direct LP uses minimum L1
edit cost subject to its action constraints. This is a controlled comparison of
these fixed methods, not a universal statement about gradient training.

The candidate-generation, matched-gradient TRAIN results and owner transaction
evidence are in [PR 8034](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8034),
head `d6cc22589a7ab173265e80e5e90fe771b482c021`. The earlier Q79 blind batch,
using different gradient candidates, is in
[PR 8031](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8031),
head `f5d7def6d316420a7542af671795a07a329a5503`.

## Sampling and inference limits

One draw produced 128 IID and 128 OOD schedules without replacement and without
rejections. All 17,396 known historical schedule hashes were excluded. A
separate independent rank-encoding audit performed 15,701 checks. There is an
unrecovered 512-schedule historical set; the prespecified conditional collision
bound is approximately 0.000001942929770470696, not proof of its exclusion.
The log is not an attestation of the operating system entropy source or of all
possible host history.

The 28 simultaneous two-sided Hoeffding intervals use family error 1/20,
128 observations per domain, `log(1120) < 8`, and an exact rational upper bound
on the square root. Their half widths are approximately 0.924896 for IID
linear, 1.131724 for OOD linear, and 0.707107 for NDU. They are deliberately
reported even though this batch cannot resolve utility changes of order 0.01
with these distribution-free bounds. The tight rational bounds around each
finite mean describe numerical evaluation uncertainty; they are not population
confidence intervals. There is no sequential stopping, post-result interval
choice or claim of market distribution coverage.

## Actual work and independent checks

The one native evaluation completed all 256 worlds and all four fixed
candidates: 128 feature-reader calls, 512 linear-reader calls and 512 NDU-reader
calls, for 1,152 native invocations. Wall time was 322.685040 seconds; parent CPU
was 227.735733 seconds and child CPU was 59.846706 seconds. The producer's
separately implemented graph/value checks numbered 7,397,472. Peak parent RSS
was 134,292 KiB. No new fit, draw or candidate selection occurred during this
evaluation.

The original result is 14,536,500 bytes, SHA256
`533870bdc0347ed6b04647bd543071a278fc06d447bd37b4f2e8699fc1f07ce8`.
An independent post-result audit imports none of the producer, sampler,
statistics or DP modules. The local aggregate/manifest pass performed 66,013
checks. The raw-response pass reopened all 5,762 original evaluation files,
including every request/response, checked 1,407,519,724 decompressed request
bytes and 1,330,802,368 response bytes, and matched each actual native per-world
quality object to the retained result. It performed 113,121 checks in 12.641075
seconds, with zero new model calls. The full native DP was not repeated by this
second audit.

The first local aggregate-audit attempt made an invalid bitwise comparison
between Rust's explicitly presentation-only float endpoints and Python's
rounded rendering of exact rational endpoints. Its source and failure result
are retained under `audit_history/v1`. The successor uses the canonical exact
numerator, exponent and denominator, while retaining exact checks of producer
statistics. No model, exact endpoint or scientific outcome was changed.

Three read-only transport chunk requests returned `INVALID_ARGUMENT`; rereads
at the same pinned versions succeeded. Neither entropy nor any native
evaluation was repeated. Original receipts and chunk-download identities are
retained with the complete evidence.

## Reconstructing the evidence

The immutable scientific evidence is represented as bounded whole JSON objects
and arrays. No repository blob limit or spelling ignore rule is changed. Run:

```bash
python reconstruct_evidence.py semantic_records /tmp/joint-blind256-restored
```

This restores all 57 retained original files byte-for-byte after verifying
every record and original SHA256. `PACKAGING_VERIFY.json` records the actual
successful restoration of 18,966,383 original bytes. `models/reconstruct_patch.py`
restores each of the four serialized candidates from the original checkpoint
and its exact word patch; `MODEL_RECONSTRUCTION.json` records the four successful
byte checks. The original checkpoint and reference packet are losslessly
compressed under `models/`.

The 751,392,343 bytes of raw native evaluation evidence remain at the recorded
ROG paths and are covered by the complete hash manifest and the independent
raw-call readback receipt. Those large raw graph files are not all duplicated
in this repository. The compact bundle preserves the full numerical results,
all per-world failure witnesses, full source and sampling records, actual call
identities, exact parameter edits and original audit failures.

This PR adds research evidence only. It does not adopt a checkpoint, authorize
trading, assert a global optimum, or clear a production hold.
