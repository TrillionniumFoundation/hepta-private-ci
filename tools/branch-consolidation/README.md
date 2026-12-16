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

Run `python3 -m unittest -v test_hepta_branch_consolidation.py` in this directory.
The CLI defaults to no action unless `plan` or `apply` is supplied; `apply` also
requires the independently retained SHA-256 of `plan.json`. Backup artifact
retention is 30 days. Preserve the bundle elsewhere before its artifact expires
when a separate long-term backup is required. Historical objects also remain in
`main` ancestry. A deleted name can be restored using the exact branch/SHA pair
in `plan.json`; the bundle contains `refs/remotes/origin/<original-name>`.
