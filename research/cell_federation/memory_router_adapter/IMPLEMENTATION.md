# Actual Memory builder and independent bounded owner

## Current implementation stage

The five Rust files were copied from commit
`01281344fee9970a0d6dc6c236f125070c7892f6` into a complete, isolated three-crate
leaf of API commit `02690b6b74aa445ff540759b8cbbbbdf504adf5b`.
The actual offline locked debug build succeeded. The subsequent repository
`just fix -p codex-hepta-neuron` invocation succeeded and changed no source or
lock bytes. It emitted one advisory `clippy::large_enum_variant` warning for
the 592-byte `Payload::Initial` variant. This is not a warning-free result.
The earlier source-stage READMEs remain historical; the build receipt and this
file describe the later compilation stage.

No executable, Memory readout, Cell backend, HIA kernel or numerical control
has been run for this implementation stage. Python files have only been
parsed as syntax. Compilation and static parsing do not prove integration.
The finite control source, exact budgets and commands must be frozen and
independently reviewed before such execution.

## Executable and source binding

`compiled_build.py` admits only the reviewed receipt, source manifest and
actual executable byte digests. The receipt binds the complete original
three crates, five builder Rust files and unchanged derived lock/workspace.
The executable is checked before and after every actual child call, and
the complete build receipt and source manifest are retained by the factory.
This is a controlled-host content check, not executable-signing or hostile-host
attestation. A new executable requires a separately versioned binding.

`MemoryBuilder.initial` launches one actual compiled Rust child.
`MemoryBuilder.propose` takes an immutable bound-owner snapshot and an actual
candidate endpoint. It constructs the source request from the factory-owned
active origin, including the complete artifact, manifest, configuration and
raw query. It never uses a caller-supplied drive, head bound or source endpoint.
The live owner later independently checks exact snapshot identity and the
complete active version before staging; an old build cannot bypass that CAS.

Each label is consumed before dispatch and cannot be retried in that factory.
The root directory is create-only. Factory identity and label jointly form
the actual Rust execution identity. A complete RESULT followed by stdout,
journal, caller publication or process failure is retained as failure and
does not authorize re-invocation. There is no automatic fallback or retry.
The finite factory has a 64-attempt implementation cap; this is not a
64-call experimental authorization.

## Actual public calls and readback

The initial child owns one `Artifact::from_bytes`, one `Port::from_bytes`
and one `Port::predict_q12` call. A fully completed comparison owns two
artifact constructors, two port constructors, one actual `head_edit_bound`
and one candidate raw prediction. It never re-predicts the active origin.
A uniform bound refusal occurs after the five constructor/bound calls and
before candidate prediction. Earlier failures preserve their shorter prefix.
Internal constructor decoding and getter accesses are not counted again.

`readback.py` verifies the exact request, fixed-size journal, ordering,
all request/return pairs, actual counters, raw attachments, final result,
member inventory and stdout summary. `verify_binding.py` ties every API
input and returned record to the owned endpoint bytes, real dimensions and
at least four real output heads. It retains the exact Rust origin JSON
string, checks its byte digest, raw readout, four-head projection and all
complete configuration/source/profile fields. It does not implement the
hidden layer, predict a head or replace the actual Rust head-bound method.

A comparison also checks that the reloaded active endpoint equals the
original active readout endpoint. Only the typed role, attachment filenames
and actual constructor call positions are changed by that reload; artifact,
manifest, selected configuration, raw/encoded query and all profiles remain
equal. An artifact from a newer pending proposal is never substituted.

The uniform mode uses the actual first-four-head bound at the same raw query.
The fixed-drive mode uses the two observed frozen drives and makes no claim
about a future query. Both bind the same actual complete active version.
The independent owner checks the full router-map drift and canonical function
alias before publishing a generation. Active aliases preserve any pending
version; an exact replay of the same positive pending proposal is idempotent.

## Local authority and publication

The controlled registry lock spans the real child dispatch, confirmed process
termination, complete readback and local origin/proposal publication. The
independent owner similarly holds its lock and the authority guard across
actual Cell dispatches, completed outputs and its one whole-batch publication.
Current active, selected stale parameters and persistent state-origin lineage
remain subject to the same local authority registry. Registry keys bind source
set, runtime, device and compiled build; these are not a new production lease.

Unknown process/backend completion leaves an unresolved governed-use token.
Ordinary error does not prove quiescence. A PID-less process constructor
exception is conservatively unresolved, even if it probably executed nothing.
No registry reset or state-lineage forgetting API is provided.

The 30-second build bound is checked at actual dispatch, after complete
validation and at the final locked publication guard. It is a logical clock
boundary, not a hard real-time scheduling guarantee. All raw outputs remain
when a deadline fails. The owner still has the existing finite limit of
16 origins and 16 transitions; it does not implement arbitrary query epochs.

## Evidence and cost scope

Each caller attempt retains exact endpoint inputs, request bytes, child start
and finish records, bounded raw stdout/stderr, all Rust outputs and either
verified or failed caller records. Validated records on disk are evidence,
not an issued object: only the factory's in-process owned object registry can
authorize owner staging. The registry never reconstructs authority from JSON.

Unmatched API requests mean actual entry/completion is unknown. A failed
prefix inspection reports observed complete records and an explicit unknown
remainder; missing logs are not zero work. A fully paired verified journal
can still accompany a refused or failed caller result.

Nested API wall times, child process wall/CPU, caller validation cost and the
outer harness's full call cost have different scopes and must not be summed
as disjoint phases. Internal validation timing ends before its own evidence
publication; the required outer harness must include final write, guard exit
and returned/failed call. Failed work is included. No training speedup,
semantic utility, query-transfer result or production authorization is claimed.
