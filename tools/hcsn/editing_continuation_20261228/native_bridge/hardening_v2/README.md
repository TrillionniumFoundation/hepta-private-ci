# Native bridge I/O hardening V2

Status: prospective source and controls. No V2 qualification or body model has run.

This successor is based on
6f9c1d5adba582098378573a56cee66a112c15ec. It addresses two concrete execution
defects found in the final read-only review. It does not replace the recorded
V1 result and does not establish production authority or utility.

## Immutable V1 boundary

All files in
research/hcsn_continuation_20261228/editing/native_bridge remain unchanged,
including NATIVE_EXECUTION_SCRIPT.py, INDEPENDENT_REVIEW.md, FROZEN_SOURCES.json,
the 45-check native stdout and the actual job receipts. V1 sources are retrieved
at the fixed base commit or from their original archive, not silently rebound
to the V2 working tree. The old collection verifier must be used with its
original source checkout.

V1 recorded seven new tiny body events, zero new 0.1B body events and 16 native
projection rows. This engineering change adds none of these operations.
The new Rust qualifier report uses a .v2 schema; its original 45-case path is
not part of the hardening controls.

## Outer behavior

outer.py accepts an independently pinned V2 execution plan. It imports only the
Python standard library. Before reading the plan or launching any child it
create-only publishes START.json with actual sys.flags.optimize, then explicitly
refuses any nonzero value. A failure writing START also prevents dispatch.

Every source pin, shape/count, child status and native verdict uses explicit
checks that survive optimized execution. Both a zero exit code and
native.passed=true are necessary. The exact owned PID is reaped with wait4;
stdout/stderr remain original files before verdict evaluation. Late FINISH
publication failure returns nonzero and attempts a separate
TERMINAL_FAILURE.json, without overwriting any prior artifact.

The caller must require both an actual zero process return and a complete
durable FINISH.json. A file or early stdout field alone is not success.
A privately prepared report does not prove terminal publication.
The child has no automatic retry and is naturally awaited. This wrapper is
not a hard-real-time deadline, a source-authority service, or a runtime lease.

A V2 plan specifies the exact executable/argv/cwd, exact pinned files and
expected result schema/counts. These caller-supplied contents grant no
authority. Controlled fake children use the distinct io-hardening-probe schema
and are not labeled as native model results. Raw process capture precedes
bounded result parsing; complete invocation wall/CPU belongs to the external
control executor, not the pre-FINISH phase timer.

## Descriptor-bound Rust read

qualify.rs delegates fixture reads to bounded_file.rs. On Unix it opens once
with O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC, then checks the opened descriptor is a
regular file within the initial limit. It requests one payload buffer of
limit+1 bytes and every read receives only the unfilled slice. Reading the
sentinel causes rejection immediately. No read_to_end or unbounded path read
remains in this path.

It then compares descriptor metadata and the final named file, including
dev/ino, length and recorded modification/change times. The existing independent
raw fixture hashes and decoder domain/shape checks remain required.

O_NOFOLLOW applies to the last component. Lexical relative-path validation and
the final identity sample do not supply a parent-directory lease or guarantee
the name cannot change later. File contents still require the independent raw
pin. The payload bound excludes allocator bookkeeping, kernel buffers and
evidence files. On non-Unix targets this qualification read explicitly returns
an unsupported-profile error; the numerical library is not reclassified as
Unix-only.

The exact libc 0.2.192 package already exists in the base Cargo.lock. The
standalone bridge adds one direct Unix dependency edge to use OS constants
instead of hard-coded ABI values. No registry package version/checksum changes
are proposed. Stock Cargo lock validation and the repository-required
bazel-lock-update must be recorded; this source draft does not claim either
has run or that the complete Bazel workspace passed.

## Cache scope clarification

Causal input identity excludes hidden/after-state outputs. Conflict detection
is a property of the same retained SharedFeatureCacheV2 instance. Each driver
in the V1 finite qualification starts with a new cache, so those records do not
prove global cross-driver conflict rejection. This clarification is a successor
note; the original independent review is preserved byte-for-byte.
Synthetic access fixtures and DENY_ALL still grant no production use.

## Fixed targeted controls

Python P01 runs the actual outer in a new -I -O interpreter and requires
recorded optimize=1, failure and zero child dispatch. P02 actually runs a
Python-only child returning exit0 plus passed=false; P03 returns nonzero plus
passed=true. Both must fail after retaining raw stdout/stderr. P04 actually
creates a FINISH.json directory in the child before otherwise successful
validation, so terminal publication must fail. P05 is the positive I/O-only
completion control.

These five outer invocations contain four Python-only probe children. They
perform zero model, body, solve, Cell or original qualification calls.

Rust R01 reads an exact-limit regular file. R02 opens and fstats the descriptor,
then a real writer appends 8192 bytes before the read: limit32 must reject after
exactly33 observed bytes, with a33-byte payload buffer. R03 retains the old
descriptor while replacing the path and must reject the final path identity
after reading only the old4 bytes. R04 rejects an actual last-component symlink
before any payload allocation/read. Files and receipts are retained.
A writer acknowledgement timeout records unknown completion; it is not
converted to zero work or a passing result.

Only the four new bounded_file unit tests are selected by the stock just test
entry, using the standalone manifest and the original local nextest policy.
The ordinary 45-case executable main is not called. Stock retry records remain;
any failed/retried/unknown first attempt rejects first-attempt qualification.
No discretionary rerun follows. Compile, lock, fmt/fix, selection, JUnit,
stdout/stderr and source-before/after are separate costs and artifacts.

Exact host/tool/build/source bindings and the final START command are frozen
before execution. This README and PROTOCOL.json describe the finite design;
they are not an execution receipt.
