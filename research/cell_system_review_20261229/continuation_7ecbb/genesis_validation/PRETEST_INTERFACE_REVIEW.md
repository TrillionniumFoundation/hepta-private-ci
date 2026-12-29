# Typed TemporalV2 durable genesis — independent interface observation

## Scope and status

This is a read-only review during concurrent development, not a frozen release qualification.
`OBSERVATION.json` records the four core source hashes and the independently read derivation.
No source edits, Git operations, tests, native execution or fault-injection execution occurred in this review.
No definite defect in exact Q61 projection, complete target binding or first-frame validation was found in the observed version.
Existing owner/admission/history/export and the actual TemporalV2 frontier/integration code were also read.
The implementation author's subsequent sourceSpec binding and allocation-order changes were reviewed separately.

## Exact state and target validation

The codec stores every i128 Q61 coordinate and all checkpoint lineage fields; the child copies indexed Q61 values directly.
There is no Q24 round trip. Configuration/scope/body bind the child, predecessor binds the parent checkpoint, and input binds genesis.
The source and child semantic digests cover the full runtime, head/model identities, calibration, candidates and resource constraints.
Validation checks unique child identities, agent/run/principal, nonempty ordered disjoint complete coverage, widths, next generation, tau, normalization, native model and encoder compatibility.
Next sequence/calibration, representable future clock/deadline, checkpoint limits and complete payload consumption are checked before any child is installed.
The final small change separately binds original sourceSpec frontier/epoch and the witnessed snapshot's current frontier/epoch.
The payload size increase is exactly 32+8 bytes; the formula changed from six digests/three words to seven digests/four words.
The child checkpoint byte budget now precedes its Q61 Vec allocation; cold-open child/record limits precede header construction and file reading.
The retained-checkpoint test's prefix parser was also updated for these extra fields in observed test SHA 9660db36741a3cdf21653003ef7c1fb72489e9de3987a6379aea81e2feb66a7e.

## Header, first frame and replay

The distinct CG01 header is 72 bytes and binds the complete ordered target table plus exact genesis identity.
Identity includes the full source checkpoint, original and current source metadata, target definitions and ordered coordinate lists.
Cold reopen obtains the file lock, checks bounds/header/payload identity/retained first anchor, then runs the same genesis validation and full witness replay.
Only sequence 1 consumes this validated bootstrap; later frames use the existing admission/commit replay.
Owner installation checks the entire table is pristine before changing any partition and creates no decision receipt.
The shared historical reader now uses the same apply_frame path, so bootstrap replay precedes subsequent real child-commit reconstruction.
Legacy Sparse readback uses its old header and rejects this new genesis format.

## Crash and liveness boundary

The order is header write+sync, complete genesis frame write+sync, independent witness CAS, recovery, then returning a usable owner.
An incomplete first frame with no witness fails closed; it does not produce an empty child owner.
A complete frame with a lost acknowledgement may be recovered and witnessed by normal replay.
Missing witnessed history is rejected before file repair; later incomplete tails may be trimmed only after witnessed history is located.
Header-only/torn-first-frame refusal does not implement automatic interrupted-genesis completion.
These are control-flow findings; this review did not execute fault cases. The fault-test author is covering these boundaries separately.

## Authority and behavioral limits

Fresh preparation calls the live owner's witnessed_checkpoint directly; public checkpoint observations are not accepted as construction material.
The opaque genesis has no public constructor/deserializer, but the public migration receipt remains constructible observation data, not an unforgeable capability or decision authorization.
Cold reopen relies on the host authenticating original source/target definitions, expected identity and independent witness. Digest binding alone does not prove source authority.
The source anchor is the shared head at observation time, not necessarily the source operation's own commit anchor.
The parent remains writable. This is a frozen shadow, with no source drain, cross-owner atomic cutover, route adoption or continuing freshness guarantee.
Clock-epoch continuity is a host obligation; run identity and writer epoch do not prove it.
Exact seed projection implies future coordinate equality only with mapped normalized drives, identical tau and clocks. Different target heads or observation mappings are not proved equivalent.

## Independent mathematical-note review

The reviewed TYPED_GENESIS_DERIVATION.md separates numerical projection, durable bootstrap and production cutover correctly.
The real quotient/remainder correction implements truncation of the whole convex combination; its actual product is below 2^102 and denominator below 2^65.
Ordered projection commutes with the actual coordinatewise integer update, including negative values and sub-Q24-LSB state.
For tau=86400000000 and dt=1, the reachable 0→1→2→3 Q61 trajectory and the Q24-reimport successor discrepancy 3 versus 1 are correct.
The theorem is restricted to bare V2, mapped normalized drives and admitted identical clock/tau; it does not cover arbitrary heads, mixed/role state, HCSN or RSI benefit.
No mathematical error was found. An explicit sentence that the new implementation/fault tests are not yet executed would make the observed execution status clearer.

## Remaining verification

Review changes after final source freeze and read actual Rust/fault receipts before treating the implementation as qualified.
This observation adds zero executed tests and zero native cases to any campaign total.
