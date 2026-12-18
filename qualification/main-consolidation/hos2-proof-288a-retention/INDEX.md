# HOS2 proof-immutability branch integration

Original tip: [288a96c42aa4f5b46266dcdbc77c663a0fcb909c](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/288a96c42aa4f5b46266dcdbc77c663a0fcb909c).
The five original commits are retained through the real ordinary merge parent.

The original insert-immutability guard is applied unchanged at migration 0024.
Migration 0017 already belongs to the current destination-terminal schema;
migrations 0001 through 0023 retain their exact bytes. Current schema-object,
migration-ledger and HOS2 owner controls include the new guard and preserve all
existing current checks and Windows storage identity behavior.

The two Cargo-impact Git fixtures already disable automatic maintenance and
garbage collection. Their current code and regression remain unchanged. The
rename/scope fixture now follows that same bounded lifetime policy.

The historical proposal workflow remains inactive. Its exact original
[tip source](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/288a96c42aa4f5b46266dcdbc77c663a0fcb909c/.github/workflows/hepta-production-hos2-proposal.yml)
retains the original branch selector, pinned setup-uv update and expanded
artifact capture. Existing beb4 and a2fb retention copies remain unchanged;
this integration neither reactivates the workflow nor replaces those records.

Current source changes and their owning-package qualification are separate
from historical workflow logs. This index does not mark a branch as contained
in main before the actual merge completes.
