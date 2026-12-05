# Terminal-preserving weight edits and gradients on a fresh all-cost blind batch

The 61-word terminal-preserving edit passes every TRAIN64 state for linear
utility and every nonnegative extra cost for NDU. It does not retain that
property on this fresh 256-world batch. All four frozen candidates fail
all-state retention in both new domains, and all four OOD finite means are
negative for both objectives. All 28 simultaneous 95% population intervals
contain zero. These are dimensionless benchmark utilities under a fixed
reference law, not realized market returns.

## Complete finite results

Each domain contains 128 schedules drawn without replacement after all four
final candidate bytes and the protocol were frozen. The table gives rounded
finite mean differences against the original checkpoint. The NDU mean is at
extra cost C = 0; the separate retention check covers every C >= 0. All exact
rational endpoints and per-world witnesses remain in the complete records.

| Frozen candidate | IID linear mean | OOD linear mean | IID NDU at C = 0 | OOD NDU at C = 0 |
| --- | ---: | ---: | ---: | ---: |
| Terminal Q61 | +0.001341504366 | -0.004110585616 | +0.001085579525 | -0.008093336063 |
| Joint Q91 | +0.012523246143 | -0.006088513807 | +0.013135034517 | -0.010903762317 |
| Terminal FISTA | +0.001243848116 | -0.006654655902 | +0.001028809610 | -0.010081499448 |
| Terminal Adam | +0.003830002075 | -0.010318794531 | +0.003709510395 | -0.011900618936 |

The linear retention denominators are 56,068 IID states and 56,570 OOD states
for each candidate. NDU checks the complete finite set of breakpoints needed
to certify the continuous nonnegative-cost domain. Its knot count depends on
the baseline/candidate policy pair and is not a common sample denominator.
The following table preserves each candidate's actual domain size.

| Candidate | Domain | Linear negative / unresolved | NDU knots | NDU negative / unresolved |
| --- | --- | ---: | ---: | ---: |
| Terminal Q61 | IID | 247 / 21 | 134119 | 514 / 14 |
| Terminal Q61 | OOD | 152 / 6 | 121041 | 331 / 6 |
| Joint Q91 | IID | 655 / 52 | 135668 | 1837 / 38 |
| Joint Q91 | OOD | 749 / 8 | 121938 | 1388 / 8 |
| Terminal FISTA | IID | 287 / 23 | 134212 | 582 / 14 |
| Terminal FISTA | OOD | 176 / 5 | 121076 | 340 / 5 |
| Terminal Adam | IID | 397 / 22 | 134562 | 997 / 15 |
| Terminal Adam | OOD | 653 / 6 | 121736 | 1450 / 6 |

A positive mean does not satisfy the retention criterion. An unresolved value
is also not a positive certificate. The finite IID mean of Q91 exceeds the
other three for both objectives. In OOD the finite T61 mean exceeds the other
three for both objectives, while all four means are negative. The population
intervals certify neither a positive gain nor any of these rankings.

![Finite cohort means](COMPARISON.png)

## The frozen methods and fair comparison boundary

All candidates start from the same 4,324-word F64 network, SHA256
`608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937`.
Only 147 Q-readout coordinates may change: the first three 48-weight readouts
and their three biases. The other 4,177 words, every non-network field,
network shape, reference law and serialized parameter domains are protected.
The original checkpoint and reference packet are losslessly preserved under
`models/`. Every candidate's exact patch reconstructs its complete original
serialized bytes, not just a numerically close parameter vector.

The terminal-preserving compiler admits the old action or an immediate
SUBMIT whose certified advantage is nonnegative for both the original F64
linear objective and the Q32-fee NDU objective at zero extra cost. On its
frozen TRAIN states it admits no new continuation or STOP action. Under the
fixed nonnegative-fee law, the immediate-submit difference is concave in
extra cost and is zero at saturation. Nonnegativity at zero and reverse-DAG
induction give the all-cost retention certificate on that domain. The native
all-cost reader separately checked every required knot; this is not a cost
grid approximation or a theorem about unobserved schedules.

