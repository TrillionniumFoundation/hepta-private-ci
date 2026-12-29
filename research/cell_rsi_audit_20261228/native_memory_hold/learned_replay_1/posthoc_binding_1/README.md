# Bind learned decisions, raw native state, and retrieval targets

This later saved-byte check binds the independent reconstructed-stream receipt
`memory_hold/replay/EPISODE_LAYOUT.json` to the existing native replay result.
It changes neither the original source/model/evaluation seals nor the native
FREEZE, RESULT, public manifest or first file list. It executes no native call,
retraining or new test stream.

All 50,084 model-side records are compared against the separately retained
native requests and returns. Each input word and actual output agrees exactly.
Model/freeze identities, chunk identities, profile counts and input identities
match; every episode's reset and final state are checked from native bytes.
The reconstruction receipt has SHA256
`d40762bbc879fda83357f14b76f1fb16604020e73cb185619d129c0ac19c360c`.
The reconstruction verifier's source hash is checked as well.

All eight selected clean-profile episodes store the legitimate queried payload.
In the selected corrupted-marker profile, two of four episodes store a payload
that differs from the legitimate target, and their native states still match
the model-side states exactly. This explicitly preserves the negative result:
exact memory storage does not authenticate a marker or undo a wrong write.
These subset counts are not estimates for the entire evaluation population.

`RESULT.json` includes the selected native final words, signed payloads and
legitimate targets, with identities for both upstream receipts and this binding
program. Its own public file list is separate from the earlier learned replay
list. The upstream peer owns publication of the original model, raw decision
chunks, reconstruction verifier and reconstruction receipt.
