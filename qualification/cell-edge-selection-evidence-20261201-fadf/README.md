# Fixed Cell structure selection: original native evidence

The combined source `e6325ee1040e3ada1a5424e502e4b840edb8b941` passed the original complete neuron package: **257 passed, 0 skipped, 0 retries**. The denominator is 250 library tests plus 7 existing example-harness tests. The original failed compilation is preserved alongside this success.

## Runs and source custody

| Attempt   | Run / job                                                                                                         | Source                                     | Observed result                                    |
| --------- | ----------------------------------------------------------------------------------------------------------------- | ------------------------------------------ | -------------------------------------------------- |
| First     | [46602132711](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46602132711) / 142485763761 | `f36f7ba6959d63482c7d9532a6c448ba0927c7bc` | 32 E0659 macro ambiguity errors; no test execution |
| Corrected | [46603029921](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46603029921) / 142488765574 | `e6325ee1040e3ada1a5424e502e4b840edb8b941` | Complete native qualification passed               |

The correction adds only `use pretty_assertions::assert_eq;` to the selector test module. It changes no production calculation, acceptance condition, assertion, budget, or test selection. The first source remains reachable at `evidence/cell-selection-pre-macro-20261201-fadf`.

The source is split into review stages [#7815](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7815), [#7816](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7816), and [#7818](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7818). Native qualification applies to the exact combined final head. The intermediate stages are not independently qualified executions.

## Original retained bytes

`PROVENANCE.json` pins both complete original ZIPs and full decoded GitHub job logs by length and SHA-256. Neither ZIP was repacked. The first archive contains 345 manifest members; the corrected archive contains 515. The earlier local artifact-only reads verified every original manifest member and are preserved verbatim as `FIRST_READBACK.txt` and `PASSED_READBACK.json`.

Each archive includes source snapshots, command logs, per-command costs, a result receipt, and actual retained executables. The first build produced only the example ELF; it was not executed. The corrected archive retains **two distinct executed ELFs**:

| Executable                              |   Bytes | SHA-256                                                            |
| --------------------------------------- | ------: | ------------------------------------------------------------------ |
| `codex_hepta_neuron-3ff8af4a72b553eb`   | 8352952 | `4c111f49bf5764aadd258a07adeaeaaad72185b758c0b73369d92f6a16f4baba` |
| `digits_kernel_router-475705d6860dfbdc` | 3009568 | `8ead01ba9be73e56f7b918e269440b69e45dfb191dec4f2f52fa219436f05fe4` |

The 165 selected source paths matched before/after/final snapshots for the successful qualification. Executable bytes matched before and after the final tools. The actual gate order was the original complete `just test -p codex-hepta-neuron --all-targets --locked --retries 0`, followed by original `just fix`, original `just fmt`, and clean-source checks. No tests or numerical executions followed fix/fmt.

This evidence branch does not move the qualified source or scientific refs. The last local archival-preparation output was truncated and then the executor became unavailable. A pass for that final evidence-package formatting/policy command is therefore **not claimed**. The earlier preserved artifact readbacks and the hosted native qualification are distinct from that unconfirmed archival-preparation command. No replacement model or data-study run was made.

## What the controls establish

The controls execute the original ridge fitter and Q24 heads for Direct and one real upstream ReLU edge. They check both selection outcomes at declared prices, removal of an unused edge through the declared exact tie, missing-source and failed-fit cost retention, and rejection of out-of-budget rows or a mismatched ridge coefficient before factory work. The earlier four real-edge controls and three exact-objective controls also passed.

The selection objective uses sums, with no hidden averaging:

`J = task squared error + lambda * parameter drift squared + price * N * edge work`.

The parent prior is extended with zero weights on appended columns; bias and frozen uncertainty retain their meaning. The original per-fit bounds remain at most 64 features and 256 rows. When both candidates succeed, two fits and their two fresh scoring passes perform **4N base encoder forwards**. N rows is not a claim of only N physical forwards. Costs for failed and unselected attempts remain in the receipts.

The three-row authored absolute-value fixture has different capacities: Direct has 4 trained scalars and 6 child scalars in total; the linked child has 6 trained and 9 total scalars, plus 6 frozen upstream scalars. It proves the declared numerical mechanism. It is not a capacity-matched quality study.

## Costs and limits

| Attempt                        | Whole runner wall seconds | Child CPU seconds | Runner CPU seconds |
| ------------------------------ | ------------------------: | ----------------: | -----------------: |
| First compile failure          |              20.034874555 |         27.351924 |        0.040034723 |
| Corrected native qualification |              34.595173804 |         45.935772 |        0.079516651 |

These whole-runner intervals include build and all crate checks, with final tools on the successful path; they exclude checkout, tool installation, final manifest construction, and artifact upload. Nested intervals must not be added twice. They are not a selector-only benchmark or a demonstrated training speed advantage.

This is selection from a fixed two-candidate set with an explicitly supplied price. It does not demonstrate autonomous topology growth, learned upstream representations, natural agent trajectories, teacher correctness, held-out improvement, retention on new real tasks, or a foundation model. B12 remains open. A future scientific protocol must include a feature-matched flat control and capacity-fair ensemble comparisons; relabeling the same fixed nonlinear basis as a circuit cannot establish a distinct predictive advantage.

Only the two exact original ZIP paths are added to the existing asset allowlist. The default 512000-byte policy, original checker, and workflows are unchanged.
