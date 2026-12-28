# Verified branch retirement

Repository administration for the explicitly requested consolidation of
`TrillionniumFoundation/hepta-private-ci`. The only development authority is
`docs/DEVELOPMENT.md` on `main`; this directory is not a second development plan.

The workflow attempts the default-branch change once with its own runtime token.
A permission refusal is not bypassed. The live default and `main` are never deleted.
It freezes all branch heads and verifies and uploads a full Git bundle before
attempting any deletion. By default, the plan also reports unmerged deltas and
real Git merge previews.
The backup is also fetched into a new bare repository with an empty template,
no inherited Git configuration or object directories, and only local-file
transport enabled. The restored repository must have no alternates, promisor
packs or shallow boundary. Every frozen ref must match; strict full fsck must
succeed; and the complete reachable object set must equal the source set.
The plan records the frozen-ref and object-set counts and SHA-256 digests.
Shallow source repositories are refused before creating a backup directory.
Applying an older v2 plan without this bound restoration proof is refused.
All Git commands default to 300 seconds, including cold restoration. Large
read-only operations may use an explicitly requested budget of 1 through 7,200
seconds per command. The frozen plan binds this budget; applying it cannot
silently choose a different value. Every deletion and recovery push retains
its 300-second timeout. A failed verification authorizes no cleanup.

Only an explicitly selected, frozen, unchanged head already retained by `main`
is eligible. Explicit per-ref leases and atomic pushes of at most 100 refs reject
candidate-head races and server protection failures. Each batch refreshes live
refs and the default branch; a failed batch stops subsequent batches. Earlier
successful batches remain recorded in `receipt.json`. The receipt is checkpointed
before a push and after its result, so an interrupted verification is visible.
Unmerged, newly created, or advanced branches remain for content-level review.
The program never replaces source trees, resolves conflicts, changes protection,
or treats ancestry, a successful cleanup, or a CI job as source qualification.

Planning and applying validate the actual expanded fetch and push URLs,
including Git `insteadOf` and `pushInsteadOf` rules. Exactly one destination
of each kind must identify the selected repository. The recorded fetch URL
is rechecked before each batch, immediately before deletion, after a push,
and before each recovery push. Rejected URL values are not copied into
diagnostics. A rejected pre-send check is recorded as `not_sent`, distinct
from an attempted push with an unknown result. These checks are not a lock
against concurrent local Git configuration changes.

Before every batch and after each deletion push, the observed live `main` must
retain the last verified main and all attempted candidate commits. An observed
fast-forward is accepted after fetching and checking that exact commit. This is
a post-push observation, not a compare-and-swap on `main`; a no-op main refspec
cannot lock it, and later administrative changes remain outside the observation.
If main disappears, is replaced, or cannot be verified, subsequent batches stop
and the operation attempts to restore original heads from every attempted batch.
Independent restoration pushes use explicit absent-ref leases, preserving any
concurrently recreated name and allowing recovery of other names after a refusal.
Main and branch protection are never changed by recovery. Receipt I/O failures
stop further batches. Once a deletion is attempted, recovery treats the pre-push
inventory as stale. Failure to persist a recovery checkpoint does not block
absent-ref restoration. If receipt storage remains unavailable, the operation
still fails; retain the verified bundle and independently check the live refs.

A failed receipt retains each batch's historical result, pre-recovery absences,
restoration attempts, exact original heads verified present, and expected versus
observed SHAs for unrestored heads. It also retains the verified bundle path and
digest. An unavailable final inventory is reported as unknown, never as successful
recovery; successful restoration does not turn the failed operation into success.
`branchesDeleted` contains confirmed successful deletions still observed absent;
`branchesAbsentAfter` separately records all attempted names observed absent,
including an unconfirmed push outcome. `deletionStateKnown` is false when the
final remote inventory is unavailable.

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
planning and applying also inspect branch-exclusive history against the frozen
classification base for HIA path components and `.hia` files. This includes
merge changes and files that were subsequently removed. Shared HIA paths already
present in the baseline do not disqualify unrelated Rust work.

Path/name checks cannot establish every branch's purpose. Include unnamed HIA
work and any other excluded work in the explicit exclusion map after content
review. An ancestry-only merge does not prove that source changes survived;
selection is a scope declaration, not a source qualification certificate.

The tool supports up to 100,000 live heads. It previews merges only for selected,
non-HIA unmerged branches and retains the verified full backup requirement.
Candidate-head leases do not lock concurrent main rewrites or repository-default
settings changes. A detected default change stops further batches; a detected main
lineage loss also triggers the absent-ref recovery described above. Server-side
branch protections or a coordinated maintenance window are needed to prevent
those separate administrative races. No branch protection is bypassed by this tool.

## Optional informational previews

Full previews remain the default. On `plan` only, `--skip-unmerged-previews`
omits the informational `changedPaths`, `mergePreview`, and `mergePreviewClean`
fields for selected unmerged branches. Their `mergeBases` are still computed,
and `unmergedPreviewStatus: skipped_by_request` explicitly marks omitted data.
The plan records `skipUnmergedPreviews` under its retained SHA-256.

This option does not change frozen selection, ref/tree or ancestry checks,
HIA history inspection, source retention review, independent full cold
restoration, source qualification, apply leases, atomic pushes, or recovery.
Read budgets remain frozen and every deletion or recovery push retains its
300-second timeout. Applying a plan with omitted previews repeats all the
same live checks; passing this flag to `apply` is rejected before remote
access. The current full-repository consolidation review uses full previews.

## Large repository inventory and explicit read budgets

Use `--batch-inventory` on `plan` to read tracking-ref object types and trees
in one Git invocation and traverse all parents reachable from frozen `main`
once. Every advertised branch must still match its exact fetched tracking
ref and identify a commit and tree. Local tracking aliases and stale names do
not enter the frozen remote inventory. This optimization preserves all row
dispositions, selected-branch HIA history inspection, unmerged merge-base
analysis, and independent cold restoration. Changed paths and real merge
previews remain enabled unless the separate plan-only informational-preview
option above is explicitly requested.

For a cold repository whose read operations exceed the default, select an
explicit bounded budget while creating a new plan:

```sh
python3 hepta_branch_consolidation.py plan --root /path/to/repository \
  --output /path/to/new-backup --selection /path/to/selection.json \
  --batch-inventory --long-git-timeout-seconds 7200
```

The per-command budget covers fetches, remote/ref inventory, ancestry and HIA
history traversal, merge previews, bundle creation and verification, and the
strict independent restore. It does not change retry behavior, skip missing
objects, weaken verification, or increase any push timeout. The plan records
`batchInventory` and `longGitTimeoutSeconds` under its retained SHA-256.

Apply reuses `longGitTimeoutSeconds` from the hash-verified plan. An optional
`--long-git-timeout-seconds` at apply must equal that frozen value; a mismatch
or an invalid value stops before remote access or deletion. `--batch-inventory`
is plan-only. The receipt records the read budget and the fixed push budget.
Older v2 plans that already contain the required independent object-set proof
but omit these optional inventory/budget fields use the original per-operation
300-second default. They cannot gain a larger apply budget without a new plan.
