# First registered hybrid attempt: publication failure

The first five-case hybrid suite failed and stopped after its first child.
The serial integer-reference trajectory completed 256 transitions, but its
1,111,113-byte semantic JSON exceeded the unchanged 1 MiB control-file limit.
The original case and suite remain failed. The remaining four cases were not
attempted. This attempt made **zero native scalar calls**.

## What the retained records establish

The completed reference trajectory used four actual frozen HCSN local profiles,
state-dependent two-port softmax routing, separate old value/feature reads and
complete old parameter versions. It published 64 updates per Cell and 64 manual
nonzero bias edits. At failure the real owner retained transition 256, active
generation 64, no pending version and poisoned=false. The failure occurred after
state publication; the evidence does not pretend that the trajectory rolled back.

The complete event prefix has 3291 records and 6,092,266 bytes. Its SHA256 is
c53f2a4422e31fb5616a3b98430ab5e846aa1ee37fe464296b23b1e4de516694.
It closes with outcome failed, and its full readback reported no retention errors.

A postrun audit checked the event chain and frozen source bytes, all old-read
indices, version clocks, held coordinates, recorded backend/expected returns,
fixed-point request/return chains and recorded finite tracking gates. It invoked
no Cell, native kernel or exponential evaluator. The retained terminal error
upper bound is approximately 0.0000013485508579852266; the theoretical terminal
envelope is approximately 0.04576077188193106. Both numerical observations are
retained independently from the failed publication status.

## Actual work and costs

| Runtime work in the attempted child | Completed amount |
| --- | ---: |
| Published reference transitions | 256 |
| Reference backend local pairs | 256 |
| Reference backend scalar evaluations | 512 |
| Fixed-point host local evaluations | 1024 |
| Independent expected-value host local evaluations | 256 |
| Host local evaluations in these counted functions | 1536 |
| Native scalar calls | 0 |

The two fixed-point endpoints each used exactly 128 synchronous steps; no
iteration was added after seeing results. The independent residual phase used
eight probability evaluations and no extra integer Cell evaluations. Inline
owner rounding formulas and comparison arithmetic are included in measured
phase costs outside the function-call denominator above.

The complete child plus log synchronization took 4,877,831,881 ns. The suite
wrapper took 4,911,022,874 ns. Preparation, transfer, failed publication, postrun
audit and bundling costs remain in their original reports. These are actual
costs of this failed attempt, not a training or native speed measurement.

## Evidence and provenance

The frozen scientific source commit is
a2f3700444d108bf8695edfcc5173deef398cb1c. The source package contains 35 Git-bound
files plus its manifest. Its SHA256 is
1776059e2549be1e5a5ac760a5bb921837a1e21861643b5cae59b9785c8e30e9.
The earlier 9a5fe2e source package was never run and is retained separately.

HYBRID_FAILED_EVIDENCE.zip contains the full Linux failure bundle, preparation
and development artifacts, exact commands, durable job metadata, complete logs,
source snapshots before/after the counting correction and an assembly script.
The Linux bundle has 54 members and SHA256
c495e1ce41cff877d5e0c4e21c4b13f1966a6847e6b04b8b5cb264243c4b9f66.

The diagnostic RECONSTRUCTED_SEMANTIC.json.gz reproduces the 644 original logical
semantic entries by projecting the retained EVENTS records using the frozen
format rules. Its uncompressed body explains the observed capacity refusal.
It is a posthoc diagnostic artifact. It does not create the absent original
SEMANTIC.json or QUALIFICATION.json, overwrite the failed result, or constitute
a rerun or a passing native result.

## Remaining work

A bounded sharded semantic representation must preserve every value while keeping
the 1 MiB control limit and existing event/native journal budgets. The old serial
reference may be recovered from its original events without new Cell work.
Any execution of the four unattempted cases requires a separately frozen
prospective continuation that binds this original failure and the storage-only
source change. It must never be labelled a successful original five-case run.

The original native-return artifact is reused by the proposed native cases.
Softmax and peer mixing remain host operations. This evidence establishes no
new native trajectory, physical parallel speedup, online learned representation,
semantic utility, live Cell birth or trained foundation model.
