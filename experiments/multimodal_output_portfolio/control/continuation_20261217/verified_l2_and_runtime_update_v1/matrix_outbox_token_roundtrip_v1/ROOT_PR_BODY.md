## Problem

An edit waiting for its unsent logical root could occupy the outbox claim window. The SDK claims one item at a time, so this could prevent a later independent due message from being selected. Separately, a valid V2 opaque sync token containing printable spaces could be persisted and then rejected by the ordinary checkpoint reader during warm or cold recovery.

## Changes

- Exclude exactly the existing Waiting dependency state before ordering and limiting outbox claims, using the same stable transaction and logical-root relationship as the existing helper.
- Reuse the existing V2 printable-ASCII token predicate for the ordinary checkpoint reader and legacy writer, preserving token bytes and the existing revision, generation and exact-CAS checks.
- Add four public-API regressions covering independent message progress, retrying and failed roots, V2/legacy cold-recovery round trips, and token bounds and checkpoint fencing.

## Validation

Applied to main `dd25ea192c1be82044066706d38d894f74865ee6` in an isolated checkout. The exact formatted files published here were independently reviewed and retained their identities after the gates.

- `just fmt`
- `just fix -p codex-hepta-matrix-store`
- `just clippy -p codex-hepta-matrix-store --all-targets`
- `just test -p codex-hepta-matrix-store --test-threads 4`: 62/62 passed, 0 skipped, 1 slow; 59.074 seconds.
- `just test -p codex-hepta-matrix-sdk --test final_poll_regressions --test-threads 4`: 11/11 passed, 0 skipped; 6.451 seconds.

The original test profiles, deadlines and retry settings were retained. The slow test was the existing `ten_thousand_deltas_are_bounded_and_final_is_exact`; all four new regressions passed. Complete stdout (1,972 bytes) and stderr (87,077 bytes) were received from original job `1a295c4f3cb-d253-1213`, exit 0. GitHub CI is tracked separately.

Independent static review: Git blob `b61cc4418a032ea239871b7f2d7724a45d1604a6`.
