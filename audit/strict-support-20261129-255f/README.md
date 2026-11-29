# Strict encoded-propensity support and literal historical recovery

The old public support gates could accept observations whose exact encoded probability-ratio ESS was below the declared threshold, or whose exact cumulative ratio exceeded its cap. This change adds conservative certification while retaining the original quantized point estimates. It also isolates the changed admission contract from old successful receipts.

## Exact source and reviewable stages

Base commit: `91c5b9ca0b0612d90858f276471ef1f0e0f90988`, tree `ef4aec3e7945efe2ac0b58f4e8d963d00e01cda4`.

| Stage | Commit | Tree | Actual text changes |
| --- | --- | --- | ---: |
| Core and current profile | `d422d739b63e72b277e27ea4a34652e895e6348a` | `b3cae9ea1d1b70b1d0d043b49eb125eb4a1fa531` | +425/-66 = 491 |
| Public/private regression coverage | `d835ade8f8f39119c1eb50c2af4917ae36bf2923` | `9f30805fae4b977da6aa4633873d31eb29c89dd7` | +420/-0 = 420 |
| Literal old-v2 fixtures | `f03abcc686e5efef44fb06a8b725792d215b543a` | `6ea1dbe2c9418a5b15a2b1ac9bbf5e69f9e63942` | +260/-1 = 261 |
| Historical/current owner tests | `4652aa8f8c51fe6cfb5ae9cc9b54db7646c2117e` | `8f3d4cfdfca63cbd14a0fd87cf3908eb8201d783` | +370/-0 = 370 |

Stage 3 additionally contains 18 literal binary files totaling 14,771 bytes. It is mechanical fixture preparation; its helper is connected and compiled only in Stage 4. Every stage is below 500 changed text lines. The final patch has 37 files, +1475/-67 text lines and 18 binaries; patch SHA256 `73243798aad430bf8a4402d8434d51ffa2bb25e35d5a6210d29260bcefed7780`. No dependency or lock change is present.

Stage 1 atomically changes the actual point/sequential gates and all corresponding current Product profile identities. No intermediate published stage labels old support behavior as current strict support. The point evidence domain is v3, sequential outer domain v2, temporal seal v3 and qualification seal v4. The input/trajectory encoding and historical literal domains remain unchanged.

## Mathematical contract

For supplied encoded probabilities, write S=2^32, C=2^80 and w_t=product(e_j/b_j). The private interval starts at [C,C] and advances with `floor(L*e/b)` and `ceil(U*e/b)`. Nonnegative monotonicity proves L/C <= w <= U/C. Every prefix must be certified under the declared cap. A straddling interval is unresolved rather than proof of excess.

With A=sum(L_i), B=sum(U_i^2), exact nonnegative-ratio ESS is at least A^2/B. The gate compares S*A^2 with minimum_raw*B using fixed checked u256 operations. Existing limits imply per-step numerators below 2^118, A below 2^106, B below 2^192, and comparison products below 2^244 and 2^255. Exact positivity and one-step equality shortcuts use original fields, not rounded intervals.

The original Q32 admission guards and point arithmetic still apply. New admission is their intersection with the additional certificate. The diagnostic ESS remains the old rounded-weight quantity. An unresolved ESS threshold uses the existing insufficient-support error; it is not always a proof of genuine insufficiency. Exact legal boundaries may be conservatively rejected. A public WeightLimit can also come from the retained old quantized cap.

This certifies ratios of the supplied probability fields. It does not authenticate their assignment law, sample independence, causal interpretation, unquantized point accuracy, or useful work. Sequential still does not provide confidence intervals. The mathematical proof packets explicitly document these limits.

## Actual old failures and old successful history

The selected pairs `(b_raw,e_raw)=(2863311530,1),(3435973837,2)` both rounded to old weight raw 2. The old diagnostic ESS is 2, but the exact ratio ESS is `83953181896914028609/44600127879872266169`, approximately 1.88235. Two hundred copies of each kind have old ESS 400 versus exact ratio ESS about 376.47. Full complementary action distributions obey the original cap.

On unchanged old production, the six public regressions actually ran with **1 passed / 5 failed / 0 skipped**. The five failures were old successes where rejection was required: point, cluster wrapper, sequential support, System floor 400, and cumulative cap. The equal nonbinary-ratio control passed. Command duration 13.308019339 s; test time .082 s; log SHA256 `82b8000b428edb9a2f03e91f3fd53fa6de958f6955816f375880f18b131fece6`.

Two earlier setup attempts are also retained: the wrong test target and compile-time disk exhaustion. Neither ran behavior tests. They are not counted as numerical failures.

