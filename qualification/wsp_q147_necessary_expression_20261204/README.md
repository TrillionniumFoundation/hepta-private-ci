# Fixed fit53: two bounded Q147 impossibility certificates

## Outcome

On the same already exposed 32 IID + 32 OOD schedules, **neither fixed Belief head admits a Q147 edit in the declared budget that makes every selected state's local restricted-oracle action regret at most `2^-20`**. This is supported by exact positive Farkas contradictions, not an optimizer's infeasible flag.

| Fixed B | Strictly unique target states | Necessary action inequalities | Nonzero proof multipliers | Exact corrected contradiction, decimal display |
|---|---:|---:|---:|---:|
| Actual training-final B | 13,562 | 21,152 | 50 | +0.1992949390714654 |
| Previously frozen compiled B | 13,565 | 21,158 | 50 | +0.18310833148687597 |

The encoder and Q anchor are the actual training-final checkpoint `608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937`. The common edit budget is `sum(abs(delta_Q)) <= 128`, `max(abs(delta_Q)) <= 16`. Each case uses its own **fixed-B restricted Bellman oracle**, so limitations of the B head are not silently charged to Q.

A separate retention argument is stronger for specific states: with compiled B fixed, its best possible restricted-oracle value is strictly below the original policy value at **593 IID + 413 OOD states**. These include **333 IID + 189 OOD terminal states**. At those 522 terminal states, no continuation action is legal; any Q-only edit, regardless of its parameter budget, leaves the bad terminal choice unchanged. The portable checker independently rederives all 522 losses from native score and endpoint interval words.

The full 1,006-state argument depends on the frozen reference graph and its restricted Bellman interval computation. The 522-state subset additionally has a direct, small exact-rational witness. These are finite reference-domain claims, not market-loss or production-admission certificates.

## Lineage and non-duplication

The one retained eight-model evaluation is archived in [PR8020 at pinned head `7d4e7787`](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7d4e77870fabf6059a4f84332958df8131ffc3e4/qualification/wsp_fit53_fixed64_reference_20261204). Its schedule SHA is `599cfb05beb8bd2d667d048ed68304d9cabe7e7b29a3097bede1d51ddd201b26`; result SHA is `c97409c73fa2c4dd7b9448d4e234185279da240828f8e7a9ba3f18b4ade27f56`. This change does not repeat that experiment or count its results as another evaluation.

That evaluation found combined LP Q/B mean gains of approximately **−0.190416281 IID / −0.101013305 OOD** against the true trained model. All 18 prespecified simultaneous intervals include zero. The observed failures refute universal preservation on this finite sample; they do not establish a negative population mean or significant LP-versus-FISTA superiority. PR8020's original initiating actor and entropy provenance limitations, and the 512 unavailable historical schedules, remain unchanged.

This archive adds post-outcome diagnosis, sealed before its new native hidden export and feasibility execution. It introduces no deployment candidate, parameter fit, new schedule draw, or holdout efficacy claim. The original TRAIN64 representation workflow with manifest beginning `3718984b` is a different data set and uses a minimax/positive-margin target. Its results are not included in these necessary-condition proofs. PR8017's 651-constraint norm certificate and PR8019's old guarded 11-word candidate are also distinct, previously published work.

The independent environment reference remains `776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7`: normalized historical CTMC plus the TRAIN-fitted decoder. It is an endpoint task with represented incremental fees. It is not clipped Q32 NDU, a general first-passage/reset objective, or established market physics.

## Why the relaxation proves something

[THEOREM.md](THEOREM.md) gives the complete argument. We retain only states whose best restricted-oracle action lower bound exceeds every alternative upper bound by more than `epsilon = 2^-20`. Any policy with local oracle action regret at most epsilon must choose that action there.

The constraints impose **zero action-score margin**, with an outward relaxation covering native F64 dot error over the entire allowed parameter box. They do not demand the former sufficient `+epsilon` score margin. Native hidden words are fixed; the exact-real affine score is used only with a conservative rounding envelope. Infeasibility of this weaker necessary system excludes the declared local objective in the declared class.

The 294 LP variables are 147 parameter displacements and 147 absolute-value auxiliaries. For a nonnegative dual proposal `y`, the exact verifier recomputes `r = A^T y` and checks

```text
K = -16 * sum(abs(r_delta)) + 16 * sum(min(0, r_aux)) - y^T b > 0.
```

The residual is not assumed to be zero. All coefficients, original right-hand sides and the correction are checked as rational numbers. Each case has 50 positive multipliers. The decimal K values in the table are displays; complete exact fractions are preserved.

These certificates do **not** prove that root return cannot improve, that the original policy cannot be retained with its own B, that an unrestricted edit is impossible, or that another B/encoder/basis cannot work. Bad unreachable states can violate the local objective while leaving a root unchanged. The Q147 result therefore closes a specific representability question, not every route to improvement.

## Four-component oracle-regret attribution

The two `oracle_regret_*` assets preserve the separately sealed, zero-forward analysis of all eight old policies. Its identity is

```text
V*(root) - V_pi(root) = sum_s occupancy_pi(s) * [V*(s) - Q*(s, pi(s))].
```

Terminal decisions split into terminal action choice and stop timing; continuation decisions split into continuation action ranking and continue timing. Occupancies follow the original frozen policy, not uniform state weights. This differs from PR8020's complementary reward-minus-fee decomposition.

