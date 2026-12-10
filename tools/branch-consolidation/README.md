# Verified branch retirement

Repository administration for the explicitly requested consolidation of
`TrillionniumFoundation/hepta-private-ci`. The only development authority is
`docs/DEVELOPMENT.md` on `main`; this directory is not a second development plan.

The workflow attempts the default-branch change once with its own runtime token.
A permission refusal is not bypassed. The live default and `main` are never deleted.
It freezes all branch heads, reports unmerged deltas and real Git merge previews,
and verifies and uploads a full Git bundle before attempting any deletion.
Only an explicitly selected, frozen, unchanged head already retained by `main`
is eligible. Explicit per-ref leases and atomic pushes of at most 100 refs reject
candidate-head races and server protection failures. Each batch refreshes live
refs and the default branch; a failed batch stops subsequent batches. Earlier
successful batches remain recorded in `receipt.json`. The receipt is checkpointed
before a push and after its result, so an interrupted verification is visible.
Unmerged, newly created, or advanced branches remain for content-level review.
The program never replaces source trees, resolves conflicts, changes protection,
or treats ancestry, a successful cleanup, or a CI job as source qualification.

Run `python3 -m unittest -v test_hepta_branch_consolidation.py` in this directory.
The CLI defaults to no action unless `plan` or `apply` is supplied. Planning
requires `--selection selection.json`; applying also requires the independently
retained SHA-256 of `plan.json`. Version 1 plans are rejected. Backup artifact
retention is 30 days. Preserve the bundle elsewhere before its artifact expires
when a separate long-term backup is required. Historical objects also remain in
`main` ancestry. A deleted name can be restored using the exact branch/SHA pair
in `plan.json`; the bundle contains `refs/remotes/origin/<original-name>`.

## Frozen scope and HIA exclusions

Prepare the selection after reviewing source retention, before merging the
selected branches. Preserve the original classification base when producing a
retirement plan after those merges. All values below must be real full Git SHAs:

```json
{
  "schema": "hepta.branch-retirement-selection.v1",
  "repository": "TrillionniumFoundation/hepta-private-ci",
  "classificationBase": "<premerge-main-SHA>",
  "branches": {"<reviewed-Rust-branch>": "<frozen-head-SHA>"},
  "excludedBranches": {"<HIA-or-other-excluded-branch>": "<frozen-head-SHA>"}
}
```

Selection and exclusion maps must not overlap. Every selected branch must still
match its frozen SHA when planning. Unselected names are never eligible; an
explicit exclusion protects the name even if its head later moves. HIA in a
branch name is always protected, case-insensitively. For selected branches, both
planning and applying inspect the complete current tree, including nested and
empty tree entries, for HIA names and `.hia` or `.hepta` files. This conservatively
preserves a branch whose current tree inherits HIA source from the shared baseline.
They also inspect branch-exclusive history against the frozen classification
base for HIA path components and `.hia` or `.hepta` files. This includes merge
changes, renamed paths and files that were subsequently removed.

Path/name checks cannot establish every branch's purpose. Include unnamed HIA
work and any other excluded work in the explicit exclusion map after content
review. An ancestry-only merge does not prove that source changes survived;
selection is a scope declaration, not a source qualification certificate.

The tool supports up to 100,000 live heads. It previews merges only for selected,
non-HIA unmerged branches and retains the verified full backup requirement.
Candidate-head leases do not lock concurrent main rewrites or repository-default
settings changes. A detected default change stops further batches. No branch
protection is bypassed by this tool.

## Main retention and recovery

Before each batch and after each deletion push, the observed live `main` must
descend from the previous verified main and retain every attempted candidate.
A verified fast-forward is allowed. Main disappearance, replacement or unavailable
verification fails the operation and attempts to restore all original submitted
heads, including names removed by earlier batches.

Each restoration uses an explicit absent-ref lease. Concurrently recreated or
advanced refs are preserved, and a refusal for one name does not block restoration
of the remaining names. The tool never rewrites main or changes protection.
Receipts distinguish observed deletions, restoration attempts, exact restored
and unrestored heads, unknown final state, and the verified recovery bundle.
A successful recovery does not turn the failed retirement into a successful result.
The final receipt also reports whether the initially preserved heads are unchanged;
it never overwrites an independently advanced excluded branch to make that true.

These are observed retention checks, not a compare-and-swap on main. Future
remote changes after the final observation remain outside the receipt's claim.
