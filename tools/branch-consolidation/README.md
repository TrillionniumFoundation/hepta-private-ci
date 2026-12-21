# Verified branch retirement

Repository administration for the explicitly requested consolidation of
`TrillionniumFoundation/hepta-private-ci`. The only development authority is
`docs/DEVELOPMENT.md` on `main`; this directory is not a second development plan.

The CLI reads the live default branch and never changes that setting. It requires
exactly one expanded fetch URL and one expanded push URL for this repository,
including Git's URL rewrite rules. It checks these before planning, applying,
deleting, and each restoration attempt. Multiple or redirected write destinations
are rejected; credentials and repository protections are never changed.
The live default and `main` are never deleted.
It freezes all branch heads, reports unmerged deltas and real Git merge previews,
and creates and checks a local Git bundle before attempting any deletion.
Only an explicitly selected, frozen, unchanged head already retained by `main`
is eligible. An explicit
per-ref lease and an atomic push for each batch of at most 100 heads reject
candidate-ref races or server protection failures. Before each batch the tool
refreshes the live heads and retains the last verified main across all batches.
Unmerged, newly created, or advanced branches remain for content-level review.

After a deletion push, the observed live `main` must descend from the exact
pre-delete main and retain every candidate commit. This is a post-push observation,
not a compare-and-swap on `main`; Git can omit a no-op refspec, and future remote
changes are outside that observation. If main disappears, is replaced, or cannot
be verified, the operation fails and attempts to restore original candidate heads.
Each restoration uses an explicit absent-ref lease, so concurrently recreated
branches are preserved. Independent restoration pushes allow recovery of other
heads even when one name is recreated or the server refuses its restoration.
The tool never rewrites main or changes protection to recover a deleted name.

A failed receipt records the pre-recovery deletions, each restoration result,
original heads verified present, exact expected and observed SHAs for unrestored
heads, and the verified bundle path and digest. An unavailable final inventory is
reported as unknown, never as successful recovery. A successful restoration does
not turn the failed deletion operation into a successful receipt.

The receipt is replaced atomically before each push and after each observation.
It distinguishes confirmed deletions from branches merely observed absent and
records a separate result for every batch. A rejected, unobservable or unsent
push stops later batches. If main retention fails, recovery covers all actually
attempted heads, including earlier batches; a recreated head is never overwritten.
These checkpoints do not claim a filesystem-crash durability guarantee.

Receipt I/O failures stop subsequent batches. Once a deletion is attempted,
recovery treats the pre-push inventory as stale. Failure to persist a recovery
checkpoint does not prevent absent-ref restoration. If receipt storage remains
unavailable, the operation still fails; retain the verified bundle and check the
live refs independently.

HIA preservation combines case-insensitive branch names, recursive source-tree
inspection and branch-exclusive path history against a frozen premerge base.
History includes merge changes, added-then-deleted files and paths renamed out
of HIA directories. Both `.hia` and `.hepta` files and directories are covered.
Explicit historical exclusions take priority over shared-baseline classification.
Pass `--preserve-branch NAME` for additional exact names when creating the plan.
These exclusions are retained in the hashed plan and rechecked when applying it.
They do not assert that every other branch contains only Rust; mixed branches
still require content review.
The inventory accepts up to 20,000 heads, covering the current large repository
without removing its resource bound. `singleMainRefVerified` remains false while
any preserved HIA branch exists; it never describes Rust-only convergence as a
repository with literally one branch.
The program never replaces source trees, resolves conflicts, changes protection,
or treats ancestry, a successful cleanup, or a CI job as source qualification.

Use Python 3.10 or newer. Run
`python3 -m unittest -v test_hepta_branch_consolidation.py` in this directory.
The CLI defaults to no action unless `plan` or `apply` is supplied; `apply` also
requires the independently retained SHA-256 of `plan.json`. Planning requires
`--selection selection.json`; version 1 plans must be regenerated. The CLI does not
upload artifacts or configure their retention. Keep the verified bundle and
receipts in durable storage before retirement. Historical objects also remain in
`main` ancestry. A deleted name can be restored using the exact branch/SHA pair
in `plan.json`; the bundle contains `refs/remotes/origin/<original-name>`.

## Frozen scope and historical exclusions

