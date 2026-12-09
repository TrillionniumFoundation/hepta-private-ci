# Planner current execution context qualification

New execution binds the live revocation frontier, authority policy and executor
generation. The coordinator checks that context before authority, after authority,
and immediately before dispatch after durable grant publication. Grant digests and
terminal receipts bind the context. Old time-only entry points require an explicit
live-context provider.

Historical recovery retains archived context and only reconciles; it does not
redispatch or substitute current context. New grant records use storage tag 6 and
a strict versioned body. Legacy tag 3 remains opaque and unqualified. A damaged
new record cannot become legacy history, while a legacy body resembling the
reserved prefix remains readable as legacy history.

## Actual native result

The original workspace and unchanged lockfile ran just fix for
codex-hepta-control-plane, formatting, and just test --locked for that full package.
The exact native source dbd69807ea4933e229e83bb2a149ca85c5b76a5e, tree
bd5e7cf4fa5f11e18abbfc0c40ecd966fec0e868, passed 248 tests with 0 skipped.
The test command took 72.129 seconds; nextest ran for 1.542 seconds. The worktree
remained clean. All 17 new context regressions passed.

Root imported the native history using strict Git pack validation, recalculated
all 14 final source blob identities, and ran a real merge against the previous
integration head. The clean merge tree exactly equals the API tree. The API source
has the identical complete tree as the native tested source. This source batch
does not add original frozen branch ancestry.

## Evidence and remaining limits

complete-evidence.tar.gz retains all 43 native evidence members: command streams,
source and formatting patches, object inventory and prior transport/import records.
history.pack retains exact native source history. FINAL_SOURCE_FILES.json retains
all 14 final files. SOURCE_MAPPING.json and ACTUAL_MERGE.json identify every stage.

The first macOS fetch was confirmed cancelled before checkout or testing. A second
attempt failed at strict object import before checkout or testing. Thirty-eight
missing baseline objects were restored after exact individual Git hash checks,
then the original pack passed strict import. All records are retained.

The original desktop red launch 1a25b36314a-e37d-2352a remains historically unknown.
Its future original launch is fenced; current process quiescence is not verified.
It was not replayed, and no observed red result is claimed. The successful run
used a fresh macOS worktree and an independent target directory.

The live-context callback and owner adapters remain trust boundaries. These unit
tests do not qualify a production authority/executor adapter, real external
effects, or the required GitHub CI and Architecture checks.

Run python3 verify_evidence.py to verify all physical/raw hashes, exact source
blob identities, the native result and the real merge mapping. The verifier does
not extract or execute archived code or logs.
