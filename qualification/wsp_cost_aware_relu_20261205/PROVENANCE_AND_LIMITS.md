# Provenance, chronology and qualification boundaries

All dates below are retained UTC execution timestamps, not estimates of how
long the overall user task has been running.

The fixed inputs predate the compiler: original trained model `608e4f54...`,
the normalized reference packet `776d8403...`, TRAIN world 0003, and its
existing all-state graph. Original State 6 and its earlier two-cost conflict
were selected before this construction. The plan does not draw a fresh world
or use a blind result to select this State.

Two prior read-only jobs inspected the schema and legal successor closure:
`1a244e6bf2b-e37d-decf` and `1a244e96e49-e37d-dee3`. They performed no new
policy optimization or forward. Their complete retained observations are in
`retained/producer/PREFLIGHT.json`.

The exact producer source and plan were frozen before the following jobs:

| Job | Role | Actual outcome |
|---|---|---|
| `1a244fc55db-e37d-df6e` | Create-only source staging | Success; no science |
| `1a244fca857-e37d-df70` | One exact CPWL construction | Success; 62/62 |
| `1a245001f22-e37d-df82` | Create-only independent-source staging | Success; no science |
| `1a245009534-e37d-df86` | One independent certificate check | Success; 49,157 checks |
| `1a24501ae6f-e37d-df8d` | Read-only evidence packaging | Success; no optimization |

Both scientific jobs have authoritative exit-zero, output-complete and durable
terminal receipts. The exact constructor ran from 06:55:39.367780 to
06:55:39.552889 on 2026-12-05. The independent method seal records 06:56:47 UTC
and says its author had not read the new result. Its plan and implementation
were reviewed before its single certificate execution. Full tool receipts
are preserved rather than inferred from an output file's existence.

The producer's fixed resource caps were 120 CPU seconds, 150 scientific wall
seconds plus 20 cleanup seconds, one CPU, 1 GiB, 64 MiB owned artifacts,
8,192 segments per curve, 250,000 generated segments, one million candidate
intervals, and 4,096 bits per retained rational. Actual admission reported
one CPU and the expected memory limit. Peak RSS was approximately 34.7 MiB.
The rational-bit gate applies to retained values; it does not assert that
every temporary integer product or comparison had a separate 4,096-bit gate.
No cap was raised and no truncated construction was called complete.

The readback archive has SHA-256
`e6f81f8932c92b1d2686e23b4cbbcbfa69603049e05ea92752425208d376058e`,
84,718 compressed bytes, and 85 original members totaling 431,110 bytes.
All members and both transport chunks were verified. `retained/MANIFEST.json`
preserves the original remote paths and hashes. The archive itself need not
be committed because its complete original members and manifest are here.
Two concurrent file-info reads initially received an SSH connection-close
error; those read failures are in the producer receipts. They did not cause a
new science invocation. The subsequent version-bound archive read completed.

The portable verifier was written after the result and is labeled accordingly.
It reuses the frozen independent exact arithmetic kernel, checks the published
62-State graph and all curves/network coefficients, and omits the original
312-State and historical finite-point provenance replay. Its result must not
be counted as another prospective independent method. The original stronger
independent execution remains preserved, including its complete consumed-file
hashes and explicit checker SHA.

This work edits zero words in the original 4,324-word neural network. It
constructs a new rational architecture with a richer authenticated input.
There is no observed F64 evaluation of the constructed network in this scope,
no native owner transaction for it, no automatic production adoption, no
original-model gradient comparison for the new architecture, and no held-out
generalization claim. Earlier failures of fixed-head policies are not erased
or converted into successful new-data qualification by this result.
