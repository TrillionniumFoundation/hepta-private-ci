# Paired pure-supervised proposal control

This snapshot was prepared and reviewed without reading the S32 scientific
content, CE or acceptance results. The original four-arm S32 run has completed;
its execution and resource status alone was available during this preparation.

The two arms compare supervised_gated and supervised_ungated against the matching
S32 joint arms. Both retain the same 32 cached-head steps. The last step uses
fixed-mu full-state direct supervision, with adapter/flow/head gradients and an
exactly zero policy gradient. The gated arm still uses the common NDU CE and
content acceptance rule. Pure supervision describes proposal training only.

Root reviewed the model, worker and parent changes, checked all five Git blob
identities and SHA-256 values, parsed all eight Python sources, and confirmed
unchanged input/runtime/resource identities. A second reviewer independently
checked the identical 3962-byte cached-head prefix and the 43/7/1 path-count
identity without reading S32 results or importing Torch.

The parent checks actual checkpoint policy bytes, candidate and selected chains,
32-step traces, zero policy derivative records, fixed work and the exact 245-file
output namespace. Data-only fixture checks are identified as fixtures. These
checks do not predeclare a successful scientific run or positive effect.

The normal runtime request uses a fresh task, the same fixed bank and environment,
one CPU, 1 GiB, 480/481 CPU seconds and 600 wall seconds. It runs after the original
S32 process terminates, avoiding deliberate competition for the same pinned CPU.
This is a nominal per-arm update-budget comparison, not an exact compute match;
two-arm total time must not be compared with four-arm total time as a speedup.
