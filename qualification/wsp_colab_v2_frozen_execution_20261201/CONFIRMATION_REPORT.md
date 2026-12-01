# Frozen 512-world confirmation and rejected B49 weight edit

The new experiment completed all 512 prespecified worlds (256 IID and 256 OOD), totaling 231,918 full reachable states. The native SIGN program passed the frozen structural and positive-event gates. The separately preregistered B49 weight candidate failed and is not adopted. These are supplied-model task utilities, not trading returns; no current production checkpoint was changed.

## Complete comparator results

Each gain is against the same KEEP policy on the same world. W/T/L counts exact positive, zero and negative initial policy-value differences. Gradient arms are historical fixed Q147 comparators; no model was trained on these 512 worlds and no equal-total-compute comparison is claimed.

| Arm | IID mean Δ | IID W/T/L | IID min Δ | OOD mean Δ | OOD W/T/L | OOD min Δ |
|---|---:|---:|---:|---:|---:|---:|
| KEEP | 0.0000000000 | 0/256/0 | 0.0000000000 | 0.0000000000 | 0/256/0 | 0.0000000000 |
| NATIVE_INTERVAL_SIGN | 0.0004750751 | 28/228/0 | 0.0000000000 | 0.0465902510 | 80/176/0 | 0.0000000000 |
| COMPILED_PROBABILITY_HEAD | 0.0003624487 | 36/176/44 | -0.1320364242 | 0.0444711751 | 85/134/37 | -0.2884957381 |
| DIRECT_SOURCE_PROBABILITY_NO_EDIT | 0.0003624487 | 36/176/44 | -0.1320364242 | 0.0444711751 | 85/134/37 | -0.2884957381 |
| ORACLE_SIGN_COUNTERFACTUAL | 0.0004750751 | 28/228/0 | 0.0000000000 | 0.0465902510 | 80/176/0 | 0.0000000000 |
| ORACLE_FULL_COUNTERFACTUAL | 0.0003624487 | 36/176/44 | -0.1320364242 | 0.0444711751 | 85/134/37 | -0.2884957381 |
| EDIT | 0.0128903117 | 61/154/41 | -0.5735529504 | 0.0047465454 | 9/238/9 | -0.1722372203 |
| GD128_FULL | -0.0030925211 | 99/43/114 | -0.3433376186 | -0.0004760699 | 32/204/20 | -0.5538695283 |
| GD128_EIGHTH | 0.0112916883 | 43/186/27 | -0.4395130766 | -0.0023770274 | 7/240/9 | -0.5399039571 |
| REPAIR_EDIT | 0.0057656657 | 53/165/38 | -0.4956595458 | 0.0071546150 | 16/233/7 | -0.4278461037 |
| REPAIR_GD128_EIGHTH | 0.0053115753 | 33/204/19 | -0.2196723547 | 0.0041914422 | 7/248/1 | -0.0485929746 |
| STOP | -0.1945576545 | 20/0/236 | -0.5626016111 | -0.0961918218 | 82/0/174 | -0.5974387068 |
| SUBMIT_0 | -0.1783102802 | 50/7/199 | -0.7890611443 | -0.0833998092 | 27/162/67 | -0.7256102302 |
| SUBMIT_1 | -0.2108050288 | 34/4/218 | -0.7434045384 | -0.1089838343 | 85/29/142 | -0.7676680802 |

Every one of the 26 unconditional paired Hoeffding lower bounds is negative. Positive sample means do not establish unconditional population superiority. The complete bounds and every loss are retained in RESULT.safe.json.

## Expanded control versus fixed-architecture weights

SIGN swaps the original terminal score words when an outward numerical interval for the supplied model probability proves the old terminal direction wrong. STOP, all Q scores, the terminal score multiset, continuation choice and stopping time are preserved. Original base-model tensors are unchanged: this is an expanded semantic control program, not a pure fixed-architecture weight edit.

The terminal-gain theorem assumes that the interval contains the probability under the evaluated law and that the DAG branch weights are nonnegative. It follows by backward induction: unchanged continuation choices propagate nonnegative terminal improvements. It does not infer population safety from an absence of sampled losses. The interval encloses numerical evaluation of stored model points; it does not cover epistemic uncertainty in those points.

The input includes the supplied public six-step exogenous schedule and completed observations, with no future realized packet or evaluator label. This research contract is not a claim that future market drives or the market law are known.

SIGN equals the own-law oracle-sign counterfactual on every captured score word. The compiled affine probability head equals the direct source-probability no-edit control on every word. Neither identity is a predictive advantage over its same-information control. The full probability head changes confidence/stopping and has real losses despite positive averages.

## Prespecified inference

The primary event is exact Fraction root gain >= 1/1024. IID has 20/256 events and OOD 78/256. At one-sided alpha 1/80, exact-binomial-certified probability lower bounds are 0.04497381448081112 and 0.24152802739989662. The OOD beta proposal was rounded downward 12 ulps before exact integer tail certification.

Conditional on the stated global pointwise nonnegative-gain theorem, multiplying by 1/1024 gives mean-gain lower bounds 0.00004391974070391711 and 0.00023586721425771154. These conditional values must not replace the negative unconditional bounds.

