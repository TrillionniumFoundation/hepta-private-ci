# Reconstructing the already used schedule exclusion set

The confirmation design requires excluding the original 3,796 known schedule
fingerprints, the 80 original selection and 80 original confirmation schedules,
and the later 160 schedules used by the score-distillation experiment.

The two public frozen-world files and original protocol already establish a union
of 3,956. The score-distillation archive itself was not a new unused test. Its
public entropy, model seal, exact sampler, original generation function and output
digest allow a metadata-only byte reconstruction.

rebuild_history.py authenticates nine public files from immutable source commits.
It loads the original metadata data contract, and compiles only the original
public_world and make_cases function definitions. It never executes the earlier
training, evaluation or main entrypoints. The old entropy bytes are reused; there
is no new entropy call.

The reconstructed old WORLDS.json must have exactly 172,338 bytes and original
SHA256 5e05f88611f84f331714896acea63edced4e099696d60d4c75e11da8658742a4.
Its 160 distinct fingerprints must also be disjoint from the previous union.
Only then can the 4,116-fingerprint exclusion set be used by a subsequent new
confirmation phase.

The read-only bounded CI publishes only the aggregate provenance/cost receipt.
Working metadata and its hash set remain reconstructible from this exact source.
A successful replay closes this study's known-history exclusion; it does not
claim exhaustive knowledge of every other repository or make old schedules fresh.
It reads no checkpoint, graph, hidden cache, neural score or quality outcome.
New cohort sealing and new-world confirmation remain separate pending phases.
