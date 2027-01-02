# Fixed-network ACTIVE × RESET: complete TRAIN64 physics ablation

**Replacing only Reset with the reference parameters slightly improves the fixed-cohort mean, but fails all-state preservation. Replacing ACTIVE, or both blocks, reduces the mean.** These are complete native experiments, followed by an independently implemented exact-arithmetic readback, on the true fit53 training-final network. They are not evidence of market profitability, a new held-out experiment, or a deployed parameter change.

| Policy physics | Mean root gain over the original trained policy | Changed actions | Certified negative states | Unresolved states | Positive / negative roots |
|---|---:|---:|---:|---:|---:|
| LL: regenerated learned ACTIVE, learned RESET | exactly 0 | 0 | 0 | 0 | 0 / 0 |
| LR: learned ACTIVE, reference RESET | [+0.0014849972534899183, +0.0014849972539977706] | 630 | 321 | 16 | 9 / 3 |
| RL: reference ACTIVE, learned RESET | [−0.011658116961524393, −0.011658116960874201] | 374 | 291 | 14 | 3 / 4 |
| RR: reference ACTIVE, reference RESET | [−0.007207015632436452, −0.007207015631616051] | 736 | 362 | 31 | 9 / 4 |

Each arm covers **all 64 TRAIN schedules and 29,215 complete causal States**. Remaining roots have bands containing zero; they are not silently classified as exact ties. The table uses the native interval endpoints, not confidence intervals. The independent Fraction implementation agrees on all action-change, negative-state and unresolved-state counts, and gives contained root bands. Every arm and every quality failure is retained.

The factorial interaction, `RR − RL − LR + LL`, is strictly positive on the fixed uniform-root mean: **[0.0029661040744399787, 0.002966104076418424]**. Its sign does not make RR beneficial: RR still has negative mean and counterfactual-state regressions. A positive mean for LR likewise does not override its 321 certified counterexamples.

## What was changed

The common original is the actual training-final checkpoint `608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937`, rather than the later derived baseline whose 147 Q words differ. All **4,324 neural F64 words**, confusion words, coordinates, task target and action decoder are protected. The independent environment remains packet `776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7`.

The intervention swaps the first four and/or last four entries of the eight raw physical coordinates, then regenerates physical values, generators and transition tables with one common compiler. `R` uses already known reference parameters: this is an informed structural intervention, not discovery of the correct physics from weights alone. The candidate's own mass/forecast features change; the reference environment never consumes candidate tables or scores.

| Arm | Changed raw words / 8 | Changed derived physical words / 8 | Changed G words / 3,267 | Changed T words / 13,068 | Changed neural words / 4,324 |
|---|---:|---:|---:|---:|---:|
| LL | 0 | 0 | 9 | 13,014 | 0 |
| LR | 4 | 4 | 192 | 13,068 | 0 |
| RL | 4 | 7 | 354 | 13,068 | 0 |
| RR | 8 | 8 | 471 | 13,068 | 0 |

The raw 4+4 decomposition is exact over real arithmetic. Literal F64 cancellation need not be exact. Relative to the corresponding regenerated-G row splice, the largest discrepancy is `2.7755575615628914e-16` in RL; the other arms match word for word. Generated LL differs from the original exported T by at most `2.4646951146678475e-14`, but **changes no actual action in any supplied State**, giving an observed numerical-control pass on the complete cohort. These are finite-program diagnostics, not outward certificates for exact continuum CTMC exponentiation.

## Executed qualification

