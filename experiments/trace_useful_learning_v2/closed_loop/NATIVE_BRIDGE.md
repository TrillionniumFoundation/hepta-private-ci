# Archived simulator rows through the native ridge fitter

`native_bridge.py` tests whether the existing Rust research caller can reproduce
the actual fitted parameters from the closed-loop study. It invokes
`codex-rs/hepta-neuron/examples/head_ridge_fit.rs`; it does not substitute a Python
solver for the native call or create a Memory Replay permission.

The bridge first runs the independent `verify.py` over the complete archived study.
It then reconstructs all 100 fits: the base and four candidates for each of 20 seeds.
Each fit uses the archived actual parent, accumulated observed training rows, five
one-hot features, two observed expert-action targets, and lambda=1 with bias
regularization. Source rows have stable identities derived from simulator
seed/role/round/episode/step. Repacking or repartitioning a row preserves its identity;
the retained mapping also binds its raw source file, row content and numerical row.

For each fit, the bridge calls the native binary once with pooled rows and once
with four disjoint row shards. It requires exact equality of the full native JSON
outputs, exact equality to the archived Q24 action parameters and an independently
recomputed complete Q72 normal residual. It checks that the value/uncertainty rows
remain unchanged. Two actual native rejection controls cover duplicate source rows
and an out-of-range target. Every fit request and raw result, including failed results, remains in
the fresh output directory.

Native parameter layout is action-major, followed by value and uncertainty rows;
the simulator's layout is feature-major with a final bias row. The bridge explicitly
transposes that layout. The native research fitter retains its input generation.
It uses `native_source_generation = simulator_parent_generation + 1`, allowing the
simulator's initial generation zero to be represented, and does not claim that a
successor artifact was published or installed. Parameter equality entails equal
action choices for the simulator's five possible feature vectors. Simulator rollout
verification remains the independent Python reference; this is not a native online
environment, native inference latency or production installation benchmark.

From `codex-rs`, build the existing caller with the original locked dependencies:

```sh
cargo build --locked -p codex-hepta-neuron --example head_ridge_fit
```

Then, from this directory:

```sh
python -m unittest test_native_bridge.py
python native_bridge.py /absolute/path/to/closed-loop-evidence \
  --binary /absolute/path/to/head_ridge_fit \
  --output /absolute/path/to/new-native-evidence
```

The script needs only Python's standard library and the actual native binary.
`verify.py` must be its independently reviewed sibling. Existing output directories
are rejected. Binary, bridge, verifier and source-protocol hashes identify the run.
Cold subprocess timings include input JSON serialization, process startup, native
parsing, moment accumulation, ridge solving, output serialization, transport and
process exit. They exclude source loading, row preparation, gzip archive writes,
independent simulator verification and output checks. Those input preparation and
independent verification times are recorded separately, as is the full bridge wall
time. Build and binary transfer happen outside that wall time and are recorded in
separate build provenance. These are not comparable to the simulator's in-process
NumPy solve times as a training-speed benchmark.

This closes a bounded numerical interoperability question only when the actual run
passes. The source records here come from a public synthetic environment. The real
capture-to-Replay-grant-to-feature/target connection remains the owner integration
described in [THEORY.md](../THEORY.md). Signed source relations, current permissions,
independent usefulness evaluation, model installation and reward entitlement are
not established by this bridge.

## Recorded desktop execution

The retained [native evidence](native_evidence/README.md) reports 100 fits, 202
actual Rust calls, exact Q24/Q72 agreement and pooled/four-shard parity. The
56,320 rows are cumulative row occurrences across fit inputs, not independent
source observations. The complete 12-test Python suite also passed.

The binary was built from research commit
69be5a4083944f4bed5c1cc6077933b006afd23b in an isolated three-crate workspace.
All 27 resolved package versions, sources and checksums match their entries in
the original 1,525-package lock. The reduced lock removes unused packages;
this is a functional component build, not whole-workspace CI. Source identities,
the exact workspace/lock, compiler and logs are retained under
[native_evidence/build](native_evidence/build/).

The newly retained desktop simulation took 3.097139 seconds inside the driver.
The bridge took 10.945511 seconds, including 2.113001 seconds of independent
verification and 4.131269 seconds of input preparation. Its 202 native calls
totaled 2.560746 seconds; this timing is not a BP speed comparison. Full costs,
the initial missing-threadpoolctl failure and the separate cloud interruption
record remain under [native_evidence/execution](native_evidence/execution/).
