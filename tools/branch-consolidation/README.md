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
`--selection selection.json`; version 1, 2 and 3 plans must be regenerated. The CLI does not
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
  "branches": { "<reviewed-Rust-branch>": "<frozen-head-SHA>" },
  "excludedBranches": { "<historically-protected-name>": "<frozen-head-SHA>" }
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

## Historical ancestry policy and the selected retirement entry

The combined plan schema is 'hepta.branch-retirement.v4'. Planning still requires
an explicit, reviewed '--selection'. To add the Source historical HIA ancestry
policy, pass '--protected-manifest PATH'; omitting the value after this option
selects the adjacent 'protected-branches.json'. This does not select any branches
and does not override current exclusions, source-tree history, default-branch,
lease, backup or recovery checks. The checked-in v2 policy retains the native
HIA branch names, their descendants, and the recorded supporting PR base. Update
it from current branch/PR evidence before planning; its observations are not a
claim that all current HIA branches have already been identified.

The optional policy is frozen with an explicit profile marker. Applying rejects
an unknown profile, a missing policy, or a policy without its marker. The policy
classifies the complete parent graph, retaining historical pins, prior named
tips and all newly observed HIA-named tips as ancestry seeds. Names stay protected
even after they move. Missing commits, shallow or grafted history, malformed
graphs and duplicate advertised refs fail closed. Planning and application both
disable Git replacement objects for their complete operation; standalone metadata
helpers retain their existing normal Git semantics.

At apply and before each batch, the latest remote main must still retain the
previous verified main and every attempted candidate. Other new or changed refs, and missing ordinary or unknown refs, stop further
deletion and require classification in a fresh plan. A missing name whose exact
prior OID is in the frozen protection policy is recorded as a retained protected
absence: its historical pin and all protected aliases remain protected, while
other unchanged selected refs may proceed. This preserves the original Source
case where a historical HIA name disappeared without discarding its ancestry.
If such an unplanned inventory change is observed after a successful push, the
operation fails and uses the existing absent-ref recovery for every attempted
original head. This cannot prevent a server-side race that happens after the
last observation; the exact deletion leases, post-push verification and explicit
recovery outcome remain required. No HIA branch, unknown ref or ambiguous state
is converted into a deletion authorization.

Each plan permits one apply attempt, including an attempt that stops without
deletion. Before mutation, an exclusive 'attempt.json' records the exact selected
deletion identities, current main/default, inventory changes and observed HIA
tips. With the extra policy it also records the updated protection manifest.
Every batch records an additional exclusive observation before its push; a newly
observed post-push protection is journaled before recovery. Journal files are
flushed and synced and their directory is synced on POSIX. This durability
contract belongs to these attempt records; the existing receipt checkpoints
retain their separately documented limits.

An existing marker, even an incomplete marker without a final receipt, prevents
replay. Reconcile remote refs and all journals; preserve their observed pins and
names in a fresh policy and complete plan. Never remove a marker to retry.
The updated policy is also retained in the receipt. 'singleRustMainRefVerified'
may count protected refs separately only when there is no unknown inventory
change or failed operation. 'singleMainRefVerified' still requires literal
single-main state.

The only mutation API is the selected, batched retirement entry. The extracted
Source ancestry helper has no plan, apply or CLI entry. Both original test suites
run from the original unittest command: all Current tests remain in place, and
all Source tests use an explicit reviewed-selection fixture against temporary
local Git remotes. Source assertions and test attributes are retained.

This tool does not change the remote default branch, upload backups or configure
artifact retention. Historical workflow claims about a one-shot default change
or a 30-day upload are not operational guarantees of this CLI. Keep the independently
restorable bundle and all attempt/receipt records in durable storage under the
operator's existing retention policy. Source ancestry or cleanup success remains
separate from source integration and native qualification.

Git replacement suppression is passed with GIT_NO_REPLACE_OBJECTS=1 inside the
selected plan/apply scope. Original Git argv and per-command timeout observations
are retained; the Source graph helper retains its exact --no-replace-objects flag.
