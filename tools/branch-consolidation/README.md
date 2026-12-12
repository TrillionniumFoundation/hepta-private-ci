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
Only a frozen, unchanged head already retained by `main` is eligible. An explicit
per-ref lease and an atomic push reject candidate-ref races or server protection failures.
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

HIA branches are always preserved, including merged heads: detection uses the
case-insensitive branch name and HIA entries in the source-tree root. Pass
`--preserve-branch NAME` for each additional exact branch identified by the audit
when creating the plan. These exclusions are retained in the hashed plan and
checked again when applying it. They are not an assertion that every other
branch contains only Rust; mixed branches still require content review.
The inventory accepts up to 20,000 heads, covering the current large repository
without removing its resource bound. `singleMainRefVerified` remains false while
any preserved HIA branch exists; it never describes Rust-only convergence as a
repository with literally one branch.
The program never replaces source trees, resolves conflicts, changes protection,
or treats ancestry, a successful cleanup, or a CI job as source qualification.

Run `python3 -m unittest -v test_hepta_branch_consolidation.py` in this directory.
The CLI defaults to no action unless `plan` or `apply` is supplied; `apply` also
requires the independently retained SHA-256 of `plan.json`. The CLI does not
upload artifacts or configure their retention. Keep the verified bundle and
receipts in durable storage before retirement. Historical objects also remain in
`main` ancestry. A deleted name can be restored using the exact branch/SHA pair
in `plan.json`; the bundle contains `refs/remotes/origin/<original-name>`.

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

`plan --skip-unmerged-previews` omits the informational path diffs and `merge-tree`
previews for unmerged branches. The default still generates those previews when
there is one merge base. The plan records `skipUnmergedPreviews` and marks each
unmerged row `unmergedPreviewStatus: skipped_by_request` when the option is used.
Skipped rows contain no generated diff or merge-preview fields.

With only `--skip-unmerged-previews`, merge-base discovery, frozen heads, ancestry
eligibility, HIA and explicit preservation, destination checks, and independently
restored full backups remain mandatory. Application still uses exact ref leases
and main-retention checks.
The option is valid only for planning and cannot change an existing plan at apply.

## Optional unmerged analysis

`plan --skip-unmerged-analysis` also omits informational `merge-base --all`
discovery for heads that are not ancestors of the frozen main. This reduces
planning work when many unmerged branches have large or complex histories.
The default retains all existing diagnostics; `--skip-unmerged-previews` alone
continues to discover merge bases.

The plan records `skipUnmergedAnalysis`. Each skipped unmerged row records
`unmergedAnalysisStatus: skipped_by_request` and
`unmergedPreviewStatus: skipped_with_analysis`. It has no `mergeBases`, changed
paths, or merge-preview fields, so omitted diagnostics are not reported as empty
or clean results. An unmerged head remains ineligible for retirement.

Every head still passes actual ancestry validation, frozen local-ref and commit
checks, tree recording, and HIA/explicit-preservation checks. The complete remote
inventory and default branch must still match immediately before backup. Full
bundle creation, frozen-ref checks, independent restoration, strict object checks,
and source/restored object-set equality remain mandatory. Apply-time validation,
atomic pushes, exact leases, and recovery behavior are unchanged. This option is
valid only for `plan`; it cannot be supplied to `apply`.

## Optional batch inventory

`plan --batch-inventory` obtains frozen tracking-ref SHAs, object types, and tree
IDs with one real `git for-each-ref` query. Every frozen name must be present at
its exact SHA and identify a commit with a tree. A real `git rev-list` of the
frozen main produces its complete ancestor set, including all merge parents;
each frozen head's membership determines the same ancestry eligibility.
The default continues to query each head individually. No historical inventory
or ancestor cache is reused, and the plan records `batchInventory`.

HIA and explicit-preservation checks still run for each head. This option does
not omit diagnostics; combine it with `--skip-unmerged-analysis` when desired.
The final complete remote inventory and default-branch equality check, full
bundle and independent restoration proofs, apply-time ancestry checks, atomic
leases, and recovery are unchanged. The option is valid only for `plan`.

## Long Git stages

Full history fetches, bundle creation and verification, complete object enumeration,
independent restoration, and strict object checking each default to a 7,200-second
timeout. Set `--long-git-timeout-seconds SECONDS` to a positive integer for a
different per-command budget; the chosen value is recorded in the plan or receipt.
An expired stage aborts without authorizing deletion. Atomic deletion and recovery
pushes keep their existing 300-second timeout.
