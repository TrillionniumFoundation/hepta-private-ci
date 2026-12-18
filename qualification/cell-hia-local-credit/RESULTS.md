# Native raw logit score: observed qualification and projection bias

The first full run of source commit
`43d53cc6679603a6d08314360980558e0fe9e9df` passed. All four local source/protocol
Git blob identities were compared with that commit through GitHub before execution.
The compiler checkout was clean at `1f42d962952a9ab76ac9d09be453d074e587b7fb`.

Unlike the retained trace kernel, the raw-score object and shared library were
compiled freshly in this run by the HIA direct native backend. The new HIA body
computes the logit residual and signed-feature score without clipping. Its byte
access and round-to-nearest-even helpers derive from the prior vector-state source.

| Observation | Result |
| --- | --- |
| Status | `PASS_NATIVE_LOGIT_SCORE_AND_EXACT_EXPECTATIONS` |
| Valid arithmetic cases | 458 |
| Refused cases | 29 |
| Widths covered | Every width 1–256 |
| Fresh raw-score native calls | 978 |
| Retained trace native calls | 4 |
| Exact expectation comparison records | 192 |
| Maximum integer difference from exact RNE oracle | 0 |
| Malformed source refusals | 2 |
| Maximum represented-policy rounding residual tested | `5/33554432`, about 1.4901161e-7 |
| Maximum difference from the separate true-p gradient tested | `167772155/70368744177664`, about 2.3841857e-6 |

The last two maxima include the specified rewards and baselines; they are not
universal bounds or task-performance statistics. Every comparison passed its
own exact rational bound. The 192 records reuse fixed probability/feature points
with multiple reward/baseline choices and are not independent scientific samples.
Forty-eight records mark an incompatible alternative true-probability sampler:
rounding removes an outcome that it could emit. No gradient-equivalence claim is
made for those support-mismatched inputs.

## Compiled identity

| Object | SHA-256 |
| --- | --- |
| HIA source | `2b8f14b513331c19881874b17d88b7156938f08e50ccb8cf51e970e11eed6bbf` |
| Core | `67ffc628dab2ca0f18b7e66eec9ca3c19d2214a5dea25d212b9f8e9be613cd6d` |
| Object file, 10,568 bytes | `323d1272198320beda857a2e6b20215ee727794ff5ef245c83488b22739eeaa1` |
| Shared library, 22,280 bytes | `d63de313eeb38008d980a88616f0ce9e351cd9a84bed98b79e0805d1f509f6ee` |

The original emission receipts retain their emission-stage claims; the final
report separately records actual native execution. No interpreter or host-side
score calculation supplies the reported native outputs.

## Exact native counterexample

For represented p=1/4 and x=(8,0,0,0,0), the raw score's first coordinate is -2
for action 0 and 6 for action 1. Feeding these actual native outputs to the
retained radius-4 trace kernel produces -2 and 4.

| Conditional objective | Raw expected update | Bounded expected update | Smooth logit-head gradient |
| --- | ---: | ---: | ---: |
| Constant reward 1, baseline 0 | 0 | -1/2 | 0 |
| Reward equals action, baseline 0 | 3/2 | 1 | 3/2 |

The unsaturated native control x=(1,-1,0,0,0) preserves raw outputs and gives
matching action-reward gradients `(3/16,-3/16,0,0,0)`. The discrepancy above is an
algorithmic projection effect, not an integer-precision artifact.

For zero prior trace, interior p and L=||x||1>0, the general real-arithmetic
identity is

\[
c_0=\min(1,R/(pL)),\quad c_1=\min(1,R/((1-p)L)),\qquad
\mathbb E[P_R((a-p)x)]=p(1-p)(c_1-c_0)x.
\]

This formula is a derivation, not an additional experiment. Subtracting this
projected mean restores centering but replaces x by
`k*x`, where `k=p*c0+(1-p)*c1<=1`; reward gradients remain rescaled. Dividing by k
restores the original score and removes the clipping benefit. Centering alone
therefore does not provide a general unbiased-gradient correction.

## Use in a Cell consumer

For a supervised teacher label y, the same interior-probability arithmetic is a
conditional Bernoulli log-likelihood head derivative `(y-p)*x`. The label need not
be a policy sample, so zero-mean/REINFORCE statements must not be inferred from
that supervised use. With two independent softmax rows, the row-1 derivative is
`(y-p1)*x` and the row-0 derivative its negative; a consumer must record its actual
parameter coordinate order or chosen logit-difference parameterization.

Before accumulating persisted traces, the accepted graph/snapshot must bind the
score operator, feature coordinates, probability convention and trace operator.
A new score rule must not silently reuse a trace just because the state-kernel
bytes are unchanged. Authority and any explicit trace reset remain with the owner.

## Evidence

- [Original build/execution report](evidence/run_01/REPORT.json)
- [All exact expectation records](evidence/run_01/EXPECTATIONS.json)
- [Raw-score to native-trace observations](evidence/run_01/CLIPPING.json)
- [Execution record](evidence/run_01/EXECUTION.json)
- [Archive inventory](evidence/run_01/MANIFEST.json)
- [Source, native binaries and complete numerical corpus](evidence/run_01/raw_score_run.tar.gz)

The archive retains ten original files, 1,141,676 uncompressed bytes, with SHA-256
`eefd28431927332cb4a32764aa99448a5dd7fb09246ea50f7bd89ca6310c5adc`.
Every member was read back and compared byte-for-byte. One duplicate retained
trace-library cache is listed separately in the manifest. This qualification
does not establish complete recurrent derivatives, useful global NDU credit,
parameter-learning gains, production adoption or RSI.
