# Verified branch retirement

Repository administration for the explicitly requested consolidation of
`TrillionniumFoundation/hepta-private-ci`. The only development authority is
`docs/DEVELOPMENT.md` on `main`; this directory is not a second development plan.

The program never changes the default branch or repository protection.
The live default and `main` are never deleted.
It freezes all branch heads, reports unmerged deltas and real Git merge previews
for unprotected branches, and verifies a full Git bundle before attempting any
deletion. Protected branches retain their exact tip, tree and ancestry inventory;
their source is not processed into speculative merge previews.
Only a frozen, unchanged head already retained by `main` is eligible. An explicit
per-ref lease and an atomic push reject races or server protection failures.
All Git commands ignore replacement refs and legacy graft files, so eligibility
is determined by the stored commit graph rather than local ancestry overlays.
Unmerged, newly created, or advanced branches remain for content-level review.
The program never replaces source trees, resolves conflicts, changes protection,
or treats ancestry, a successful cleanup, or a CI job as source qualification.

Run `python3 -m unittest -v test_hepta_branch_consolidation.py` in this directory.
The CLI defaults to no action unless `plan` or `apply` is supplied; `apply` also
requires the independently retained SHA-256 of `plan.json`. Keep the plan,
protected manifest (when used), bundle and receipt in durable storage. This CLI
does not upload backups or manage their retention. Historical objects also remain in
`main` ancestry. A deleted name can be restored using the exact branch/SHA pair
in `plan.json`; the bundle contains `refs/remotes/origin/<original-name>`.

## Protected branches and larger inventories

For consolidation that must retain HIA branches, both commands must receive
`--protected-refs /path/to/protected.json`. Review a complete classification first:
HIA names are not reliably recognizable by a substring, and unclassified names
must be included in the protected set until reviewed. The explicit manifest is:

```json
{
  "schema": "hepta.protected-refs.v1",
  "repository": "TrillionniumFoundation/hepta-private-ci",
  "branches": {
    "research/hcsn-boundary-transfer-20261126-a620": "0123456789abcdef0123456789abcdef01234567"
  }
}
```

Use branch names without `refs/heads/` and their snapshot commit SHAs. Protection
follows the name even when that ref advances externally, including after planning;
the SHA records provenance and does not expire protection. Duplicate JSON keys,
invalid names and invalid SHAs are rejected. `plan` copies the manifest into its
output and binds its exact byte digest into `plan.json`. `apply` requires the same
manifest bytes and independently retained plan digest, and rechecks each frozen
disposition against the frozen main ancestry and protected names before any push.

```bash
python3 hepta_branch_consolidation.py plan --output /path/to/backup --protected-refs /path/to/protected.json --max-branches 10000
python3 hepta_branch_consolidation.py apply --output /path/to/backup --protected-refs /path/to/protected.json --expected-plan-sha256 REVIEWED_PLAN_SHA256
```

The inventory cap defaults to 10,000 total branches, including protected branches,
and is configurable from 1 through 100,000 with `--max-branches`. The cap is frozen
in the plan; an explicit value on apply must match. Without a manifest the legacy
behavior remains available, so omitting it is not appropriate for HIA preservation.
New refs absent from the plan are never deleted. They prevent completion, as does
a missing protected ref. `mainAndProtectedRefsVerified` means the remote contains
exactly main plus protected names present in the plan, with main as default;
protected SHA advances are allowed. `singleMainRefVerified` keeps its original
literal meaning. Neither receipt field proves source adoption or qualification.
