# Replaying the original editing evidence

The original process receipt is retained at its original path in published
commit **6f9c1d5adba582098378573a56cee66a112c15ec**, tree
**a631a7f6830d77f69c54febe7145b5ed51d3e1d8**, in
[TrillionniumFoundation/hepta-private-ci](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/6f9c1d5adba582098378573a56cee66a112c15ec).
Its active-tree copy is retired to satisfy the unchanged document path rule.
Its 732 original bytes still have SHA-256
**341dab5a675954d781987cc0b559a0bf7fdef1184a4ea801dfef487a98337a99**.

Current navigation for the unchanged historical narrative and receipt:

- [Original RESULT_ZH.md at the fixed commit](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6f9c1d5adba582098378573a56cee66a112c15ec/research/hcsn_continuation_20261228/editing/RESULT_ZH.md).
- [Original process receipt at the fixed commit](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6f9c1d5adba582098378573a56cee66a112c15ec/research/hcsn_continuation_20261228/editing/results/pocket4_v1/QUALIFICATION_STATUS.json).

Read the old report's relative links in that fixed historical tree or the
materialized snapshot. Its active-tree copy is preserved as original scientific
text, not rewritten navigation; its old status link is no longer a live-tree
location. This page is the current navigation version. It explicitly replaces
that interpretation without changing the original report or manifest hashes.

## Policy and the revised storage route

docs/DEVELOPMENT.md section 2 says: "Git history and immutable content-addressed
external evidence preserve provenance." It also protects code-consumed artifacts
and prohibits historical status paths in the active tree. The corresponding
DOCUMENT_SYSTEM.json preservePolicy.deletedPathMustNotBeCodeConsumed prevents
simply deleting a file while leaving a live consumer pointed at it.

The earlier cell_rsi_audit_20261228/validation/DOCUMENT_GATE_BASELINE.md proposed
a separate external archive and a new materialization contract. Those steps were
a proposed route, not additional canonical requirements. This implementation uses
the already-published fixed Git commit as the immutable historical source. It
does not require a duplicate archive or upload, and it does not replace a missing
Git object with an active-tree copy. No canonical rule, whitelist, original
publication manifest, source-lock document or scientific result is changed.

docs/evidence/INDEX.json externalReceiptPolicy requires exact commit/tree/
workflow/run/job/artifact binding for external execution receipts, disallows
future timestamps and requires expiry for dynamic evidence. Replaying old bytes
does not issue such a receipt or upgrade the old process log into one. The
original execution claims keep their original scope; the new result is a
historical source-and-saved-data replay. It is not current-source qualification,
runtime admission, release evidence or a new model/native experiment.

## Materialization and current entry points

tools/hcsn/editing_evidence_archive.py reads exact regular Git blobs with replace
objects disabled, lazy fetching disabled and all transport protocols denied. It
pins the commit and tree above and both original publication-manifest SHA-256s.
It resolves 552 files (10,559,470 bytes): both original publication inventories,
the original crate/source maps, staging inputs and saved execution dependencies.
The generated capsule Cargo.toml keeps the original verifier's special handling;
it is never substituted for the production workspace manifest.

The resolver checks every size/hash, reconstructs the original paths only inside
a fresh temporary directory, invokes the unchanged historical verifier and checks
the reconstructed bytes again afterward. Temporary material is then removed.
The two current files are explicit facades; their hashes are reported separately
from the historical verifier hashes. An archived_evidence field makes this
source distinction explicit without removing original result fields.

The current producer still imports verify_collection.verify() with the same
signature. Before historical verification, the resolver verifies all 310 retained
producer/prior-evidence inputs against their original identities. It therefore
cannot silently validate archived arrays and then permit a changed current input
to pass the producer's precheck. Historical Rust crate identities are checked in
the snapshot, without claiming that current production sources have those hashes.

Use a fresh output file for either existing verifier entry:

~~~sh
python3 -B tools/hcsn/editing_continuation_20261228/verify_collection.py \
  --output /tmp/editing-collection-replay.json
python3 -B research/hcsn_continuation_20261228/editing/native_bridge/verify_native_collection.py \
  --output /tmp/editing-native-collection-replay.json
~~~

verify_collection.verify() and native verify(report) keep their caller APIs.
The collection CLI adds --output; its original default remains create-only and
will refuse to overwrite the existing historical collection result. Native CLI
arguments and its failure-report/exit behavior remain available.

Missing commit/tree/blob, nonregular members, unsafe paths, size/hash drift,
missing or changed retained inputs, and historical consumer failures are errors.
There is no network fallback. Obtain the exact commit and missing objects through
the repository owner's existing authorized Git access, or use an already complete
authorized clone; the source is the fixed repository/commit link above, never a
mutable branch name or an alleged equivalent artifact. The resolver does not
create objects or acquire credentials. Source availability is required for replay.

## Affected consumers and preserved limits

| Consumer | After migration |
|---|---|
| verify_collection.py::verify | Current facade; unchanged original verifier runs on the full historical snapshot, including the original status path. |
| native_bridge/verify_native_collection.py::verify | Current facade; unchanged original verifier checks the old 290-member manifest and complete native chain in that snapshot. |
| tools/.../native_bridge/produce.py::produce | Original source and API unchanged; its prior-evidence call uses the current facade and 310 current-input identity checks. Executing this producer still means new tiny model events and is not part of saved-byte replay. |
| native_bridge/review_saved_math.py::main | Original source/receipt unchanged; the native verifier checks its original binding. Its historical create-only output behavior is unchanged. |
| native_bridge/NATIVE_EXECUTION_SCRIPT.py | Historical ROG execution source retained unchanged; it is not a portable new execution command. |
| Both original publication manifests, frozen source maps, original README/RESULT links | Original bytes remain unchanged and refer to the original historical layout. View their linked receipt at the fixed commit or in materialized history. |

No model is instantiated or trained by either saved-evidence verification path.
The old 54/56/54 checks, 25 native-collection checks and their source/array/archive
identities remain the original predicates. A development document-gate pass is a
separate current-tree result and must not be substituted for these predicates.
