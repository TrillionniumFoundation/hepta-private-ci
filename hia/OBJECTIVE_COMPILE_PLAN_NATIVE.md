# Objective canonical compile plan

This slice moves the ordering and intrinsic-action plan in
`codex_hepta_objective::compiler::compile_with_published_conflict` to
`hia/objective_compile_plan.hepta` when the existing `hia-native` feature is
selected. The baseline is the actual commit
`63c4a1cfb1d61daec1148fe003751e87c4a91ca7`, tree
`da60658f59295809615bf4cb63e7f2f3aa141353`.

## Production call and responsibility

Authenticated callers reach the same compiler through
`admit_objective_v1` and `compile_admitted_objective_v1`; durable recovery uses
`compile_admitted_objective_for_replay_v1`. The existing Agentd Objective host
and Intelligence objective-run owner retain their authentication, journals,
publication and effect boundaries.

The HIA kernel computes all five stable permutations, forbidden-action
deduplication, the complete ordered action-overlap sequence, and the position
and disposition of the intrinsic `abstain` action. The native Rust path has no
sorting or overlap-search fallback. It verifies complete permutation membership,
adjacent ordering, stable ties, deduplication bits, exact predecessor/successor
membership witnesses, and the intrinsic-action decision before moving any
original object. Bounds, weights, confirmations, evidence and all other payload
fields stay in those original objects.

`validate_source` remains first and unchanged. It preserves every original error
and its order, including the complete incoming `usize` count domain and the
reserved 127-action limit when `abstain` is implicit. The existing scalar
feasibility call still precedes publishing an action-overlap conflict. The
canonical first overlap remains the ordinary minimal receipt; the complete old
overlap set remains available only when its recomputed digest equals the
already published conflict digest. Digest generation is unchanged.

## Transport and immutable reference

`objective_compile_plan.buffer_contract.json` defines the complete byte layout.
At all original maxima, the request is 150,216 bytes and the reply is 8,832
bytes; workspace is empty. Both stay within the unchanged 1 MiB per-buffer
limit. Every ID keeps its complete 128-byte domain. Invalid input and short
output return without any buffer write.

`tests/fixtures/objective_compile_plan/manifest.json` binds the original commit,
tree, 59 complete source/type/test files and seven exact compiler sections to
their real Git objects, raw byte lengths and SHA256 values. These historical
files are never refreshed to the new implementation. The raw ABI reference
executes the exact original sort, overlap and legal-action statements using a
key projection; its driver only frames keys and annotates original results for
the wire witnesses. The owner comparison separately includes the complete
original compiler with the real production types and compares whole ordinary
and replay outcomes. Original crate tests and existing durable replay tests
remain intact.

## Qualification boundary

Assembly/Core verification is separate from native execution. The locked
`dc7` build, both ABI symbols, malformed/short/guard/concurrent cases, original
default/native consumers, scoped `just fix` and `just fmt`, and current
manifest/Bazel/source admissions require their own actual execution receipts.
No old pass is transferred by this source change. No whole Objective owner,
whole product, deployment activation or release completion is asserted.