Prepare the selection after reviewing source retention and before merging the
selected branches. Keep the original classification base when generating a
retirement plan after integration. All SHA values must be full Git object IDs:

```json
{
  "schema": "hepta.branch-retirement-selection.v1",
  "repository": "TrillionniumFoundation/hepta-private-ci",
  "classificationBase": "<premerge-main-SHA>",
  "branches": {"<reviewed-Rust-branch>": "<frozen-head-SHA>"},
  "excludedBranches": {"<historically-protected-name>": "<frozen-head-SHA>"}
}
```

Selection and exclusion maps cannot overlap. Every selected branch must still
match its frozen SHA when planning. Unselected names cannot become eligible by
changing a plan row's disposition. An excluded name remains protected even if
its head later moves. Additional `--preserve-branch` names are bound to the plan.

Include the complete, monotonically retained historical HIA inventory, known
aliases and verified descendant aliases in `excludedBranches`. Current names
and source paths alone do not recover that history. Never remove such a name
because its source also appears in the classification base. Historical and
explicit protection is checked before any shared-baseline exception.

For otherwise selected branches, unchanged HIA paths inherited from the frozen
classification base do not exclude unrelated Rust work. New, modified, deleted
or renamed HIA paths in branch-exclusive history still preserve the branch,
including net-zero changes and content hidden by a later merge. `keep_preserved`
rows identify the tree, history, name or explicit preservation reason;
`keep_excluded` rows record explicit exclusions.

An ancestry-only merge does not prove source changes survived. The selection is
a reviewed scope declaration, not a source qualification certificate. The CLI
does not merge branches or bypass repository protections.

## Independent backup verification

Planning rejects shallow repositories and restores the bundle into a newly
created bare repository with an empty template. Restoration uses only the local
bundle: inherited Git configuration and object-directory variables are removed,
network protocols and lazy fetching are disabled, and alternates, promisor packs,
and shallow state are refused. Every frozen remote ref must match exactly.

The restored repository must pass full strict object verification. Its reachable
object IDs must equal those reached from the same frozen heads in the source.
The plan records the frozen-ref digest, object count and object-set digest only
after these checks pass. The temporary restoration is then removed; retain the
verified bundle itself in durable storage.

Applying requires this independent restoration proof to match the frozen plan,
as well as the unchanged bundle and independently retained plan digest. Old plans
that only passed verification inside the source repository must be regenerated.

## Optional unmerged previews

`plan --skip-unmerged-previews` retains merge-base discovery and omits path diffs
and `merge-tree` previews for unmerged branches. The default generates those
previews when there is one merge base. The plan records `skipUnmergedPreviews`
and marks each unmerged row `unmergedPreviewStatus: skipped_by_request`.

`plan --skip-unmerged-analysis` also omits merge-base discovery. The plan records
`skipUnmergedAnalysis`; unmerged rows receive
`unmergedAnalysisStatus: skipped_by_request` and
`unmergedPreviewStatus: skipped_with_analysis`, with no generated analysis fields.

Frozen heads, ancestry eligibility, HIA and explicit
preservation, destination checks, and independently restored full backups remain
mandatory. Application still uses exact ref leases and main-retention checks.
The option is valid only for planning and cannot change an existing plan at apply.

Planning reads frozen ref identities and commit trees in native Git batches,
walks main's ancestry once, and reads each distinct root tree in bounded batches.
This shortens the interval between the initial and final live-ref observations.
The complete remote inventory and live default must still match before backup;
concurrent changes abort planning and require a new frozen inventory.

The previous `--batch-inventory` option and `batch_inventory` keyword remain
accepted for planning. The `batchInventory` field records that compatibility
option; `inventoryMode: batched` records the current implementation used for every
plan. Both inventory options are rejected by `apply` before remote access.

## Long Git stages

Full history fetches, the complete main ancestry walk, bundle creation and verification,
complete object enumeration,
independent restoration, and strict object checking each default to a 7,200-second
timeout. Set `--long-git-timeout-seconds SECONDS` to a positive integer for a
different per-command budget; the chosen value is recorded in the plan or receipt.
An expired stage aborts without authorizing deletion. Atomic deletion and recovery
pushes keep their existing 300-second timeout.