- A separate read-only Physics profile admits only the compiled five-checkpoint menu, original plus LL/LR/RL/RR. Protected network/non-physics fields must match. The existing network-only owner/admission is unchanged; the profile provides no effect authority or production eligibility.
- Actual pinned Rust build: **25 unit tests passed**, then release build; Rust `1.95.0`, locked/offline dependencies, one codegen/linker thread. Actual compiled-source identity is `07e7313308578cd8b4a18d22494d56d36b10c94763849b8c1ed6dacf56af7c04`; qualified binary SHA-256 is `2cb371bd1d859cd328c80ed3d07b44fc19d38be57c8a3cd8a46a20f69a1b9750`.
- **128/128 fixed native requests**, 256 arm-world evaluations, **33.622215 s** wall, 15.765620 s parent CPU plus 14.521769 s child CPU. Native result SHA-256: `0f868a73df7a6e84f8217b5cbd8d352ce2fb5ac1bba3f2a9b8c8ebf91b42734d`.
- **6,862,473 independent checks**, **13.792410 s** wall / 13.703686 s CPU. Actual baseline traces, physical environment, protected weights, actual 48→4 F64 folds, sigmoid scores, legal tie breaking, full DAG values and differences, means and factorial contrasts were checked. Independent result SHA-256: `2c5eb8ba5627e2c00a29a00d16de69603d636f1296746944cd3639222a544632`.
- The independent checker imports no producer implementation and makes **zero neural forwards, optimization calls or random draws**. It consumes the native hidden-state trace; it does **not** independently rerun the complete nonlinear encoder. Its exact simplex calculation is conditional on the previously qualified reference probability enclosures.
- No new sample, fitting, gradient step, physical-parameter search, incumbent update or production-owner call was used. The generated proposal compiler performs 48 small matrix exponentials; it is computation and is reported separately from fitting.

Native job `1a243b1572f-e37d-c80a` and independent job `1a243b24537-e37d-c81a` both finished with exit 0 and complete durable logs. Full graph inputs were rehashed before and after. One run's observed parity is not promoted to a theorem for arbitrary FP implementations.

## Interpretation and limits

This ablation establishes that more accurate physical parameters can change the representation in ways that reduce the utility of this frozen learned readout. It does not identify a unique internal neuron as the cause, prove that the reference physics is generally harmful, or show that jointly adapting a readout could not recover the loss. The raw-parameter truth information is supplied by this benchmark; it is not available for an arbitrary trading checkpoint.

The evaluated objective is **linear expected signed endpoint reward at deadline 6 minus future action fees** under the fixed normalized reference tables. It is neither first-ever-hit reward nor clipped accumulated-cost NDU. “Zero cost” fields concern edit/evaluation charges, not latency/read/repair action fees. All-history States and exact charge words remain in the graph. Complete-state preservation is stronger than a root-mean objective, and the report does not substitute one for the other.

TRAIN64 is an exposed training cohort. There is no population inference, new-blind claim, or selection using fresh64. The intervals certify numerical value bounds under the stated finite-law contract; they do not measure sampling uncertainty or external law uncertainty. No pocket4 private prices, weights or feature rows are included.

## Archive and failures

Read `PROVENANCE.md` before reproducing. Frozen documents and failed attempts remain unchanged. In particular, the first build failed in a dependency linker, and the first scientific execution attempt failed its original **2 GiB evidence-space gate with zero model requests**. Neither is erased or recast as a successful experiment. The final successor preserves the original gates, complete candidate menu and order.

The original `source_inputs.tar.xz` is now exactly reconstructable from 116 natural `source_members/` files plus `SOURCE_STORAGE_MAP.json`, including all four proposals, public TRAIN64 schedules, model/reference inputs and initial reader staging. This storage-only successor preserves the original CI size-policy failure; see `STORAGE_SUCCESSOR.md`. `reader/FORMATTED_SOURCE.tar.gz` contains the **actual compiled** formatted source. `results/*.json.gz` are lossless complete native and independent result records. `evidence/RAW_EVIDENCE_MANIFEST.json` binds 642 persistent raw evidence files totaling 226,539,949 bytes on ROG; those large streams are intentionally not duplicated in this compact PR. They remain required to rerun the independent full readback, and their absence from this PR is explicit.

`python3 verify_archive.py` checks every archived byte and the exact fixed-cohort arithmetic, without a network, model forward, optimization or remote mutation. This checksum/arithmetic replay is narrower than the independently executed 6.86-million-check full graph qualification. See `REPLAY.md` for the exact distinction and source identities.

Repository-wide CI status is not asserted here. The recorded isolated Rust build/tests and scientific executions are the validation evidence for this qualification.
