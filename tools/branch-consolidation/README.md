# Verified branch retirement

Repository administration for the explicitly requested consolidation of
`TrillionniumFoundation/hepta-private-ci`. The only development authority is
`docs/DEVELOPMENT.md` on `main`; this directory is not a second development plan.

The workflow attempts the default-branch change once with its own runtime token.
A permission refusal is not bypassed. The live default and `main` are never deleted.
It freezes all branch heads, reports unmerged deltas and real Git merge previews,
and verifies and uploads a full Git bundle before attempting any deletion.
Only a frozen, unchanged head already retained by `main` is eligible. An explicit
per-ref lease and an atomic push reject races or server protection failures.
Unmerged, newly created, or advanced branches remain for content-level review.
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
requires the independently retained SHA-256 of `plan.json`. Backup artifact
retention is 30 days. Preserve the bundle elsewhere before its artifact expires
when a separate long-term backup is required. Historical objects also remain in
`main` ancestry. A deleted name can be restored using the exact branch/SHA pair
in `plan.json`; the bundle contains `refs/remotes/origin/<original-name>`.
