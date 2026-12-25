# Reuse scope for the unchanged independent interval verifier

This directory contains byte-identical verifier sources and SOURCE_SEAL.json originally frozen at 2026-12-05T05:06:08.694131+00:00 before v1 production. That historical seal's producer_head is the v1 source identity, not the v2 producer identity.

The v1 producer returned no candidate and its verifier recorded a missing-key failure with zero nodes. Those outcomes were known when v2 was declared. V2 uses a different predeclared positive-nullspace construction, source SHA256 45ad0ddd26aa05a54df13eb844231afe6613528d04bc6bb59e374802574877df, sealed at 2026-12-05T05:17:57.581438+00:00 before any v2 execution.

The unchanged verifier is reused for exactly one new v2 candidate in a fresh directory, under normalized_compression_v2/PROTOCOL.md. A new INPUT_CONTRACT.json must bind the unique v2 arrays SHA256 and the actual committed v2 producer head before this verification executes. Neither the old INPUT_CONTRACT nor old results are reused as new evidence. All precision, nodes, arithmetic, gates and scope limitations remain identical. This reuse is declared before v2 outcomes; it is not a claim that the historical v1 source seal pre-registered the new construction algorithm.
