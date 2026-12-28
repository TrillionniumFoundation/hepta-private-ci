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
case-insensitive branch name and HIA entries anywhere in the source tree. Pass
`--preserve-branch NAME` for each additional exact branch identified by the audit
when creating the plan. These exclusions are retained in the hashed plan and
checked again when applying it. They are not an assertion that every other
branch contains only Rust; mixed branches still require content review.

When Rust branches inherit existing HIA files, planning can use
`--preservation-baseline FULL_SHA` with the recorded main commit from before
integration. The baseline must be on the live main's first-parent history. The
tool examines paths in every source commit outside that baseline, including
merge changes and subsequently reverted changes. Any HIA change preserves the
branch. HIA names and explicit exclusions remain preserved independently of
the baseline. An ambiguous merge base also preserves the branch. A baseline
that already contains a branch cannot establish its original scope and keeps
the conservative whole-tree classification. Omitting the baseline retains the
original whole-tree behavior, including when applying older plans. The exact
baseline is frozen in the plan digest and revalidated against planned and live
main before deletion; it cannot be supplied or changed at apply time.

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

Merge-base discovery, frozen heads, ancestry eligibility, HIA and explicit
preservation, destination checks, and independently restored full backups remain
mandatory. Application still uses exact ref leases and main-retention checks.
The option is valid only for planning and cannot change an existing plan at apply.

## Long Git stages

Full history fetches, bundle creation and verification, complete object enumeration,
independent restoration, and strict object checking each default to a 7,200-second
timeout. Set `--long-git-timeout-seconds SECONDS` to a positive integer for a
different per-command budget; the chosen value is recorded in the plan or receipt.
An expired stage aborts without authorizing deletion. Atomic deletion and recovery
pushes keep their existing 300-second timeout.