The two event tests consume alpha 1/40. The 26 unconditional bounds each use alpha 1/1040, another 1/40; the primary joint budget is 1/20. The separately registered B49 appendix has two alpha .005 mean bounds, family .01; the union budget is at most .06.

## Strict readback and the cross-host boundary

The unchanged frozen verifier passed in the original Colab environment: 39,426,060 source-feature/hidden/score words, 7,168 exact policy DPs and 3,246,852 action/value pairs. All native model/schedule/history bindings, numerical enclosures, score protections and exact event tails passed. Independent stopping traversal checked 4,771 visited states, 1,924 terminal state/tick events and 4,259 positive edges, plus exact terminal-occupancy gain attribution.

An earlier H cross-host readback failed strict score equality. On the first world, hidden words were identical but 20 terminal score words differed by at most 2.220446049250313e-16, with unchanged actions. H was Python 3.14.4/NumPy 2.3.5. A numerical-kernel difference is plausible but not isolated conclusively. This remains a recorded failure. No tolerance was relaxed. The same original verifier then passed on existing original Colab inputs/outputs, without new worlds, parameter changes or native-program reruns.

## Frozen B49 appendix: rejected

The real B49 candidate gzip SHA is 5868f3ed9ea1a3c3a14999f6f03b2c848cdaae2e2b2ececb259005e448db3827. It changes only 49 belief parameters, was selected on the old 980-state calibration, and was registered for this new draw before world generation. The fourteen primary arms remained unchanged.

| Domain | Mean gain | W/T/L | Worst gain | Gains below -.05 | Mean lower bound |
|---|---:|---:|---:|---:|---:|
| IID | -.0006522203199727847 | 21/195/40 | -.0807984174993335 | 1 | -.5145743817194115 |
| OOD | -.003382656216054296 | 9/230/17 | -.4415249672401842 | 11 | -.6241176183814097 |

It changes 3,011/4,130 actions; 2,039/3,508 states have negative KEEP advantage and 4,106/4,553 have lower complete value, respectively. Both adoption gates fail. An independent recursive Fraction verifier passed 1,024 policy DPs and 463,836 action/value pairs, all exact root gains, all negative counts, unchanged Q147 score words and all registered statistics. The H verifier checks captured original-Colab score words rather than rerunning H exp. B49 has no SIGN-style global noninferiority theorem.

## Checkpoint, source and execution identity

The actual checkpoint is joint-policy-v1, Renewal fit53: X85 -> tanh H48 -> four outputs, w1[48,85], b1[48], w2[4,48], b2[4]. Actual neural fields contain 4,324 scalar words; separate metadata parameter_count is 4,332. The counts are preserved separately. KEEP gzip SHA is b412cd6743563caaa57d66399c46afdd7394bfd4fe4c964a84e221b3c23ffd24 and decompressed JSON SHA is 56f1440b6ac62ed8c35edbeabfff7503e8aab4c5d739f9dc1487f6845890e437.

The scientific protocol is at [39667b18](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/39667b181a3fcfd1a37014b9a3f0f41e3cf4fd88/qualification/wsp_analytic_belief_confirm_20261201/PROTOCOL.json). Durable new-draw source was frozen at 6e74c0d3aeb35d9616b744a768c87a1d5d978a2d. The single 16,384-byte seed artifact, SHA e6ae2cd154b315312855ff83c106e814c11d52e827f418f34ec3a94514d49b67, was persisted before generation. Frozen input ZIP SHA is 8f08d17f9262fc5036a177cbb5c2b1a5b8fecc6970e7e08db79a4ec5e3c8d967. Duplicates and old-128 overlaps were zero; any duplicates would have been retained.

Kaggle transport/carrier attempts produced no scientific run. The sole science execution used official Colab in eight fixed 64-world batches. Original b01 run-waiter and b04 read-only status timeouts were preserved; recovery fetched those original completed jobs rather than resubmitting their worlds. Final readback and B49 evaluation used the same original Colab environment. The kernel has been explicitly handed to the parallel public research task.

Measured eight-block scientific CPU is 207.395276343 seconds, native child CPU 7.317032 seconds and summed scientific-body wall time 219.073904226 seconds. Same-environment readback costs 38.791416 CPU seconds. B49 evaluation costs 13.287697 CPU seconds and independent exact readback 3.20456721. Provider setup, transport, interrupted waiters, and historical comparator construction costs remain separate. Short experiment runtime does not substitute for sustained methodology research.

The previous completed 512 draw lost its original temporary records. This is a separately identified new experiment, not a reconstruction or a 1,024-world pooled result. The now disclosed new512 must not be reused as a fresh holdout for later candidate selection.

## Evidence coverage and remaining claims

Eight original raw batch ZIPs total 206,690,395 bytes and contain 267 authenticated files each. B49 raw is 7,793,040 bytes. They are durably retained at fixed host paths. The separate delivery package contains original summary/readback archives, all per-world observations and per-member SHA indices, checkpoint/schema identity, source pins and failed H diagnostic. It does not contain those 214,483,435 original raw bytes; the private coverage/index files state how to retrieve them exactly.

This closes the frozen expanded-control confirmation and rejects one actual persistent B49 edit. It does not establish production market utility, an epistemic-uncertainty guard, equal-budget superiority to training or universal fixed-architecture repairability. Subsequent old-development searches must serialize actual parameter changes and verify complete policy value differences. The new512 cannot select those candidates.