Before modifying production, a test-only capture hook invoked the original public E2/E3/E4 owners and produced 45 files totaling 80,569 bytes. It retained complete E2 history, complete E3/E4 history, and an E3 failed computation without a result. The one selected capture test passed; 249 other tests were filtered out. Command duration 9.288097478 s; log SHA256 `8722e528199f863351b81b2e9df35712a020c480716a8a5555671f52b67db5b6`. The original capture archive is 21,316 bytes, SHA256 `cd5f27067875459b2967043320d40a2c74110516ed9a24352cee8e4c81abf56b`.

These are actual original owner outputs for authored observations and explicitly in-process TEST authority. They are not real users, production authority, or proof of an Eligible decision. No old seal was synthesized. All 18 published fixture bytes and all 45 captured files were independently checked.

## Actual final qualification

| Original command | Actual result | Command seconds |
| --- | --- | ---: |
| `just test -p codex-hepta-intelligence-eval` | 258 passed, 0 failed/skipped; test runtime 1.328 s | 14.300431681 |
| `just fix -p codex-hepta-intelligence-eval` | Exit 0; all 145 files unchanged | 12.027538039 |
| `just fmt` | Exit 0; all 145 files unchanged | 0.751532759 |

Behavior log SHA256: `bbf0ebc50751b96c597bae9969cd0e45baa1da3722879ebfdeafe09c3100fbef`.
Fix log SHA256: `71f7f82d4aecbb291a33c424b29cac69dfb383d21ba76390d5639d70a9635b98`.

The test, fix and final format before/after manifests are exactly equal across all 145 source and fixture files. No behavior tests were rerun after final fix/format. The original large timing-enum warning, existing/new fixture domain-reference warnings, and the new sequential range-loop warning remain disclosed and unsuppressed.

Each of the four exact stages separately passed `just fmt` and `cargo check -p codex-hepta-intelligence-eval --tests`, with unchanged stage bytes. Type-check times were 8.729756624, 4.176906750, 4.378382610 and 4.227355307 s. These are not intermediate runtime passes: the 258-test result belongs only to the final tree.

The independent stage reviewer reconstructed all four Git trees, verified the 37 final files, all 145 tested files, all eight stage logs, and the original capture bytes. The final source resolution maps 37 changed paths to included files and 108 unchanged paths to verified immutable base blobs.

## Historical versus current use inside this package

Original v1 and v2 jobs have separate explicitly named read-only recovery methods. Normal recovery selects strict v3. E2/E3 start and recompute compare the current job before provider/computation effects. Historical E3 read requires the original receipt profile to match the explicitly recovered job, together with the existing raw ACK and source/authority checks.

Current qualification, public `revalidate_product_qualification_v1`, and E4 create/publish/current-use enforce strict v3. Historical read does not recompute, re-sign or upgrade old records. A fresh strict-v3 attempt on the old bad-support observations fails specifically with insufficient support while preserving its real consumed holdout and failed attempt.

Two old H128 range fixtures only obeyed the former quantized cap. Their full inputs remain, and the new-profile expectations explicitly reject their exact-ratio cap excess. The original width-stage successes and 243-test evidence stay preserved; the H7/H6, zero-prefix and private wide-arithmetic coverage remain.

## Known package-external boundary

Subsequent read-only review found `hepta-intelligence/src/evaluated_shadow.rs::run_evaluated_shadow_v1` still checks qualification `validate_integrity()` instead of passing the full original evidence through current revalidation. Its sole non-test wrapper authenticates intuition, not the Product qualification. The public library path can invoke proposal ports and append a Decision; no ordinary deployed caller or actual dispatch/activation was found.

This is a separate current-use integration gap, not covered or repaired by these four pure-eval changes. A hypothetical integrity-valid Eligible old qualification must also satisfy real current candidate/generator signatures, dataset/trust and other existing checks; this audit did not run that host path or demonstrate an exploit. The present old-v2 capture is Ineligible and is not claimed as a successful bypass fixture. The current single-snapshot shadow contract also does not admit an Eligible SystemLongitudinal receipt that requires at least three snapshots.

Historical integrity semantics must remain intact. A complete consumer repair needs the original evaluation bundle, metric roles and signed evaluation evidence plus the correct scope/time policy, not merely a fresh signature over old receipt hashes. No paused host, PFT, C/raw or Chain execution/publication was performed here.

## Remaining claims deliberately not made

There is no whole-repository CI success claim, deployed production admission claim, global family/optional-stopping budget, actual assignment owner, independent user efficacy, foundation-model scaling result, Chain payment proof or BP replacement. Further registered-family work is a separate source version and must preserve this evidence.

## Companion version-design evidence

The literal-profile author handoff, original capture and mechanical source checks are also retained as the separate `eval-support-version-proofpack-255f.tar.gz` companion, 112,487 bytes, SHA256 `3302aa57ef818a61513bb905bb30300718e29d931f6e9be4af6408164222c80c`. It is separate so each repository artifact stays below 500 KiB. The main archive independently includes the actual old-v2 capture, full final source and all original root gates.
