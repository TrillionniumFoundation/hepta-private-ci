# F18-02 v2 validation gate

This is a static source proposal, preserving the frozen v1 package. No Rust/project execution occurred in the preparing agent.

## Composition

Use PATCH_AFTER_F18_01.diff on the exact four-file source state recorded in SOURCE_IDENTITIES.json. The published F18-01 commit 1f8ea27f6ffeb9be602c4a089c677d98746add14 was independently fetched in full for all existing relevant files and matched.

PATCH_AFTER_V1.diff is an alternative only for an exact complete F18-02 v1 preimage. Never apply both patch routes. Both routes were replayed forward and backward as text to the identical final postimages. These are metadata checks, not compiler results.

## Behavior to verify

1. Pre-writer authority/preflight/intent-construction errors preserve original typed rejection and state.
2. A Prepared writer error before or after publication returns SignedMutationIndeterminate, advances one control revision, installs live RecoveryRequired, and does not invoke any lifecycle mutation.
3. A correctly signed new grant using the updated revision is still rejected by the unresolved-intent gate before its writer runs.
4. Best-effort recovery failure never removes the live gate or erases existing durable evidence.
5. A normal cold recovery with a new durable Prepared/RecoveryRequired witness retains recovery, including after a prior completed signed Upgrade.
6. All 8 original Queued writer combinations and the post-admission revalidation case retain their v1 behavior.
7. The unchanged daemon production mapping emits operation_indeterminate for SignedMutationIndeterminate even though its caller passes mutation_started=false.
8. F18-01's actual normal signed Upgrade/Rollback and six preflight rejection fixtures remain active.

The new test file has 19 main authored cases across four test functions, 8 embedded fresh-authority retries, and 6 embedded normal cold reopen checks. None has been run by this child. The writer fixtures exercise ordinary result contracts and normal writes, not OS crash durability.

## ROOT gate

In codex-rs, after reviewing exact source and applying the intended route:

```sh
just fmt
just test -p codex-hepta-supervisor
```

Retain the existing argument-comment, platform, and production-authority CI coverage. No new dependency, protocol field, schema, migration, binary asset, or Bazel data input is added. No all-features or full-workspace expansion is requested.

Formatter-adjusted postimages need their own recorded identity. Do not claim their bytes equal this unformatted static candidate. Use the actual normal terminal results for compile/test claims.

## Limits

A known live RecoveryRequired gate does not prove durable recovery was stored. If both writes fail before publication, there is no new durable witness; the new test explicitly does not assert cold-gate survival for those two cases.

The older unrelated terminal release journal can prevent the existing exact-intent Abort ceremony. That recovery availability limitation remains a separate finding, not an acceptance criterion silently weakened by this patch.

Local executor availability is recorded separately. Git full-fetch equality proves stored bytes, not local file existence, formatter success, or any Rust semantic result.
