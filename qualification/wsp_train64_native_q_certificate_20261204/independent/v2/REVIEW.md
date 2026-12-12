# Independent TRAIN64 certificate, dynamic-programming and charge-state review

The second independent checker passed **2,048,497 checks** in **9.592091843 seconds** (9.554197606 CPU seconds, peak RSS 129,116 KiB), under plan `41ef29dd758cfca1c24c4cb80cea07f34678d66db53dbfc27013d840ef81280e`. The actual ROG job is `1a243686fab-e37d-c138`, succeeded/exit0 with complete durable output. `RESULT.json` is 68,096 bytes, SHA-256 `6f1703b2000f33a0446b421666377439e83ab7431c88c6232e9e15a8eaf1020b`. No model/native call, optimizer, new entropy, NumPy/SciPy import or producer-code import occurred.

## What was rebuilt

The checker read the existing 32 native response/request pairs and all original TRAIN64 identities. It reconstructed all 29,215 State graphs, both unrestricted and fixed-B interval Bellman recursions, the selected policies and their actual values, coupled differences, all 566 ambiguous-state classifications, and all 22,056 affine action descriptions. Filtering the independently reconstructed ambiguous states reproduced all 20,924 unique-state constraints. Every emitted native hidden vector plus bias matched the saved producer cache byte-for-byte; every actual hidden word was finite and within [-1,1]. All state-level target values and choices matched exactly.

The checker independently solved each probability simplex-box extremum through the one-dimensional dual's value breakpoints, rather than importing the producer's sorted capacity-filling implementation. The arithmetic is exact Fraction throughout. This verifies DP algebra conditional on the source-qualified native endpoint/probability enclosures, not an independently rerun CTMC kernel or a second neural forward implementation.

All 3,186 charges-only groups, full conditional graph shapes, probability identities and exact fee-rounding bounds were reconstructed. The 28 baseline-action inconsistencies and 11 terminal-winner inconsistencies match the producer. This proves the stated additive-future-value diagnostic; it does not authorize removing charges from clipped cumulative-cost NDU.

## Exact certificates

| Certificate | Nonzero support | Ambiguous supported decisions | Independently verified result |
|---|---:|---:|---|
| Original selected map, radius16/L1 128 | 50 action rows | 10 | Exact minimum-slack lower bound 0.13324250155929243 |
| Same original map, every absolute Q coordinate ≤10^6, with native roundoff | 50 action rows | 10 | Strict corrected contradiction 0.1332377283604194 |
| Original witness after masking ambiguous support, without refit | 40 action rows | 0 | **Inconclusive**; corrected contradiction −2,134,643.6969184177 |
| Separate frozen unique-state witness, every absolute Q coordinate ≤10^6, with native roundoff | 50 action rows | 0 | Strict corrected contradiction **0.12380010423171263** |

Every coefficient was reconstructed directly from the native hidden words and true-trained checkpoint parameters. Every multiplier was interpreted as its exact serialized F64 rational. The original objective, all 294 stationarity coordinates, box correction, K and K/S matched exactly. The native absolute-coordinate shift, residual penalty, per-row delta-plus-score-error allowance and final contradiction also matched exactly for all three retained native certificates. No solver status was accepted as a proof and no multiplier was refitted by this checker.

## Native arithmetic scope

The actual compiled `lib.rs` was read separately from ROG: 35,383 bytes, SHA `eb8c2b9bea955f105fde7b9363dcb34c45c37c3e65ce1d64618f85f7e903a1c2`. It differs from the earlier 28,833-byte source only in formatting whitespace. Its matrix and bias admission bounds are finite ±10^6; its decoder performs 48 separate products with an explicit left-to-right sum and adds the bias last, without a subsequent scale or clip. The hidden encoder and Belief remain fixed.

Instead of reusing the producer's operation-specific recurrence, this checker verified a coarser 97-operation bound:

`E <= ((1+u)^97 - 1) * (49M + eta/u)`, with `u=2^-52`, `M=10^6`, `eta=(M+1)2^-1022`.

Its exact value is approximately **1.0553780072e−6**, strictly below the certificate's `2^-18 = 3.814697265625e−6`. The producer's finer recurrence is smaller still. Thus the common allowance safely covers the actual emitted hidden words and admitted Q coefficients, including the stated subnormal/flush allowance. The proof uses necessary argmax inequalities and permits ties conservatively; no required positive native margin is silently assumed.

## Retained v1 failure

V1 explicitly limited branch arity to one or two. It rejected the actual data after 8,094 checks in 0.2420886 seconds, with no inference result. A pinned schema read found three-outcome READ lists: the first two TRAIN worlds contain 543 deterministic and 156 three-outcome action lists. The v1 plan, code, actual failed job `1a243662123-e37d-c0e9`, output SHA `8caa052ec6f0d768658e3bc18ffb36147ef61e10437df394436ee83a9bfa4677`, and receipts are retained in the adjacent `train64_independent_review_20261204` directory.

V2 only replaces that over-narrow independent probability-extremum implementation and adds fixed four-outcome controls. Its protocol binds the v1 failure as an input. No primary target, candidate, witness, native trace or scientific claim was changed. The immutable result's schema string retains the checker family's `v1` label; its explicit plan hash and v2 directory/job distinguish the corrected audit.

## What is established

Under the supplied finite TRAIN64 reference graphs, fixed encoder and fixed Belief, no admitted native Q-only head can simultaneously realize all the interval-certified unique optimal decisions. The original chosen map also fails even in the larger native parameter domain, but includes ambiguous states and supports a weaker interpretation by itself. Neither statement proves that a Q-only edit cannot improve mean return, that a root-optimal policy is impossible, or that changing Belief or the representation cannot help. Some conflicting states may be counterfactual under an optimal root policy. Generalization, real-market law and generalized NDU are outside this certificate.

All 173 pinned inputs were unchanged after verification. Large raw inputs stayed on ROG. The small exact result was read back with whole-byte SHA verification; transient bounded-binary-helper errors were transport failures only and were bypassed with a read-only compressed stdout transfer of the same pinned result.
