# JD 024: missing accessibility child remains unresolved

The fresh JD 024 task accepted one authentication-dialog dismissal input, then failed with `GENERAL_APP_CHILD_UNAVAILABLE`. It did not enter or submit a search query. It performed two GPU forwards and committed no verified input effect. Neither the dialog dismissal nor authentication absence is counted as verified.

The subsequent read attempted a complete graph 32 times. Thirty-one attempts reported the same missing child, and no attempt returned a complete graph. The parent was a visible `androidx.viewpager.widget.LoopViewPager` with resource ID `com.jingdong.app.mall:id/i2`; it reported one child, but `getChild(0)` returned null. A single owned-subtree accessibility cache invalidation did not resolve the subsequent zero-prefetch reads. The observation remained unknown and its pending model state remained uncommitted.

## Existing independent read-only candidate

The already-existing `jd021-scoped-ax-candidate-r1/source-r3` candidate was read in full from the local source copy during this checkpoint. It records every missing child slot as explicit unknown. It can describe an actually resolved local subtree and its actual ancestor path, but cannot establish global uniqueness, global absence, authentication absence, an input effect, or task completion.

`GeneralAppJdScopedObservation` captures immutable live Run, resource, selected-target, authorization, intent, runtime, and dispatch-gate references. It obtains two real original WindowOwnership objects around fresh window reads. Those objects retain their original expiry and real identity. The caller supplies the original bounded deadline. The reader has no input, claim, dispatch, state-commit, or proof-extension API.

`TargetFacts.requireCurrent()` rereads live accessibility handles under the original proofs and compares both the actual ancestor chain and closed subtree. A closed subtree is unavailable if a missing child intersects its path or descendants. Unknown siblings remain present in the broader observation; they are not converted into absent or invisible nodes.

The output explicitly states `complete=false`, `complete_tree_asserted=false`, `input_authority=false`, `legacy_dispatch_compatible=false`, `global_absence_proved=false`, `authentication_absent_proved=false`, `effect_verified=false`, and `goal_verified=false`. The original complete-graph dispatcher must continue to reject this diagnostic object.

## Current boundary

Prior HOST qualification reported 312 assertions and 39 rejecting cases for this read-only candidate. It was not integrated into 025 and has no Android-device qualification. HOST fixtures do not prove that Android will supply the missing JD child or a stable closed subtree in the actual failed page.

A later read-only diagnostic might establish whether the live app exposes a useful closed subtree, but that would still not authorize an input or prove global authentication absence. A working typed workflow would require explicit semantics for unknown regions, independent task/window authority, a newly reviewed proposal, the original one-use input claim, and independently verified effects. No such new production path has been implemented or accepted in this checkpoint.

Local copies read in full:

- `GeneralAppJdScopedObservation.java`: 17916 bytes, SHA256 `889abbeb07807d2f885960c85dd96895fd183dc46dd87c63110371bf0517de47`.
- `GeneralAppJdScopedAxTree.java`: 10552 bytes, SHA256 `68a6f2dd4ac2cd79ce889756d6b687f61f298b2c6d2ce569635cef4bf4ad9826`.

The actual failed capture is retained privately as `jd024-capture-a1.stdout.json`, 505853 bytes, SHA256 `83800bd3b5b6e6f37294bdf8518ace100f8e3d8b5982525691597718f6319b68`. No raw private app content is included here.