T61 changes 61 words: 32 WAIT weights, 22 READ weights, 6 REPAIR weights and
the WAIT bias. Its parameter L1 displacement is approximately 1.027833366178.
This is not a calibrated compute or transaction cost. Both terminal
gradient candidates use the same 34,878 affine action constraints, 147
coordinates, zero increment start, target, exact margin contract, infinity
budget 16 and L1 budget 128. FISTA and Adam each reach the predeclared maximum
of 50,000 steps with early stopping still enabled and use only their final
iterate. Each changes all 147 words. Their original
margin violations are 13 and 38, respectively. Those failures do not remove
either method from this predeclared blind comparison.

The direct method minimizes L1 edit cost subject to the action constraints;
the gradient methods minimize squared constraint violations. This controls
the target and admissible parameter domain, not the loss function or a
universal family of training algorithms. The full terminal compiler cost is
69.873 seconds, including 19 primary LPs and five certificate searches over
the fixed 25-entry menu. Terminal FISTA and Adam training take 90.741 and
91.385 seconds, with construction, exact verification and model evaluation
recorded separately. Reporting only the selected LP solve against the whole
gradient run would omit real search cost.

Joint Q91 is a historical comparator with a different joint safe-action
target and a larger finite gain on TRAIN64. It changes 91 words with L1 cost
approximately 11.937281186545. Its finite cost-closure certificate does not
imply all-real-cost retention: the new native all-cost TRAIN check exposes
229 negative knots in 35 worlds. It is deliberately retained as a comparator,
not presented as a matched terminal-target training method. Its original
compiler and gradient study are in
[PR 8034](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8034).

