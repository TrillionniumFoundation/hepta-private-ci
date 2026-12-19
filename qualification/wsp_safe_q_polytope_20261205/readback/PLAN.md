# Read-only evidence closure after the fixed TRAIN64 safe-action result

This collection performs no model forward, fitting, sampling, candidate choice,
Runtime tool call, or live modification. It inventories the already completed
compiler, native reader, and isolated full-owner directories, using descriptor
hashes with metadata stability checks. Large request/response streams stay on ROG.

It derives all 79 actual changed binary64 words from the original trained model
and the one frozen candidate. It verifies the 147-word Q allowlist, protects all
other 4,177 words, checks the exact displacement budgets, and reconstructs the
candidate JSON from the original plus the complete patch. It retains the full
owner's exact candidate and inverse manifests and verifies their original pins.
This is readback of retained files, not another behavior experiment.

The plan and collection source are sealed before one create-only invocation.
The fixed input identities are the compiler, native, and owner RESULT files,
true-trained 608e model, and the accepted 325a candidate. Every source/output file
under the three completed experiment roots is hashed; the paths and metadata are
checked again after collection. The manifest is a snapshot of those retained
directories, not an assertion about unobserved external storage or power loss.

Resource limits: one CPU, 512 MiB address space, 120 CPU seconds, 150 wall seconds,
180 seconds outer supervisor allowance; at most 2,000 files and 2 GiB input bytes.
At least 32 MiB free disk is required before collection output. Outputs are only
compact JSON and two pre-existing small artifact manifests. No raw graph is copied.
