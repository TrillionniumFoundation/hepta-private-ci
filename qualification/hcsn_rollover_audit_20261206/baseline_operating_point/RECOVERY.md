# Recovery provenance

The diagnostic ran successfully on the current executor at
2026-12-07T00:26:23.668988Z. The original command's complete stdout retained
the JSON result. A later executor reconnect erased its temporary directory.
The source and JSON were reconstructed here from those retained tool messages;
the source SHA256 was checked against the hash recorded in the original JSON.
The JSON values and measured elapsed time are recovered observations, not a
new execution. No original whole-file JSON SHA256 had been recorded before
the reconnect, so this document does not claim a verified byte-for-byte JSON
restoration beyond the retained complete structured output.