The native reader and actual transactional acceptance/rollback evidence are
in [Runtime PR 399](https://github.com/TrillionniumFoundation/hepta-runtime/pull/399),
head `0b9ade81fd65afca9cda83503460b29b8b574c98`. The owner accepts the qualified
T61 TRAIN64 case and rejects the Q91 all-cost case, restoring exact original
bytes in its isolated store. This blind study changes no live model or store.

## What was frozen before entropy

The execution plan has SHA256
`e4a51531cb67c0e69f87412b1c222ce22be72233dd67ab5f0acd83170d8fb208`.
It binds 165 input files, 15 sources, all four final candidate hashes, all
native implementations, the complete reference law, sampling marginal,
exclusions, order, resource limits and 28 contrasts. The pending-model file
is retained as history; entropy was not drawn until both actual gradient
outputs existed and the final parameter-domain guard passed. Admission checks
shape, finite values, protected bytes and fixed norm budgets. It does not
select candidates using their blind quality.

The single draw produced 128 IID and 128 OOD schedules with zero rejections.
All 17,652 recovered historical schedule hashes were excluded, including the
previous blind batch in
[PR 8035](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8035).
An independent rank encoder performed 12,370 checks without importing the
sampler or drawing new entropy. A historical 512-schedule set remains
unrecovered. The fixed conditional collision bound is exactly
`1568152114561024/807106941413299361491`, approximately 0.00000194292978303.
This is not proof that the unrecovered set was excluded, nor an attestation
of every host history or the operating system entropy source.

There are 28 simultaneous two-sided Hoeffding contrasts: four candidates
against original plus T61 against the other three, for two objectives and
two domains. The family error is 1/20, n = 128, and log(1120) < 8 is combined
with a rational upper bound on the square root. The half widths are about
0.924896 for IID linear utility, 1.131724 for OOD linear utility and 0.707107
for NDU. These distribution-free intervals cannot resolve utility changes
of order 0.01 in this batch. Tight numerical enclosures around finite means
are not population confidence intervals. No interval, threshold or stopping
rule was chosen after seeing results.

## Why a correct local edit can still lose end to end

`EXPLANATORY_COUNTEREXAMPLES.json` selects the first retained certified-negative
T61 witness in lexicographic order in each domain after results. This is a
descriptive selection, not an extra inferential test or new model call.

In IID world 0, state 49, T61 changes WAIT to immediate SUBMIT0. At C = 0,
baseline NDU is in [0.3996819787085598, 0.3996819787117982], whereas the edited
value is in [0.18510726176884895, 0.18510726177085557]. This is an enumerated
intermediate state; no root occupancy probability or realized market loss
is inferred from it.

In OOD world 1 the first negative witness is root state 0. Its immediate
action remains WAIT for both checkpoints, but downstream decisions reduce
root NDU from [0.446351313812856, 0.4463513138146493] to
[0.29391830805804176, 0.29391830806003083]. The root difference is strictly
negative, approximately -0.152433005755. Equality of the first root action
does not establish equality of full-policy value. These examples explain why
the subsystem checks complete policy suffixes and retains failed candidates
as evidence rather than adopting them because of a favorable mean.

## Actual execution and independent raw readback

The single native evaluation, job `1a244a1f568-e37d-db00`, completed all 256
worlds and all four candidates: 128 feature-reader calls, 512 linear-reader
calls and 512 all-cost NDU-reader calls, totaling 1,152 invocations. It took
306.262880 seconds wall, 174.663392 seconds parent CPU and 60.614424 seconds
child CPU. Peak parent RSS was 139,040 KiB. The producer performed 6,862,250
separately implemented graph and exact-value checks. No fit, new draw,
candidate change or live adoption occurred in this evaluation.

The complete native result is 16,783,577 bytes, SHA256
`99e9befd10ccd262736690fa364053f8349177b298d2ce0009e5e6a3bf96adf4`.
An independent raw-call auditor imports none of the producer, sampler,
statistics or DP code. Its method was frozen before root observed scientific
progress or results; only actual result and raw file identities were bound
after completion. It reopened all 5,762 retained original evaluation files,
including every native request and response, checked 1,407,534,411 decompressed
request bytes and 1,240,087,046 response bytes, and recomputed all 28 statistics
and every quality/count binding. It performed 138,722 checks in 10.919902
seconds. It did not repeat full policy DP or run another network forward.

The auditor uses exact native numerator/exponent/denominator endpoints.
The explicitly display-only native float fields are not proof inputs. The
all-cost profile, complete knot-domain hashes, remaining query caps and
candidate-specific denominators are checked independently. Actual linear
F64 fees and NDU Q32 fees remain separate objectives; an exact NDU zero is not
silently used as a proof of linear noninferiority.

A first read-only draw-audit status request returned INVALID_ARGUMENT; reading
the same job identity subsequently succeeded. A local receipt-writing command
exceeded the shell argument limit after the remote audit had already launched.
The original remote job completed successfully, and its receipts were stored
in smaller pieces and reassembled exactly. Both failures are preserved. No
scientific job, entropy draw or model call was repeated for those transport
and local serialization problems.

## Reconstructing the complete compact evidence

Run the standard-library restorer:

```bash
python reconstruct_evidence.py semantic_records /tmp/terminal-allcost-restored
```

It verifies every record and restores all 70 retained original files,
21,922,964 bytes, exactly. `PACKAGING_VERIFY.json` records the successful
restoration and equality with each source file. Oversized JSON is represented
as whole objects and arrays. Two immutable requests containing embedded base64
archive data are losslessly compressed so their original transport bytes are
not changed by spelling fixes. Repository blob limits and spelling policy
are unchanged. Original acquisition archives, byte chunks and duplicate
staging copies are omitted; their verified identities and receipts remain.

`models/reconstruct_patch.py` restores all four full serialized candidates
from the original checkpoint and exact patches. `MODEL_RECONSTRUCTION.json`
records their successful full-byte checks. The plot is generated solely from
`SUMMARY.json`; its provenance contains the input and script hashes.

The 740,657,132 bytes of full native raw evidence remain at the recorded ROG
paths, covered by `readback/EVIDENCE_MANIFEST.json` and the actual independent
raw-readback receipt. Those large graph files are not all duplicated in this
repository. The compact publication retains the entire numerical result,
all per-world witnesses, frozen protocol and sampler, full sources, original
requests and receipts, entropy transcript, protected parameter patches,
independent audits and failure history. It supports review and exact compact
restoration; fresh native recomputation also needs the pinned native binaries
and their build inputs.
