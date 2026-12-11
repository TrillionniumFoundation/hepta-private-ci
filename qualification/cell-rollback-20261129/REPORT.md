# Exact Cell bundle rollback and acknowledgement recovery

Base: `TrillionniumFoundation/hepta-private-ci` main
`4e7e4be101d6ef01421cb78c07312d1bc42262d5`, tree
`d2f7bf52b2ec8d0b68e10ac76b85b89deba4edcd`.

## Reproduced defects

The original `CellParameterBundleOwnerV1::rollback_to_old_bundle` checked the
current head before looking up its operation. After a successful rollback whose
acknowledgement was lost, the identical retry returned `CasConflict`. A newer
successor also prevented reconciliation of that original operation.

The original successor validator checked that a rollback target existed and its
digest/generation/lineage matched the journal. It then admitted reinitialized
components against that target. A caller could therefore publish a freshly
sealed bundle naming the old target while installing a new head. The new
regression reproduces that acceptance through the real owner API.

## Behavior after this change

An exact rollback retry resolves the original operation, original expected head,
target bundle, and generated bundle/child identifiers before consulting the
current head. It returns the immutable prior receipt with an idempotent
disposition and does not change records or the current head. Changing the target
or expected head under that operation identifier rejects. Receipt reconciliation
accepts either delivery disposition while checking all immutable fields.

A declared rollback must restore the target's complete adapter and head
references with cloned provenance, shared base, state schema, optimizer lineage,
and artifact manifest. Reinitialized weights, altered compatibility metadata,
renamed components, changed state/optimizer identity, and a substituted manifest
reject before the owner is mutated. Ordinary qualified successor publication
continues through the existing path.

## Verification

- The two new regression tests run against the exact original implementation:
  **0 passed, 2 failed**. The first reports `CasConflict`; the second demonstrates
  successful publication of the forged rollback. Full output is retained.
- The complete changed crate's normal local tests after the fix:
  **115 passed, 1 skipped**. The skipped function is the existing process worker
  `owner_host_process_fault_worker`, marked `#[ignore]` because
  `owner_host_process_kill_reopen_matrix` invokes it in a subprocess. That parent
  test passed. No test or gate was removed or disabled by this change.
- Ran the repository's `just fmt` after testing. The formatting command completed
  successfully. The scoped two-file diff contains 144 insertions and one deletion.

These are Linux component results using Rust 1.96.0 and the original `just test`
entry point, with exact main source for `hepta-types` and
`hepta-learning-artifacts`. A small extracted workspace selected those two
crates; its dependency versions and lockfile hashes are recorded in `manifest.json`.
The first run with the full repository nextest configuration rejected filters
for packages absent from that extraction. Its failure is retained. The subsequent
component configuration preserved the original 30-second/two-period watchdog,
one retry and local profile. No original override applied to these two crates.
The normal pull request workflows must validate the full repository configuration.

`evidence.json.gz.b64` contains the three complete original logs, the component
Cargo lockfile, and the component nextest configuration, encoded as a JSON map
inside deterministic gzip/base64. `manifest.json` records hashes for the archive
and its decoded members. All 56 crate source files were matched to the pinned
main Git blobs; only the two declared rollback files differ after the fix.

## Audit boundary

This owner records immutable artifact bundles and grants no selection, activation,
release, or reward authority. These results establish rollback contract behavior;
they do not establish a deployed cross-user learning gain or a closed PoUW loop.
At this base, `scripts/cell_experiments/online_v4` and `scripts/hepta_cells` are
absent from main. Circuit experiment PR #7335 and weight-editing PR #7378 were
still unmerged when inspected. Their evidence cannot be attributed to this main
commit.
