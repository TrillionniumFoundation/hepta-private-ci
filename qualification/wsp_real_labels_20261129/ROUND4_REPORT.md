# Matching the actual objective reaches 2/3 internal gates

A single derivative-assisted local compilation from each original parent now passes the unchanged development-and-held quality gate on parents **137 and 557**. The reused BP128 heads pass on **137 and 311**. The compiler's mean target held NLL is 2.688161 versus BP's 2.699683, while retained NLL is worse: 3.347344 versus 3.318779. Equal pass counts do not establish equal model quality or an overall speedup.

The source objective is `target CE + 1.0 * old teacher KL + .001 * ||delta||^2`. This round uses its local categorical-Fisher model `Ftarget + Fretained + .002I`, with the same .20 norm ball. The previous additional .01 KL ellipsoid is removed. Directions remain the same 16 SVD components of one exact parent-point target gradient. No BP-derived budget or held-selected penalty is used.

This is explicitly **derivative-assisted compilation**: one analytic gradient and 16 exact graph JVPs per parent, followed by a local spectral solve and scalar radius root. It is not strict gradient-free Weight-Space Programming. The parent already trained on all 72 labels; target classes 0–35 are not unseen classes. All actors and earlier held outcomes are historically known.

## Results at the unchanged gates

| Parent | Development scale | Target held NLL change | Retained held NLL change | Retained top-1 change | Compiler joint gate | BP128 joint gate |
|---|---:|---:|---:|---:|---|---|
| 137 | .5 | -.113982 | +.084934 | -.010435 | PASS | PASS |
| 311 | 1 | -.154938 | +.124030 | -.006957 | FAIL: retained NLL | PASS |
| 557 | 1 | -.162882 | +.090747 | -.013913 | PASS | FAIL: target gain .099526 |

Both development and held require target NLL reduction at least .10, retained NLL increase at most .10, and retained top-1 loss at most .02. Every sealed head must also pass exact F32 radius admission. The mean retained NLL increase, .099904, is just below .10, but the per-parent violation on 311 remains FAIL. Averaging it away would misstate the gate.

| Method | Target held NLL | Retained held NLL | Overall held NLL | Target top-1 | Retained top-1 | Joint gates |
|---|---:|---:|---:|---:|---:|---:|
| Parent | 2.832096 | 3.247440 | 3.014264 | .240036 | .198841 | — |
| Prior hard-KL-capped Fisher | 2.741092 | 3.306021 | 2.988868 | .251812 | .193043 | 0/3 |
| Objective-matched compiler | 2.688161 | 3.347344 | 2.977277 | .261775 | .188406 | 2/3 |
| Prior BP128 | 2.699683 | 3.318779 | 2.971217 | .266304 | .184928 | 2/3 |

Compiler-minus-BP target NLL is -.011522, with exploratory actor-bootstrap 95% interval [-.027720,.005091]; the interval includes zero. Retained NLL is +.028565 [.010934,.049610]. Overall NLL is +.006060 [-.009839,.023853]. The compiler therefore has a measured retention disadvantage, while the apparent target advantage is uncertain on these actors. These paired intervals use the same 16 historical actors after averaging three parents, with no multiple-exploration correction.

Choosing compiled heads for 137/557 and BP for 311 from the held results would be an oracle selection. No such 3/3 system is constructed or claimed. A prospective selection policy and independent actors would be required to establish that behavior.

## What this comparison resolves

The direction and exact-JVP fixes alone produced accurate local models but weak target improvement under the extra hard-KL cap. Matching the actual BP objective raises the gate count from 0/3 to 2/3, at a retention cost. This closes the specific question of whether a one-solve local compiler can produce useful actual head changes on these parents. It leaves consistent retention and fresh-cohort quality unresolved.

The new raw proposals predict old-output KL .065288, .067416, and .049431. Their norm constraint is active for 137/311 and inactive for 557. Development chooses half of the first proposal and the complete other proposals. These scales were fixed from the same four candidate slots: KEEP, .25, .5, and 1. No additional selection slot or held-directed rescale is introduced.

The SPD spectral radius solver satisfies stationarity to at most 8.34e-16. Exact JVP contraction agrees with the independent full analytic gradient to at most 9.88e-15. These are local numerical statements. Categorical Fisher omits nonlinear-logit second-derivative terms; neither the local optimum nor a selected empirical pass is a global NDU or trading-return certificate.

## Final-byte and source integrity

All three selected F32 candidates pass the exact integer radius predicate. Their norm ratios are .09999999994, .199999999888, and .193962176505. A full-scale 137 proposal required one inward correction before development evaluation; its selected half-scale candidate did not. The original parent archives, protocol, source, baseline heads, candidate archive, and development choices are hash-bound.

Protocol SHA-256: `49f79afd4fa2937c785bd7893f5ede890120bccaa5bd5ebd5142ad8007aa1260`.

Selection SHA-256: `28c39200870893c34180413befe25b8bb8bc99431e3b4eef6f1fcbe48569eaff`.

Selected-head archive SHA-256: `cd4578fe0e4e128ac32b46a98d5d8fcbe1438afefad94867ed9127cd8f24bd20`.

The separate native runtime qualification is responsible for independent original-checkpoint admission, score parity, and actual transaction restoration. This Python report does not count an unexecuted native check as passed. The sealed candidate identities above are the handoff contract.

## Costs and reproduction

Full fit and all-parent seal took 2.196s; separate historical held replay took .724s. Per-parent compilation took .812/.477/.447s, and compilation plus exact byte admission and development selection took .908/.559/.527s. There are three new analytic full-head gradients, 48 JVPs, zero new finite probes, and zero new BP optimizer updates. Earlier finite-probe diagnostics already tested this graph and direction rule, so they are retained in the cumulative ledger rather than repeated here.

The cumulative experiment ledger is now **1,920 actual BP optimizer updates**, **768 finite training probes**, **11 additional analytic full-head gradients outside those BP steps**, and **166 analytic JVPs**, including the previous failures and read-only diagnoses. Earlier trained parents and cached features are not free inputs. Failed-process timing gaps remain disclosed; the accumulated counts do not imply a complete measured research wall time.

The measurement is a bounded cached-head CPU experiment. It excludes full encoder replay, new Colab/Kaggle training, and live trader execution. Three seeds, reused actors, different retention outcomes, and unmatched full-process timing prevent an end-to-end equal-quality speedup claim.

For reproduction, set single-threaded BLAS and run `round4.py fit --inputs /path/to/parents --baselines /path/to/round3b/raw --output /tmp/round4`, then invoke `round4.py confirm --inputs /path/to/parents --output /tmp/round4` in a separate process. The fixed raw baseline hashes are in `ROUND4_PROTOCOL.json`. `RESULTS_V4.json` and `SELECTION_V4.json` are compact semantic copies; `RAW_MANIFEST_V4.json` preserves original byte identities for the large raw arrays and original serialized evidence.
