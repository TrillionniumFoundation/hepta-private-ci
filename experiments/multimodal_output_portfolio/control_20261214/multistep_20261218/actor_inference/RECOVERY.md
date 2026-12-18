# Executor-reset recovery and renewed publication

The execution filesystem reset before the actor changes were published. The original scientific training results remained available in GitHub at `5afd2fe925a9c8adcd8b3fb5d472fd6b39439caa` on `research/ndu-recursive-multistep-20261218-81f0`; their `RESULTS.json` SHA256 is still `936c5d4878d04b7fed983f99991c3194936d20dfd57937f8cef3a56f00e0eb1b`. Recovery uses that published result and does not retrain any policy.

## Lost local identities

- Previous local source-freeze commit: `846372d20de67a0abdee19c632d1a72809e64ee6`.
- Previous local verification/report commit: `3dfcba1913800cf4637c826c711ef91a64c3c358`.
- Previously observed verification receipt SHA256: `dc61b7fda6fc4271122c9b3338f43caad1ad491aeaf603f1359b914896b65671`.

Those commits were not pushed before the reset and are not presented as available GitHub evidence. The old complete receipt file is no longer available. Retained conversation tool output recorded PASS with 49,152 positive-step points, maximum probability difference `3.219646771412954e-15`, zero greedy mismatches, 12,288 forced-emission points, 384 invalid-input rejections and 30 altered-artifact rejections. This paragraph is a recovery log, not a replacement receipt or a newly executed result. The prior timing is not reused as current timing.

## Reconstructed byte identities

The source text was reconstructed from retained tool arguments. The three Python modules and protocol match their previously recorded SHA256 exactly:

| File | SHA256 |
|---|---|
| actor.py | `873397b123f37ee47c56c7cb6808cef39702bfe2d3b3d307f68e3dd97870a4c0` |
| export.py | `87487f7b34a5ec93156495e381ec19b6e03e6822c4d221f35ca2dc828f415d1c` |
| verify.py | `f606b61b95baa4bcd5f90f49a16839aa8478d28b906fd036a1ee24747de0297b` |
| PROTOCOL.json | `d3b41d635bfd6eda05c5db88a5c64167a4b7fb890a22c79185960389c7f5fb7e` |
| INDEX.json | `35da977367729951425df0418f2d8467ba2aaf76760cb5745ea8d85a5aded7f7` |

All six parameter JSON artifacts are mechanically exported from the unchanged published training result, and their complete file hashes match the original index. The original README source is restored. No old `VERIFICATION.json` or old result report is reconstructed from partial logs.

## Renewed freeze and verification

At preparation time, the recovered source/protocol/parameter tree is awaiting a new durable GitHub source commit. Its content identity is the index hash above plus the individual source/artifact hashes; lost local commit IDs are not reused. The new published source commit will be fetched and checked locally **before** running `verify.py` again. The new receipt will record that actual published commit as `execution_commit`, along with fresh runtime and timing. The published commit identity and new receipt hash will be added here when available.

This recovery changes neither the registered 581-parameter model class, the six final parameter vectors, the finite joint-CE scientific study, the 49,152-point comparison contract, nor the previously registered rejection rules. It replaces an unavailable local proof artifact with a new, separately identified verification after durable source publication.
