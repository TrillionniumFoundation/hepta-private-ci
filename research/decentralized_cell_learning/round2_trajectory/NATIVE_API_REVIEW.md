# Static review: exact patch and reusable router group

## Verdict and scope

**No blocking numerical, ownership, geometry, or binding defect was found in the reviewed bytes.** The exact-patch typed path constructs the required geometry internally. The reusable router group owns immutable policies and preserves complete-router equality across calls.

This was independent read-only source/test inspection. No Cargo command, compilation, native execution, network access, Git/index operation, source edit, or frozen-record change was performed. Tests were read, not executed by this reviewer. At assignment, the parent reported Circuit qualification as 118/118 passed and exact-patch qualification as pending. Subsequent gate receipts with matching source identities determine execution status; this note does not replace or advance those gates.

## Important contract boundaries

| Boundary | Finding |
| --- | --- |
| Typed patch versus exported head | `expand_features` and the typed evaluation methods enforce geometry. `candidate()` and `lifted_parent()` also expose ordinary `CellHeadV1` references. Their generic evaluator can consume a separately constructed batch, outside the typed geometry guarantee. An exported affine head alone is not a gate-geometry certificate. The documentation's “through this API” qualification is appropriate. |
| Original request/roster binding | The patch feature `binding_digest()` includes compiler, original request/input/features/roster, and expanded features. Native action digests alone omit request ID and the original roster. Record the feature binding alongside outputs as documented. The evaluator consumes the supplied immutable feature object; it does not independently authorize a current request or reject replay. |
| Semantic declarations | Source schema, gate definition, ordered actions, and `Action(id)` are declarations. The source batch has no independently verified schema assertion against which to check the supplied schema pin. Nonzero pins and typed geometry do not establish matching correctness, provenance, permission, or calibrated confidence. |
| Group identity | Selected dispatch binds the policy value and batch, not a unique group-instance token or list position. Identical policy copies are deliberately allowed. A different policy is rejected; an identical policy value retains the existing contract. |
| External obligations | Neither API authorizes effects, topology/epoch adoption, source withdrawal, or rewards. The group still needs per-batch router evaluation, roster hashing, decision construction, and selected-child work; no latency improvement follows from static inspection. |

These are qualifications of the stated API contracts, not implementation defects or requests to weaken their boundaries.

## Exact patch review

The compiler owns immutable source/lifted/candidate heads. The derived feature type privately owns both batches and exposes no raw expanded-batch constructor or deserializer. Compilation checks semantic pins, complete unique action IDs, width/parameter limits, and checked generation advancement. Derived schema/encoder identities bind the declared feature epoch and action order; compiler identity additionally binds the complete source and compiled heads.

Expansion validates original encoder, generation, target-cell membership, and width. `Preserve` creates zero gate/target/copied coordinates. `Action(id)` copies the exact original integer features, sets exactly one Q24 target coordinate, and sets the Q24 gate. Unknown actions fail. The derived roster becomes the compiled cell, with membership index `[0]`; original request/input identity remains in the batch, and the original roster remains in the separate feature binding. Parent/candidate share the immutable expanded slice and have the intended old/next generations.

With Q24 scale $Q$, the candidate accumulator is

\[
QB+\sum_jF_jW_j-\sum_jgF_jW_j+QH-gQB.
\]

For $g=0$ it equals the old accumulator; for $g=1$ it is exactly $QH$. Value/uncertainty rows have zero target. The unchanged native evaluator divides once, toward zero, after all accumulation, so cancellation precedes output-range validation. Preserve retains original numerical scores, abstention, and range failures. Active evaluation can succeed despite an old output-range failure and deliberately yields zero uncertainty and no abstention.

For accepted expanded width $D\leq4096$, feature/weight/bias bounds give every partial accumulator magnitude at most $(8+64D)Q^2<2^{67}$, safely inside i128. Coefficient/bias negations cannot encounter i64 minimum. Already bounded original-head dimensions make shape arithmetic safe before allocation; both constructed heads pass the existing native constructor.

The six new tests cover 128 distinct input vectors, preserve and all three active actions, explicit one-hot/zero expectations, original-head immutability, generation/epoch differences, maximal admitted widths with action widths 1/3/16, maximal feature/weight magnitudes, active success despite old range failure, oversized rejection, changed compiler inputs, cross-compiler feature rejection, request/input/roster bindings, bad source bindings, unknown actions, invalid axes/pins, and generation exhaustion. These are meaningful native integration cases when executed; the algebra supplies the all-admitted-input statement. The fixture encoder returns supplied features, so the tests do not demonstrate learned encoder inference or semantic gate accuracy.

## Reusable router-group review

