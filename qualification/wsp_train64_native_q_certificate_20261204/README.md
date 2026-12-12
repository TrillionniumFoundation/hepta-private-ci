# A native Q-only impossibility certificate on the original Hepta TRAIN64

The true fit53 training-final checkpoint leaves a substantial continuation-value gap, but repeatedly fitting the same three affine Q heads cannot attain the full statewise optimum. This archive gives an exact, independently reconstructed certificate for that claim. It is a negative representation result, not a new improved model or a generalization claim.

The checkpoint is the actual `608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937` training final, not the later `d64…` proximal-head edit. The 64 public schedules are the original TRAIN cohort recovered from the historical training archive. The environment is the separately frozen `776d8403…6b7` reference: historical benchmark CTMC tables and TRAIN-calibrated decoder, with explicitly normalized rows. No new schedule or fresh64 test result was used in the fit or certificate.

## Main result

| Quantity | Actual result |
| --- | ---: |
| Original TRAIN worlds / complete states | 64 / 29,215 |
| Source-qualified feature extraction | 32 native calls, 4.762391 s |
| Feature widths | public43 + mass33 + bank9 -> hidden48 -> output4 |
| Original action constraints | 22,056 |
| Unique-optimum-only constraints | 20,924, after excluding all566 ambiguous states |
| Original bounded-domain minimum slack lower bound | 0.13324250155929243 |
| Original selected-map native-domain contradiction | 0.1332377283604194 |
| **Unique-optimum native-domain contradiction** | **0.12380010423171263** |
| Additional native-domain successor solve | exactly1, 1.628229 s LP / 2.280942 s complete |
| Independent reconstruction | 2,048,497 checks, 9.592092 s |

The final claim covers **every Q coefficient/bias in the current native admission interval [-1,000,000,1,000,000]**, with the encoder, first layer and Belief fixed. It no longer assumes the proposal solver's radius16/L1 128 edit budget. A 50-row action-only witness remains contradictory after exact stationarity-residual correction and a conservative allowance for every binary64 product, sum and bias addition. Native ties are covered by necessary, zero-margin argmax inequalities.

Every supported decision in the second witness is interval-certified uniquely optimal in the fixed-B action class. Thus no admitted native Q-only head realizes all these optimal decisions simultaneously. This does **not** prove that no Q edit improves the mean, that no root-optimal policy exists, that all 4,324 network parameters lack capacity, or that a different Belief/encoder cannot help. Some states may be counterfactual under a root-optimal policy.

## Why the result changes the research plan

The uniform TRAIN root values are:

| Policy class | Certified interval |
| --- | --- |
| True trained policy | [0.24453615901886666,0.24453615902163767] |
| Best continuation with current terminal Belief decision | [0.3273770677295985,0.32737706773222736] |
| Free terminal choice and continuation | [0.3274000129446426,0.3274000129472712] |

Only about 0.0000229452 of the oracle value gap is due to the restriction on terminal label choice. However, Belief confidence still sets the score threshold against continuation, so its magnitude can matter to representability even when its sign is nearly sufficient. The evidence motivates changing the representation or the joint Belief/Q score geometry, and compiling safe partial improvements instead of insisting on an unrealizable complete target table.

The same reconstruction finds3,186 groups differing only in accumulated charges, including28 with different trained actions and11 with different terminal winners. The additive-future-value quotient theorem accounts for actual fee-rounding differences. It does not justify dropping cumulative cost from clipped NDU.

## Proof outline

For exact action rows `A(theta-theta0)<=b_delta`, nonnegative represented multipliers y and `s=A^T y`, every real-affine candidate in the absolute native box must satisfy

`K_abs = -b_delta^T y - s^T theta0 - 10^6 ||s||_1 <= 0`.

If a native binary64 candidate chooses the requested actions, the necessary inequalities can be relaxed by at most `delta+n_Q*E_Q` per row. Here delta=2^-20, E_Q=2^-18, and n_Q is1 or2. The exact operation recurrence bounds actual error by2.826628e-7; an independently derived coarser97-operation bound is1.055378e-6. Both are below E_Q. The positive witness exceeds the complete weighted allowance. Solver convergence is not used as proof.

The first target map contained ambiguous choices. Simply removing its10 ambiguous witness rows makes the certificate inconclusive (about -2.1346e6 after residual correction); this failure is retained. The separate successor excludes all ambiguous target states before its one new solve, then verifies the new action-only witness exactly.

## Independent verification and retained failures

The independent checker uses only Python standard-library exact fractions. It reconstructs all graphs, raw hidden words, both Bellman recursions, selected policy values, coupled differences, ambiguities, charge quotient records and constraint descriptions directly from the pinned native responses. Its probability-box extrema use a one-dimensional dual breakpoint enumeration rather than the producer's sorted capacity fill. It imports neither producer code, NumPy nor SciPy, and runs no solver or model.

Independent v1 failed its own overly narrow one/two-outcome precondition after8,094 checks. Actual READ branches can have three outcomes. V2 retains that failure and corrects only the independent probability-extremum implementation. It verifies all173 pinned inputs unchanged. The failed masked witness, build v1 nextest PATH failure, and build v2 wrong-field/missing-fixture compiler failure are included. No failed scientific result is relabeled PASS.

## Files and reproduction scope

- `primary/`: frozen source, theorem, plan, exact witness and complete primary summary.
- `native_domain/`: separate plan, roundoff theorem, original/masked/unique witnesses and exact results.
- `independent/`: both independent audit versions, including the failed v1 and actual compiled decoder source.
- `feature_reader/`: the complete319,080-byte source/input stage archive, final formatted source archive, build identity and result, both build failures, and every native request/response hash from the32-call extraction.
- `execution/`: actual bounded jobs and source identities; no live model or service was changed.
- `unexecuted_successor/`: a forced-prefix root-optimality proposal. Its source-staging launch is historically unknown after a transport failure; **the scientific LP was never dispatched**. It is not a completed result and is excluded from every table above.

`python3 verify_bundle.py` verifies package hashes, embedded source/input tar members, result invariants and the exact algebra of stored native-domain witnesses. It does not pretend to rerun the neural encoder or independently recover all hidden/graph rows. Those complete raw response streams remain at the pinned ROG paths in the extraction manifest. The included source/input stage contains the actual checkpoint, reference, all64 schedules, reader source and Cargo lock so a fresh scientific reproduction can reconstruct them. The historical execution scripts intentionally retain their original absolute paths and source identities; a relocated run must bind its new paths and hashes as a new reproduction, not alter the historical receipts.

The full newer-scene negative result is separate: [PR8020](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8020). The older two-scene sparse compiler is [PR8010](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8010). This certificate does not rescue those candidates' generalization. All work here is research-only, with no live adoption, order execution, or production NDU claim.
