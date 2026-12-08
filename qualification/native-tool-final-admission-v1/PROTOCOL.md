# Tool publication final admission — source phase, PRETEST

This phase corrects the real timing gap in `740638a`. A completed source check
was followed by Artifact owner I/O, while the final dispatch check covered only
Artifact windows. A role or Replay window could end during that I/O. The later
postcheck retained the ACK correctly, but did not repair the earlier admission.

## Closed boundary

1. Complete typed material, full source and whole ancestor checks remain in
   place. The original pending publication intent is durable before dispatch.
2. The same sole Artifact writer is mutably borrowed. Its actual namespace,
   independently retained floor, registry predecessor and writer are checked.
3. Under the original Ledger writer lock, the actual original Observer and
   Evaluator evidence is verified, including current enrolled principals and
   role separation. The actual Memory authority is reread without reentering
   the Artifact writer. The outer Memory cut and SQLite exclusions remain held.
4. The final protected clock observation is followed only by bounded window
   checks: original namespace milliseconds; Artifact issuer/current/ancestors;
   original conservative kernel Memory lease milliseconds; each Replay and
   Memory validity interval; original synchronous Replay deadline; authenticated
   Observer/Evaluator evidence, principal and root activation windows.
5. Only then may the original Artifact owner receive the publication request.
   No caller boolean, deserialized timestamp, cache or new authority type can
   enter this path. The opaque final role gate has no serialized form.
6. The Ledger lock is released before return archival, independent-floor update
   and complete postchecks. The original dispatched flag and ACK/error survive
   every later source, role, floor or archive failure.

The immutable-window helpers only tighten an already current source scope.
They do not reread revocation state or replace current owner admission. The
same scope still performs the actual current checks; there is no global atomic
transaction across independent external administrators.

The generic Frozen check now completes full source I/O before its final role
verification, followed by actual Memory and immutable window checks. The
publication path additionally checks the real Artifact's exact time windows
at its own final dispatch boundary.

## Frozen engineering verification

One new test creates real ordinary namespace, Memory and Artifact owners,
imports one existing historical public body, and signs an actual short-lived
conditional Dataset. Inside the held role scope it waits past the original
Observer expiry using the actual protected clock. The final gate must refuse
the effect, leave the dispatch counter zero and preserve the earlier freeze
receipt and authored-root publication. It also exercises the exact original
Replay expiry as a pure boundary check. No signature is edited or renewed.

The old default Count API and wire are unchanged. The ten-file Tool producer,
its stored artifacts, the new thirteen-file read-only consumer, reserved
cohorts and old calibration are unchanged. This source phase executes no Rust
test, child, tool request or neural forward. Root owns the independent scoped
gate and formatting; this packet remains PRETEST until that gate completes.
