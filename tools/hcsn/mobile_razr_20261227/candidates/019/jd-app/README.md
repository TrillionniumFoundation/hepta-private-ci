# JD019 isolated App delta

This overlay is qualified against the exact frozen018 Java archive. It changes only the `GeneralAppHcsnJdQuery` class family. It is not an APK, a signed release, a phone test, a model edit, or a completed shopping claim.

## Observed failure and scope

The original JD018 task first performed a permitted dismissal of a login overlay on its owned virtual display. That effect was verified and its numeric state committed. Before the subsequent `OPEN_SEARCH` proposal could claim or dispatch input, the current search node's right bound changed from 354 to 441 while its recommendation text also changed. The original continuity guard correctly rejected the proposal. The original task remains unsuccessful; closing login is not searching.

The complete failed preparation took 7,206 ms. The old preparation window had at most 8,794 ms remaining. Repeating both a full read and a full preparation at that measured duration would need at least 14,412 ms. This delta does not renew that old window.

## New transition

Only an exact typed target-state stale failure, with the original proposal never claimed, stamped, returned, or committed, can enter this transition. The only permitted prior input is zero input or one actually committed and verified `DISMISS_AUTHENTICATION` effect. Its live observation object, singleton consumed attempt, numeric state, thread, original task, owner, resource and unchanged dispatch gate must still match.

The old pending selection is irreversibly cleared before the original unclaimed boundary is consumed once. The old proposal and its deadline remain retained as evidence. The code then performs one new complete observation, one new model round with a distinct UUID, and the original dispatch admission for that new proposal. It keeps the original 1,500 ms selection admission, 16,000 ms preparation cap, task/lease caps, 40-round budget, complete current-target proof, and final-input continuity checks. It does not reset counters, replace a gate, extend a lease, reconstruct a live object from JSON, repeat an input, or allow another retirement.

The original NODE/FRAME recovery implementation is bytecode-equivalent. The observation, policy, origin, action parser and session guard class families remain byte-for-byte frozen018.

## Consumer must be merged with the App

The matching independently qualified consumer has SHA-256 `265cddcf5998a7e046226e6f613476081a859a164058deced2aa9593467a17a4`. Its local freeze has SHA-256 `09ab91f2c695582941415212411a4f8294852005174b3d3b2db718e6ba4a9266`. Do not use the frozen C18 consumer for the new branch. The new event sequence is:

1. `unclaimed_home_proposal_retired_for_new_round`: old source, failed prepared read, numeric proposal and retained deadline; precise zero-input retired-proposal facts and actual cumulative prefix counters.
2. `fresh_home_new_round_read`: one genuinely complete new observation under the same original task, with readiness and unchanged numeric state.
3. `new_home_round_proposal_selected`: distinct model UUID and proposal hash, new observation, original round count and selection deadline.
4. `new_home_round_dispatch_admitted`: actual admission start and deadline for the new proposal, joined to the retirement, source and numeric proposal.

A partial chain cannot be called a completed query. The consumer keeps original complete input proof and final search-result requirements. No login credentials or other authentication inputs are added.

## Qualification and limits

`qualification-r2/RESULT.json` is the authoritative actual-JAR result: 129 inherited Java checks, 108 new Java checks, 14 frozen018 baseline/counterexample checks, and 519 bytecode/boundary checks. The latter include the original authentication boundary plus six in-memory corrupted-finally negative controls. The actual class family preserves 61 original method bodies, 25 non-private methods, 37 non-private fields and all nine original synthetic method bodies. A separate comparison preserves 106 original guard classes.

The Java tests use explicit HOST object/clock/callback fixtures and SHA-pinned original phone observations. They exercise actual application methods, original dispatch gates and admission logic. They do not execute a full Run, the full capture pipeline, model inference or a phone action. New real phone success remains unverified.

`qualification-r1` is retained as an unsuccessful static-check run. Its Java checks passed, but the first checker incorrectly expected one bytecode `close` call for a Java `finally`. The actual compiler emits separate normal and exceptional copies. `bytecode-audit-r1` retains the actual disassembly; the revised checker verifies both copies, the same receiver/keep flag, exception coverage and original throwable, and rejects six deliberately corrupted in-memory methods. Production source and archive did not change for that checker correction.

## Final combined archive gate

Run the pinned `qualify_final_jar_r2.py` against the final combined archive and its actual SHA-256. Use a new output child of this overlay directory. It compares the qualified JD family to `build-r1/classes`, runs actual-class tests and strict bytecode checks, and rejects unexpected changes to protected guard families. It does not rebuild or modify the production archive.

Preserve frozen018/C18, the original failed phone receipts, the original r1 static-check failure, the r2 qualification, the pinned source/tests/tools, and canonical013 toolchain/runtime dependencies. No historical record is rewritten.