| Joint LP minus actual trained, mean oracle-regret component | IID | OOD |
|---|---:|---:|
| Terminal action choice | +0.007046679760 | −0.020564125907 |
| Stop timing | +0.113744246387 | −0.018773218079 |
| Continuation action ranking | +0.070113100812 | +0.097129801509 |
| Continue timing | −0.000487745969 | +0.043220847040 |

Positive entries mean increased regret. This identifies action-level losses under the full-information reference oracle. It is not an independent causal identification of a representation defect, and these losses are not automatically recoverable by Q-only editing. The bounded necessary-condition diagnosis addresses that further question for the two fixed heads.

All 234,136 stored policy/state values were checked against the prior outward Decimal readback. All 512 policy/world occupancy, terminal-mass, telescoping and reward/fee identities passed, after five deterministic fixtures and one stochastic fixture. Analysis took 31.001 seconds and made zero native calls, fits or draws. An LP continuation score above a reward bound is not by itself a bug: the old contract promised ranking, not calibrated Bellman Q values.

## Actual execution and the preserved resource failure

One common read-only native export covered 29,267 states in 32 paired requests. Native identity-gauge scores, actions, state words and legal masks matched the retained baseline rows; compiled B used its previously retained native responses. The original sealed implementation is `d375b81aa986a505b471ad3a570bd1227622b91ffcac6ce680797be0e2b5563b`; binary is `d2977cbe7c072eeda9c9df29ccf4d71094f05874775222cb3dad368bdacaf39a`.

The exporter build passed formatting, 21 nextest tests, strict Clippy and release build. Three preceding setup failures are retained: missing nextest PATH, a fixture-relative-path issue and unused imported API warnings. No scientific result or core implementation was changed to hide those failures.

The first trained-B run reached the dual solver and failed with `std::bad_alloc` under its 2 GiB address-space limit. The primary numerical result was not serialized before that exception. The original `FAILED_OR_UNKNOWN` receipt and traceback remain intact; that run alone proved nothing.

A separately sealed, explicitly authorized resource-failure supplement preserved all original mathematical constraints and hashes:

| Case | Supplement operation | Limit per solve | Address space | Actual wall | Peak RSS |
|---|---|---:|---:|---:|---:|
| Compiled B | Its previously unused 1 primal + at most 1 dual | 60 s | 2 GiB | 1.806 s | 309,168 KiB |
| Trained B | 1 supplemental dual; **0 new primal** | 60 s | 4 GiB | 0.777 s | 309,728 KiB |

Both clean workers used one BLAS/HiGHS thread and sparse matrices of about 14.7 MB. There was no dense square identity allocation, new native call, draw, threshold, budget or candidate. Both proposed dual vectors are archived and SHA-bound. Only subsequent exact residual-corrected checks changed the verdict from unknown to proved infeasibility.

## Portable verification

From this directory, run:

```bash
python3 verify_bundle.py --self-test
```

This standard-library checker verifies every archive member and frozen source, both protocol seals, both original dual arrays, exact row semantics and whole-budget rounding bounds, all weighted constraints, both residual corrections and all 522 terminal witnesses. It also rejects four deliberately corrupted in-memory proofs. It uses no assertion statements and rejects optimized `python -O` invocation. It makes no network, model or solver call.

The proof archive includes only the 147 anchor coefficients and 88 distinct hidden rows necessary for its two certificates, plus small native score/legal witnesses. Full checkpoints, the complete hidden matrix, raw native responses and optimization matrices remain at their pinned private owner locations. Hashes do not recreate those private inputs. Portable verification is an exact algebra check conditional on native/oracle provenance; it is not a third independent CTMC implementation.

The three Q147 assets contain all 115 original members: `q147_native_sources.tar.gz` holds source/build records, `q147_certificates.tar.gz` holds portable proofs and dual proposals, and `q147_execution.tar.gz` holds protocols, failure/recovery records and the private-owner manifest. The original `MEMBERS.json` gives byte sizes and hashes. `oracle_regret_aggregate.tar.xz` and `oracle_regret_worlds.tar.gz` preserve all 69 original attribution members. [OWNER_REPLAY.md](OWNER_REPLAY.md) explains existing-input verification without rerunning native or optimization work.

## Delivery correction

The initial head `5c8f6aeda7ae945add73d89f28a269838b2924dc` failed the repository's unchanged 512,000-byte blob gate: its proof and attribution aggregate files were 672,711 and 826,421 bytes. The corrected delivery uses five semantic assets, each below that cap. `PACKAGING_V2.json` records both original archive identities and all unchanged attribution member hashes; the proof's original member manifest is preserved. No scientific member, protocol, objective or result was modified. The original large aggregates remain in their private evidence locations and earlier commit, while `split_delivery.py` reproduces this packaging from them.

`prior_portable_review.tar.gz` preserves the original nine-payload manifest and the separately authored replay record: both exact certificates, all 522 terminal witnesses and four corruption controls passed in 0.5613 seconds, with input bytes unchanged. That review covers the initial package. The corrected reader additionally verifies the same frozen members across the new semantic assets; its proof algebra is unchanged. Packaging checks do not convert the separate RBE image-pull HTTP 401 failures into CI success.

This qualification archive changes no production Rust module, model, Runtime pointer or live service. Repository CI is a separate exact-head gate; the recorded scientific checks do not substitute for it.
