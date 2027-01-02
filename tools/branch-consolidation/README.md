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
and creates and independently verifies a local full Git bundle before deletion.
Only a frozen, unchanged head already retained by `main` and unused by an open
PR is eligible. Open PR heads and bases are observed through the paginated GitHub
API when planning, when applying, and immediately before a deletion push. Set
`GH_TOKEN` or `GITHUB_TOKEN` when authenticated API access is required. An
unavailable, malformed or incomplete observation stops retirement. Fork head
names are kept separate from local branch names. Plans record same-commit and
same-tree alias groups; tree equality never authorizes deletion of unmerged
commit history. An explicit
per-ref lease and an atomic push for each batch of at most 100 heads reject
candidate-ref races or server protection failures. Before each batch the tool
refreshes live heads, the full open-PR observation and HIA/dependency protection.
It retains the last verified main across all batches.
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

HIA branches are always preserved, including merged heads: detection uses the
case-insensitive branch name and recursively inspected Git trees, including
`.hepta`/`.hia` files under ordinary research directory names. Tree objects are
cached across branch tips; symlinks and submodules are not followed. Migration
manifests in or above native source directories preserve differing consumer, test,
build and ABI inputs, including enclosing Cargo build owners. Additional shared
inputs can be frozen with `--preserve-path PATH` (repository file or directory);
these are compared by exact Git entry identity against main. This protection is
conservative and does not qualify a dependency variant. Pass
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

The baseline scopes inherited HIA source paths only. Branch-authored changes to
migration declarations, declared consumer/test/build/ABI inputs and explicit
`--preserve-path` inputs remain protected, including subsequently reverted work.
These paths also retain exact identity checks against main. A baseline cannot
excuse a differing dependency or a missing historical build input. Those
conservative rows require separate dependency review; an old Cargo lockfile
difference alone is not proof that its version can be retired.

The inventory accepts up to 20,000 heads, covering the current large repository
without removing its resource bound. `singleMainRefVerified` remains false while
any preserved HIA branch exists; it never describes Rust-only convergence as a
repository with literally one branch.
PR observations and Git ref updates are separate operations; the final read is
not an atomic lock against PR creation. Ref leases and main-retention checks still
apply, and the tool never claims that ancestry proves current behavior.
The program never replaces source trees, resolves conflicts, changes protection,
or treats ancestry, a successful cleanup, or a CI job as source qualification.

Run `python3 -m unittest discover -v -p "test_hepta*.py"` in this directory.
The CLI requires an explicit `inventory`, `plan` or `apply` action; `apply` also
requires the independently retained SHA-256 of `plan.json`. The CLI does not
upload artifacts or configure their retention. Keep the verified bundle and
receipts in durable storage before retirement. Historical objects also remain in
`main` ancestry. A deleted name can be restored using the exact branch/SHA pair
in `plan.json`; the bundle contains `refs/remotes/origin/<original-name>`.


## Frozen source inventory

The read-only `inventory` action accepts an existing full heads snapshot and an
open-PR snapshot. It reads immutable Git objects, reuses the same HIA/dependency
and PR preservation decisions as retirement, and emits `inventory.json`. It
does not fetch moving refs, compute merge previews, create a backup, merge code,
or delete branches. A partial clone may download missing immutable objects while
reading them. Missing objects or malformed source declarations stop the action.

Run from the repository root, with locally available objects for the frozen heads:

```sh
python3 tools/branch-consolidation/hepta_branch_consolidation.py inventory \
  --heads-file audit/remote-heads.tsv \
  --pull-requests-file audit/open-prs.json \
  --output audit/source-inventory
```

The heads file is the unmodified output of `git ls-remote --heads origin`.
The PR file is a JSON array of all open PRs, using either GitHub REST records or
normalized records with `number`, `state`, `head_ref`, `head_sha`, `head_repo`,
`base_ref`, and `base_sha`. Supply `--default-branch NAME` when the frozen default
is not main. The caller must retain complete observations; the command labels
them `frozen_inputs` and never claims to have verified the current remote state.

An optional `--module-sources audit/sources.json` binds reviewed source choices
to the existing module IDs in `docs/modules/MODULES.json` at the frozen main SHA.
That JSON has a `sources` array; each record has `module`, a full `revision` SHA,
a nonempty `paths` list and a nonempty review `reason`. Revisions must be reachable
from the frozen heads, and each selected path must exist as a regular file or
directory in that exact tree. Symlinks, submodules, unknown module IDs and
ambiguous duplicate choices are refused.

The output records reference roots, donor commit/tree/blob identities, ancestry,
PR head/base dependencies, same-commit and same-tree aliases, and preservation
reasons. Unselected modules remain `needs_source_selection`; selected modules
remain `source_selected_pending_behavior_validation` with `runtimeQualified`
false. Neither ancestry nor an exact source selection proves behavioral parity.
The existing module registry remains the only module list.

Identical frozen inputs produce identical output and a printed SHA-256 digest.
`retirementAuthorized`, `backupVerified` and every `automaticallyDelete` field
remain false. An inventory is not an apply plan; actual retirement still requires
a separately reviewed, verified bundle and the plan/apply checks above.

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

Frozen heads, ancestry eligibility, open-PR head/base protection, HIA and
explicit preservation, migration/dependency protection, destination checks, and
independently restored full backups remain mandatory. Application still uses exact ref leases and main-retention checks.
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

Full history fetches, the complete main ancestry walk, bundle creation and
verification, complete object enumeration,
independent restoration, and strict object checking each default to a 7,200-second
timeout. Set `--long-git-timeout-seconds SECONDS` to a positive integer for a
different per-command budget; the chosen value is recorded in the plan or receipt.
An expired stage aborts without authorizing deletion. Atomic deletion and recovery
pushes keep their existing 300-second timeout.
