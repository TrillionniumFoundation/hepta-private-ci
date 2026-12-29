# DirectPair V4: bounded cleanup failure recording and targeted controls

## Historical outcome retained

V3 actually executed its one registered campaign. It ended with fifteen passing
cases and one D08 ERROR, no skipped cases, in 606.369 seconds. Its fixed call
inventory was reached: 33 contexts, Parent 25, Candidate 23, Observer attempts
23, owner children 8. The 3632 frozen source files were unchanged before and
after that run. tested_source_commit remains null.

Original RUN_RESULT.json SHA-256:
07fcc52801b9cd8ce908fbb56d5d0d00de6185fcf2c363c92df092007d003198

The original scoped crate gate separately ran 187 passing tests with two
reported skips. Its JUnit contains the 187 executed cases; the two skips are
retained in the original nextest log. Neither count is an execution result of
this successor.

All 3921 V3 source/build/control original files were archived and read back
against the actual originals. The archive has 32,222,412 bytes and SHA-256
b506795b43b9fa78fa98801414f496b4c0e2352b7c0797d225c827a024f5041c.
The manifest SHA-256 is
261da1330dc9945b616d079b9c8b91a4f74d55bd8d2021c3b2febe829b02c774.
They are retained under the external private evidence directory
direct-pair-evidence/v3-original-seal. Missing D08 cleanup bytes remain missing.

D08's actual final exception was FileNotFoundError while reading
collector-cleanup.json. The same original command had retained PermissionError,
errno 1, in controller-failure.json. V3 did not record which syscall produced
that errno. This successor does not retrospectively assign it to killpg, wait4,
or publication, and does not assert that V3's collector cleanup was confirmed.

## Minimal implementation scope

The production change is confined to direct_pair_process.py and the bounded
failure projection in direct_pair_host.py. The existing D08 assertions are
updated to inspect separately named signal/wait/publication outcomes. New
control and runner files and this protocol have their own frozen source
identity. Rust source, Cargo dependencies/lock, task quality rules, risk
allocation, prefix identity, source grants and the original sixteen-name
roster are unchanged.

The original V1/V2 protocols and V3 review addendum remain preserved. V3's
source archive and results are not rewritten as successful.

### Same owned handle

run_owned creates the actual Popen in a new session and retains that object
without poll, try_wait or reap before its cleanup signal attempt. Cleanup
accepts no recovered PID or caller-supplied signal target. It signals only
that original group while the same handle has returncode=None. An already
reaped/invalid handle receives no new signal or wait call.

A failed group signal does not skip the separate attempt to obtain the actual
collector wait4 result. The wait uses WNOHANG and the original child PID,
with a 2,000,000,000 ns polling bound, at most 1024 calls and at most eight
recorded EINTR interruptions. It never substitutes another returned PID.
After an actual reap, no additional signal uses that PID.

The bound covers the wait loop, not a promise of bounded filesystem fsync
latency or an end-to-end hard realtime guarantee. The original 2-second arm,
100ms registered timeout subcase, 30-second bridge and 10-second confirmation
envelopes are not increased. The new cleanup wait is a separately labelled
post-command failure-handling scope and does not alter an already observed
task wall interval or turn a late task into Completed.

If wait4 cannot confirm the actual original result, the same process object
is held by a process-local quarantine. Later run_owned calls in that
interpreter refuse before a new owned process is created. There is no
production API to clear this quarantine, signal a saved PID, change user,
raise privileges, or expand the group target. An interpreter restart does
not refund durable claims, erase incomplete cost, or authorize an original
arm/provider to run again.

### Separate original errors and write acknowledgements

A cleanup request is attempted before signal/wait operations. Failure to
write it is recorded and does not suppress the cleanup attempt. The original
body exception is kept as the raised exception when it exists; signal,
wait, request-write and result-write outcomes are attached separately.

collector-cleanup.json uses schema hepta-direct-owned-cleanup-v2. Its signal
record distinguishes an attempted call, a returned call, observed group
absence, and an error. A group-signal error followed by a successful direct
child reap still has unknown_group_tail=true and cleanup_confirmed=false.
The actual wait4 PID, status and reported rusage remain distinct observations.

The raw cleanup frame contains returned=null for acknowledgement of its own
write: that acknowledgement cannot be put into those original bytes before
the write occurs. The in-memory post-write projection records the actual
return/error. On a command failure, the outer controller-failure.json retains
that projection and the hash/size of the attempted frame. An attempted-frame
hash is not a claim that an unsuccessful write persisted.

A full frame followed by a write/sync acknowledgement error remains an
uncertain publication. The original file is not overwritten or retried.
If the outer failure record also cannot be written, the action still fails;
there is no fabricated successful cleanup receipt.

A successful original child response is returned only when cleanup and both
publication acknowledgements meet the actual success conditions. These
records are not an added independent cost axis: collector rusage includes
its waited child and must not be charged again alongside that child's
original task cost.

## Fixed targeted roster

This revision introduces exactly seven cleanup cases and reruns only the
previously failing D08 case. It does not reexecute the other fifteen campaign
cases or the old 187-test crate gate, and cannot claim that all sixteen
cases passed on this revision.

