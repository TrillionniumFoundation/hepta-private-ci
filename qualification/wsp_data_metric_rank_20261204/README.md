# Data-metric rank compilation: actual 720-candidate qualification

## Finding

The data-metric compiler solves the declared fixed-feature rank-constrained quadratic objective, while truncating the unconstrained update in ordinary weight distance generally does not. On the 36 existing native representations, all 288 comparisons below rank 11 improve that training objective; the 72 rank-11 pairs agree within numerical tolerance. This is an application and qualification of classical reduced-rank ridge regression, not a new learning algorithm.

The largest average classification differences occur when replacing a head with a low-rank head. At rank four the data-metric replacement reaches 45.469697% test accuracy versus 35.095960% for ordinary weight truncation. Both remain below the original heads' average 62.626263%. For actual additive edits of the original parameters, differences are small and mixed: at rank one the data-metric edit is worse by 15 aggregate correct predictions, despite its better training objective. Objective optimality does not certify better classification or trading utility.

## Frozen experimental contract

The inputs are all 36 native representations (12 encoder arms, three seeds) from the existing MHEALTH qualification. Each uses 1,845 fit, 275 validation and 550 test examples. The test set was historically inspected; no new blind evaluation is claimed. Its rows are disjoint from fit and validation, as checked against actual row IDs.

Each representation reuses its previously validation-selected ridge lambda. There is no new lambda, rank, method or representation selection. The fixed ranks are 1, 2, 4, 8 and 11. The two objectives are a replacement head with a zero-centered coefficient penalty and an additive edit with a penalty on the change from the original archived head. Both leave the encoder fixed and fit an unpenalized intercept.

Every one of the 720 actual candidate arrays and the 108 references was sealed before this experiment opened test arrays. The later evaluator reloads those sealed bytes. The same fit information, penalty, rank and intercept convention are used in each data-metric / ordinary-SVD pair. The actual low-rank factors reconstruct the corresponding parameter changes; a small singular-value tail is checked after serialization.

`PLAN.json` SHA-256: `b19c3c0bb0c506b0e715ffcda46460a49fd6146100ef98771f4b53034ab3cdb2`.
Candidate seal: `69b061ea6d6e4c87e2e203724dd8e193f3385853fff1cba0775a707ccb2246f2`.

## All fixed comparisons

The accuracies below are means across 36 representations, not independent experimental replications. Win/tie/loss counts compare the two compilers' correct counts within each representation. Net correct counts repeatedly evaluate the same 550 examples across representations and must not be treated as independent samples for a significance test.

| Objective family | Rank | Data metric accuracy | Weight SVD accuracy | Wins / ties / losses | Net correct difference |
|---|---:|---:|---:|---:|---:|
| replacement | 1 | 17.358586% | 15.646465% | 22 / 10 / 4 | +339 |
| replacement | 2 | 29.459596% | 22.914141% | 31 / 1 / 4 | +1296 |
| replacement | 4 | 45.469697% | 35.095960% | 30 / 0 / 6 | +2054 |
| replacement | 8 | 60.570707% | 53.202020% | 31 / 0 / 5 | +1459 |
| replacement | 11 | 63.090909% | 63.090909% | 0 / 36 / 0 | +0 |
| edit_original | 1 | 62.742424% | 62.818182% | 8 / 21 / 7 | -15 |
| edit_original | 2 | 62.863636% | 62.676768% | 6 / 24 / 6 | +37 |
| edit_original | 4 | 62.888889% | 62.777778% | 10 / 20 / 6 | +22 |
| edit_original | 8 | 63.101010% | 63.050505% | 6 / 24 / 6 | +10 |
| edit_original | 11 | 63.075758% | 63.075758% | 0 / 36 / 0 | +0 |

The full replacement and additive-edit references average 63.090909% and 63.075758%, respectively. All 828 models' training, validation and test accuracy, macro-F1, NLL and Brier metrics are in `ALL_MODELS.csv`. All 360 paired test tables and 276 three-seed group summaries are included. The archive also retains all 2,484 split-level confusion matrices and class-F1 vectors, all numerical diagnostics, all candidate/score array pins and every input-read pin.

## Derivation and numerical qualification

For centered features X and target residual R, the objective is

    ||X D - R||_F^2/(2n) + lambda ||D||_F^2/2, subject to rank(D)<=r.

Put A=X^T X/n+lambda I=L L^T and B=X^T R/n. The compiler is

    D_r = L^(-T) [L^(-1) B]_r.

Its excess objective over the unconstrained solution is half the sum of discarded squared singular values of L^(-1)B. `THEOREM.md` gives the proof, an exact two-dimensional counterexample in which ordinary SVD loses 48 objective units, the weighted-data extension, and the additional intercept constraint needed for exact output retention. The retention extension is a derivation, not an experimentally evaluated retention set in this run.

