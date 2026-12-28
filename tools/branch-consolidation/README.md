# Verified branch retirement

Repository administration for the explicitly requested consolidation of
`TrillionniumFoundation/hepta-private-ci`. The only development authority is
`docs/DEVELOPMENT.md` on `main`; this directory is not a second development plan.

The workflow attempts the default-branch change once with its own runtime token.
A permission refusal is not bypassed. The live default and `main` are never deleted.
It freezes all branch heads, reports unmerged deltas and real Git merge previews,
and verifies and uploads a full Git bundle before attempting any deletion.
Only a frozen, unchanged head already retained by `main` and unused by an open
PR is eligible. Open PR heads and bases are observed through the paginated GitHub
API when planning, when applying, and immediately before a deletion push. Set
`GH_TOKEN` or `GITHUB_TOKEN` when authenticated API access is required. An
unavailable, malformed or incomplete observation stops retirement. Fork head
names are kept separate from local branch names. Plans record same-commit and
same-tree alias groups; tree equality never authorizes deletion of unmerged
commit history. An explicit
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
requires the independently retained SHA-256 of `plan.json`. Backup artifact
retention is 30 days. Preserve the bundle elsewhere before its artifact expires
when a separate long-term backup is required. Historical objects also remain in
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
