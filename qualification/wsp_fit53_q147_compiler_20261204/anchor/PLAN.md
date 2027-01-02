# Recovered trained checkpoint: fixed six-cell native anchor

This is a provenance correction and retrospective mechanism study, not a fresh
holdout and not another candidate selection. The previously frozen input
`d64fe724e54a73aed5ae4bb638e8b2f0ffd2168668016b038cfd57d5b72b8f0c`
is a derived fit53 checkpoint: it differs from recovered training-final
`608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937`
in all 147 continuation-Q affine words. All other model fields are identical.
Earlier plans and results keep their original bytes and labels. Publications
must explain that their `original` label means the frozen derived input.

Before running any newly recovered-checkpoint policy evaluation, freeze the
following six cells: three Q heads (trained, derived, previously compiled)
crossed with two Belief heads (trained, previously compiled 12-word edit).
Keep the encoder, stored transition and confusion tables, all other fields,
existing two public schedules, native executable, and all-state guard fixed.
No coefficient is fitted, tuned, interpolated, selected, or discarded.

Each cell is compared to the actual trained checkpoint using the already
qualified native reader. This is six native reader invocations and 4,752
returned state rows. Keep every complete single-world result even when the
cohort guard refuses early. Report the exact arithmetic mean of the two root
gain intervals only as a diagnostic; it never overrides a retention refusal.
Check fixed state identities, branch law, endpoint-law intervals, all candidate
actions, input hashes, and complete non-network equality across all six cells.
The existing combined target actions must still match in every native state.

The frozen stored transition and confusion tables describe the learned-model
environment. This experiment does not authenticate the independent benchmark
truth law, the decoder's population law, or a market law. No owner artifact,
active model, live service, or training process is modified.

Cap execution at one CPU, 1 GiB, 180 seconds, with at most 45 seconds for each
reader invocation. Preserve failure output and completed prefixes. Do not
change the candidate or repeat the experiment to improve its result.
