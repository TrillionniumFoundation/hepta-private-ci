# Reproducing the stored quadratic audit

The Library ZIP contains the original binary input files. In this Git directory, RETAINED_INPUT_BYTES.json contains the exact bytes of all 12 inputs as hexadecimal, together with size and SHA-256. Decode each entry into a new private input directory and verify its size and digest against the unchanged original PROTOCOL.json. Reject absolute paths, parent components, duplicate names, and pre-existing destinations.

Preserve PROTOCOL.json and RESULT.json. Make a separate protocol copy that changes only input_root and output_root to fresh absolute paths; add a separate relocation provenance record identifying the original protocol digest. The auditor requires the protocol status and source digest to remain unchanged. Compute the relocated protocol SHA-256 and invoke the unchanged exact_qp_audit.py with --protocol and --protocol-sha. The output directory must not exist.

The exact candidate norms/objectives, leading principal minors, optimality bounds, and comparison rationals should match RESULT.json. Runtime details, timing, path identities, and protocol digest belong to the new reproduction and will differ. Do not overwrite the original execution. No model fitting or inference is needed. This reproduction instruction was prepared after the retained execution; no second audit was run for publication.

The original DELIVERY_MANIFEST.json describes the complete Library ZIP before its manifest was added, not the paths of this text-only Git export. PUBLIC_MANIFEST.json separately covers this Git export. Binary input bytes are not rounded or reserialized.