The producer independently compares the Cholesky/SVD route with the leading eigenspace of B^T A^(-1)B. The maximum completed-square and discarded-spectrum identity residual is 4.9961e-16; the maximum full normal-equation residual is 2.1511e-16. Reconstructed unconstrained replacement weights match the prior selected ridge arrays within 4.5588e-13, and their biases within 1.5211e-14. The materialized rank-tail residual is at most 2.5801e-16. These are floating numerical checks, not outward-rounded arithmetic certificates for every low-rank solution.

## Independent replay and preserved failure

A separate auditor imports neither the compiler nor its common helper. It rereads the pinned original arrays and uses independent sufficient-statistic reductions, direct solves and a 12-by-12 right-Gram eigensystem. It checks 720 candidate objectives, 72 unconstrained family solutions, all 828 models on all three splits, 360 paired tables and 276 group means. It binds all 36 original heads and all 36 prior selected ridge heads. There are zero class-count or prediction mismatches. Maximum score error is 6.2173e-15, objective error 8.3267e-16, and discarded-spectrum gap error 1.8874e-15.

The first audit stopped at a metadata preflight assertion before reading NPY arrays. It compared a complete pin dictionary to an intentionally smaller declared pin dictionary. Version two verifies the declared fields plus byte counts explicitly. It changes no candidate, numerical tolerance or outcome criterion. Both source versions, plans, terminal receipts and the original failure are retained. The corrected replay completed in 3.210523 seconds; its result SHA-256 is `ea03c70b1bbd9d236f58cc739e5bf89af7d835e723902e172e0cb8b9c82b0d06`.

## Measured resources and provenance

The fit job `1a240619398-e37d-8b5d` completed successfully and durably in 0.894914 seconds through final receipt creation. The actual data-metric linear algebra totals 0.031867 seconds, ordinary SVD 0.004024 seconds, shared factorization 0.014523 seconds, independent eigensystem 0.006839 seconds, and metric calculations 0.270184 seconds. These are measured within the producer, not a universal speed benchmark.

The test job `1a240638572-e37d-8b81` completed successfully and durably in 0.556071 seconds through final receipt creation. It performs 828 affine head applications. The independent replay job is `1a2406e948d-e37d-8c65`; the failed preflight job is `1a2406d0e51-e37d-8c46`.

ROG was used with one CPU, 2 GiB, nice 19 and one BLAS thread. The actual runtime recorded Python 3.14.4 and NumPy 2.5.2. There are zero encoder calls, backward passes, iterative gradient updates or cloud GPU allocations in this experiment. Reading retained features and computing candidate/evaluation matrices still cost time. The initial encoder training, feature extraction, previous lambda selection and AI reasoning costs are not included in these timings and are not claimed to be free.

The frozen full fit result is 7,018,458 bytes, SHA-256 `7d6cb1605a336770ded3fd41b908ec17b9436144f7aff6edce9da46f3689b941`. The full test result is 10,345,818 bytes, SHA-256 `c19a02816672724d7e80f89b1e75b27c09bf69a38cc101b478256e4478bbfca6`. Their locations, the candidate and score archives, and all input hashes are retained in the projection. `complete_projection.zip` is 359,082 bytes, SHA-256 `ef0f6c3ad75689695b9a9bf2d3a29d4449e3abe44fdc076374998c3909ec244c`; the exporter opens no model arrays and makes no model or optimizer calls.

## Scope for Hepta Neuron and pocket4

This qualification closes the objective-mismatch question for fixed-feature rank-constrained quadratic compilation. It provides a concrete operator suitable for a proposal stage in a native WSP subsystem, with an independently recomputable objective gap. It does not close state sufficiency, dynamic Bellman targets, reset-law consistency, generalization, or global NDU value certification.

The pocket4 adapter applies low-rank changes upstream of GELU and a shared scalar output. The linear fixed-feature proof does not apply to that nonlinear adapter. No pocket4 parameter, active service, order authority or trading state is changed by this work. No NDU, market-profit, full-network global optimum, new blind-test or production-admission claim is made.

The complete primal-dual certification of the converged CE comparison is a separate follow-up. This archive does not substitute small gradients for that certificate.

## Primary references

- FWSP v3, 2 December 2026, Table 3 and Appendix A: https://arxiv.org/html/2611.34612v3. Its optional ordinary-SVD truncation is explicitly post-hoc; this comparison addresses that mathematical limitation, not a claimed error in the paper.
- Mukherjee and Zhu, *Reduced Rank Ridge Regression and Its Kernel Extensions* (2011): https://doi.org/10.1002/sam.10138 and https://hdl.handle.net/2027.42/88011.
- Input qualification and converged CE baseline: https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8002.