| Case | Frozen scope |
| --- | --- |
| C01 | Pure signal EPERM injection with a synthetic unreaped handle and synthetic wait4 response. The real run_owned failure path preserves the same primary Refusal, independently records wait, and retains an unknown group tail. No OS process starts. |
| C02 | Pure EINTR followed by a synthetic result for the same child. Both wait attempts and the interruption remain recorded. No OS process starts. |
| C03 | Pure ECHILD/unknown result; retain the synthetic handle and reject a subsequent run_owned before any process/directory is created. Only that synthetic test object is removed by fixture cleanup; no real production handle is cleared. |
| C04 | Pure signal/wait values with actual isolated filesystem publication. Inject acknowledgement loss after the real complete cleanup frame is written/synced; original bytes remain unchanged and acknowledgement remains false. This does not pretend the kernel fsync itself failed. |
| C05 | Pure request-write failure before writing, with subsequent signal/wait stubs and actual final-frame publication. The initial write error does not suppress later cleanup stages. |
| C06 | Pure already-reaped handle; assert no signal or wait call reuses its PID. |
| C07 | One actual local Python helper plus its actual collector, using the pinned current Python/collector files, fixed output, a 2-second command budget and real wait4/rusage/cleanup originals. It is not a Parent/Candidate task or an Observer invocation. |
| D08 | The existing actual missing-wait4 scenario, same fixed input, same Parent sleep/budget, one actual externally terminated owned group, no Candidate or Observer. Require preserved primary refusal, actual direct collector reap, separately recorded signal uncertainty, permanent pending/failed prefix and no arm on exact retry. |

C01-C06 use actual isolated file IO but synthetic process IDs, syscall
outcomes and rusage. Their evidence explicitly says this. No synthetic
receipt is admitted to the Rust Observer, statistical prefix, risk owner or
a useful-work calculation. Their temporary stub constructor call is not a
process start.

C07 has exactly one real command child and one real collector. D08 has exactly
one isolated Memory/risk/prefix context, one setup, one make-request call, six
source records in the fixed native fixture pool, Parent starts 1, Candidate
starts 0, Observer attempts 0, and one Python owner child. D08's bridge commands
remain real and are retained separately. No replacement process is launched
to repair a lower-than-expected count after an early error.

The original sixteen test names are still present. run_cleanup_controls_v4.py
selects only the explicitly listed eight cases, with retries zero. It checks
the original V3 result hash before/after, and records readback errors instead
of hiding a failed denominator. Success requires all eight cases and the
fixed actual inventory; every earlier V3 failure remains an earlier failure.

## Frozen execution sequence after independent source review

No V4 build, control or style command has run at the time this protocol is
written. First freeze and independently review all V4 source bytes, the exact
V3-to-V4 delta, complete source/build inventory and this roster.

1. Recheck the existing base HEAD, all current source bindings and the immutable
   V3 originals. Verify every Rust/build configuration/dependency byte equals
   the corresponding V3 source entry. A Rust/build drift stops this limited
   successor; it cannot silently rely on the old crate gate.
2. Run the same actual locked/offline build command once:

   cargo build --manifest-path codex-rs/Cargo.toml
   -p codex-hepta-intelligence-eval --features direct-pair-memory-host
   --example test_direct_pair_bridge_v1 --locked --offline

   Use the same observed Mac toolchain/PATH and CARGO_PROFILE_DEV_DEBUG=0.
   Reusing the existing private target-v3 Cargo cache is explicit: the Rust
   source/graph is unchanged, and this is a real Cargo invocation, not a
   fabricated fresh compilation. Retain actual stdout/stderr/exit, current
   source inventory and actual binary hash. Copy the resulting binary into a
   new private single-link build-v4 file. The build-v3 binary is not overwritten.
   Build failure stops controls and remains preserved. No dependency update,
   leaf substitution or automatic build retry is allowed.
3. Run exactly once:

   python3 research/cell_federation/direct_pair_utility/run_cleanup_controls_v4.py
   --inventory ABSOLUTE_V4_SOURCE_INVENTORY
   --build-receipt ABSOLUTE_ACTUAL_V4_BUILD_RECEIPT
   --v3-result ABSOLUTE_ORIGINAL_V3_RUN_RESULT
   --output NEW_PRIVATE_CLEANUP_CONTROL_DIRECTORY

   Preserve all eight case start/finish records, raw stdout/stderr, pure fault
   labels, C07 original process material, and D08 actual Memory/prefix/process
   originals. No larger campaign, model run or numerical experiment is added.
4. Seal and independently read back the new evidence. The previously planned
   Bazel/fix/fmt gates remain pending until the corrected source/control results
   are reviewed. When authorized, run them once with pre-style snapshots.
   Do not reexecute tests after fix/fmt.

All pre-commit receipts keep tested_source_commit=null. Later Git commits are
separate source correspondences and never replace earlier execution identity.
The repaired local cleanup path does not provide real Observer deployment,
prospective independent sampling, full lifecycle savings, cross-host consensus,
source permission, production adoption or reward authority.
