# Current API port of the 2026-11-30 Krylov supplement

This directory preserves the historical supplement from commit
aa836fb4cc80df9f251db92d95a991a4744e91e4. Its manifests, measured results,
protocol, source maps, helper scripts and evidence archive remain byte-for-byte
historical records. They describe the recorded source and input pins, not the
current repository.

The five Rust example files preserve that supplement's ridge/CG/PCG experiment
and its three analytic solver regression tests. The current API port adds two
fields to IdentityPixels::encode: request_id is copied from the actual request,
and generation is copied from the same request. SharedEncoderOutputV1 now
requires both fields and validates them against the request. The encoder,
input and feature digests, feature vector, solver equations, search ranges,
quality checks and all original test assertions remain unchanged.

The old source-map and delivery hashes still bind the original example files.
In particular, they do not describe the two added fields in the current
fixture. The historical build and run scripts intentionally retain their
exact source, protocol, artifact, input and CPU checks. A hash rejection against
the current port is expected; changing a recorded hash would not create a new
qualification. Reproducing the historical measurement requires the recorded
historical source and inputs.

The archived 159-test result and the measured ELF belong to the recorded
historical source before its final fix/fmt step. No tests, build or benchmark
were recorded after that final formatting step. These records do not certify
the current library, this API port, a different platform, or a new benchmark.
The public, previously selected data split is supplemental evidence; it is not
a blind generalization result or a production performance guarantee.

The current port is awaiting its own source-bound checks. Its planned scope is
normal fix/fmt, all-target strict checking for hepta-neuron, and a fresh complete
inventory and execution of the example's three solver tests, using the existing
test budget, two test threads and zero retries. No benchmark, training run,
current whole-library pass, or external product activation is claimed here.