Construction consumes 1–32 policies, compares complete router values, and stores a private owned boxed slice. Router equality includes metadata, geometry, coefficients, bias, and threshold. Separately allocated equal routers are accepted. Immutable methods/accessors and the absence of default/deserialization construction preserve the invariant after caller clones are replaced or dropped.

The one-shot and reusable methods call the same private helper; its only callers establish a nonempty equal-router group. It evaluates the native router once on the current batch, computes the current roster digest once, and builds every original policy decision in order. No output is cached across calls. Schema, candidate, edge, margin, and abstention behavior remain in the existing decision builder. Native score differences used for margins are at most $16Q$, safely within i64.

Indexed dispatch bounds-checks its index and delegates to existing policy/request/input/feature/ordered-roster/encoder/generation checks. At most the selected child runs; abstention returns none, native selected-child errors propagate, and the child evaluator still checks its membership. The group does not journal or authorize that dispatch.

The eight new tests cover repeatability; per-policy margins/abstention; owned-clone independence; bounds 0/1/32/33; separately allocated equal routers; a changed last member; wrong index/policy/request/features/roster; repeated native binding failures; poisoned selected/unselected children; and concurrent reuse on two different batches. Output `Arc` identity checks establish sharing. New group tests compare against the one-shot helper; existing `cell_circuit_shared_router.rs` independently compares complete one-shot decisions and selected outputs against individual `evaluate_route` calls, checks order reversal, and asserts expected tie/abstention edges. Existing route tests also assert explicit selected IDs/logits. This combined coverage avoids treating shared-helper comparison alone as an independent numerical oracle. It does not establish performance or distributed scheduling results.

## Shared-encoder diff

Direct archive comparison against `round2_circuit/build_attempt_01/SOURCE_SNAPSHOT.tar.gz`, member `codex-rs/hepta-neuron/src/shared_encoder.rs`, shows only the three-line `head_exact_patch` child-module declaration. The prior member SHA256 is `95695915cc1c71ae9523d8f521e5ad40aeff450846d1d98d55b314295ab7e886`. No batch-field visibility, public raw constructor, request/output validation, or membership logic was changed. The private child has the access needed for the deterministic transform without widening callers' batch access. This comparison used no Git/index operation.

## Exact reviewed identities

Paths are repository-relative. Later source changes require review of the difference; these identities are not compilation or execution receipts.

| File | SHA256 |
| --- | --- |
| `codex-rs/hepta-neuron/src/head_exact_patch.rs` | `a8ccfad623d6693410e7cf660f7b7c178e0dc8c3b196e0dc07621760b505dcf7` |
| `codex-rs/hepta-neuron/tests/head_exact_patch_tests.rs` | `02ebadd623f38ba143f7154135f295d3dd0c367f0d5e1bbc41ac2ede7f93c99c` |
| `codex-rs/hepta-neuron/src/shared_encoder.rs` | `93acffb2c1b7c9968efa096945980026b357de9b5e8f92bee0d8d87d1fb5d653` |
| `codex-rs/hepta-neuron/src/cell_head.rs` | `1c1f81c3dcf8e9839b1f45223272304816dc4e3625e46e68ba491f01f959a4e7` |
| `codex-rs/hepta-neuron/HEAD_EXACT_PATCH.md` | `78e8fbe800927e41b42ea78e3aedeebdcd6d28bba6f06632b4a438ce24dcb3b6` |
| `codex-rs/hepta-intelligence/src/cell_circuit_route.rs` | `02ecc5a1f06d437fc71fc3eba527d52f53443ba031d0ae72bdfeb43bb2ae9949` |
| `codex-rs/hepta-intelligence/tests/cell_circuit_router_group.rs` | `5e230e531cb6acd0eae824e7034aa122407c82bd0fbc9327fdeaa11d9f49453e` |
| `codex-rs/hepta-intelligence/tests/cell_circuit_shared_router.rs` | `24c39c1dd46f2c6e51a0275eb4b847e521607cd0af59ac0be3929141524f79e6` |
| `codex-rs/hepta-intelligence/tests/cell_circuit_route.rs` | `719b817ff06b58b85bdfd5d975787e08ef52819ccd4c91f046331a7fd018eff0` |
| `codex-rs/hepta-intelligence/REUSABLE_ROUTER_GROUP.md` | `b24e459ef8bba415d3e390c7fd84e3ec3ac53b866a41212fbb60691a3ac0a58b` |
| `codex-rs/hepta-neuron/src/lib.rs` | `20c9b6f29e78eb5ebfa051976db2dd86132536bf4c6353301f3acc7ad9651151` |
| `codex-rs/hepta-intelligence/src/lib.rs` | `94d24977ef39154dd79f00ba377b246984f81105a30133641e9a230def515fd3` |
