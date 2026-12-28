# Actual native common-weighted-gain gate V1

All 12 newly registered Rust controls passed on their first actual nextest
attempt, bound to tested commit 69a2dc90e58aba62cfd7b10874afd236c9080d7e.
This was the actual new codex-hepta-neuron implementation in a source-bound
three-crate leaf, not a separate reference matrix program.

## Actual work

| Method | Entered | Returned | Accepted | Refused |
|---|---:|---:|---:|---:|
| Profile constructor | 17 | 17 | 12 | 5 |
| Complete matrix check | 22 | 22 | 14 | 8 |

The original logs contain 78 entry/return records and 12 summaries.
JUnit has exactly 12 successful required cases, with no retry.
The 301 old tests outside the filter were skipped, not executed.
Unknown call tails, Memory predictions, live Cell trajectories, HIA calls,
risk operations and extra outer gate attempts are all zero.

The controls include equality and a one-word excess, nonuniform weights,
switching to another norm, zero kappa, target/dimension/shape rejection,
wide products, actual u128 sum overflow, a birth-matrix ramp and borrowed
input binding. ProductOverflow, LimitOverflow and ShapeOverflow are
unreachable under the current types/cap and are not claimed as covered.

The sole gate job is 1a2be0f7ef3-49c7-bd1b; the exact owned command PID is 87485.
Its directory is hcsn-runs/native-weighted-gain-run-v1/gate-v1.
Original FINISH SHA256:
62f7c536a197458c4e2eed8caa144cf6d59a9b9d3cd0a23d657027ffae039b10.

## Cost and original source

The whole build/test command took 31.039851584 s wall, 48.517733 s user CPU,
and 2.205751 s system CPU. Nextest's 0.105 s is a nested test phase, not the
whole cost and not additive to it. No training-speed conclusion is drawn.

Scoped Clippy ran in a separate copy: 9.889113958 s wall, 9.145743 s user CPU,
1.364034 s system CPU. It changed zero files. Stock scoped formatting then
took 0.430301833 s wall; the original source and tested leaf stayed unchanged.
Neither post-test command executed a control.

The source freeze binds 220 complete crate files, 22 repository inputs,
5 pinned reused helpers/templates and 6 leaf-configuration mappings.
This exact tested tree is not claimed identical to the later integration tree.
Original scoped Cargo metadata warnings and all Clippy output are retained.

The actual executable is 4,311,968 bytes, SHA256
24a80fbf578ce1e89075a5a93783d66ad5ec058aea998cb8f105c13ed1b3e29e.
Independent raw-byte readback, with no experiment replay, has SHA256
44ace70b2f30a55a9325f2a77f98a23d51c22f32a64f4b5b3f96654204a01d18.
The unexecuted first readback-script draft and its corrected executed V2
are both retained.

## Reconstructing the complete evidence

Concatenate NATIVE_WEIGHTED_GAIN_ACTUAL_V1.zip.part01 and part02 in that
order as raw bytes. INDEX.json binds each part.
The resulting NATIVE_WEIGHTED_GAIN_ACTUAL_V1.zip must be 4,608,067 bytes,
SHA256 cf92c7c8c6a3564bae3163c8c48ccf432315996564acb4d1f1bea75eb8b91d20.

The ZIP has 164 members: 163 original payloads and ARCHIVE_MANIFEST.json.
The manifest gives every original absolute path, byte count and SHA256.
All members were compared byte-for-byte with originals and CRC-checked.
It includes the unchanged prospective source ZIP, actual binary, complete
raw logs/JUnit/call prefixes, source-stage history, owned-process costs,
post-style records, independent readback, ten durable job directories,
and collection scripts. The 4 MiB transport split changes no original bytes.

## Claim boundary

The API checks exact nonnegative Q24 matrices against one immutable positive
weight vector using checked u128 arithmetic. Reports borrow their exact inputs.
The caller must still derive a complete-map gain on the invariant domain and
bind it to the operator actually used. It grants no source, owner, learning,
utility or reward permission. The next separate extractor work includes actual
HMCELL3 tensors and state-dependent route-variation/quantization terms; it is
not represented as executed by these 12 controls.
