# Actual tensor-derived feedback gain gate V1

All eight newly registered Rust controls passed on their first actual nextest
attempt, bound to tested commit 7ef1165d13a4c8fc3bc5b7d157eb06e420fcef61.
The actual codex-hepta-neuron implementation parses immutable HMCELL3 tensors,
derives the registered complete feedback gain family, and invokes the native
common-weighted-gain profile. No Memory prediction or Cell trajectory ran.

## Actual work

| Method | Entered | Returned | Accepted | Refused |
|---|---:|---:|---:|---:|
| HMCELL3 artifact decode | 12 | 12 | 12 | 0 |
| Complete feedback gain derivation | 14 | 14 | 6 | 8 |
| Common weighted profile constructor | 7 | 7 | 7 | 0 |
| Complete matrix check | 97 | 97 | 96 | 1 |

The original logs contain 260 entry/return records and eight summaries.
The nested calls are paired by their actual method stack and sequence.
JUnit contains exactly eight successful required cases, with no retry.
The 313 old tests outside the filter were skipped, not executed.
Unknown call tails, predictions, HIA calls, live feedback trajectories,
risk operations and extra outer gate attempts are all zero.

The controls cover actual four-head tensors, state-dependent routing terms,
independent gain and numerical-noise refusals, domain/profile preconditions,
borrowed artifact and copied coefficient binding, three complete head
endpoints, and conservative integer rounding at a continuous gain boundary.
E08 retains its expected exact first-row refusal: the rounded row product
exceeds the common-profile limit by Q in Q48 units. No threshold was relaxed.

The sole gate job is 1a2be2eae08-49c7-c12b; its owned command PID is 41171.
Original FINISH SHA256:
0c51faad56ece9a63be829126301ad6912f2c9055d5378114fcdf71bf8ee915e.
Independent readback SHA256:
94fb84f2a64d849dfc05d71d1c7d9573941012883528579cca221c98eed0a9ff.

## Costs and exact source

The whole build/test command took 46.662738958 s wall, 48.549609 s user CPU
and 2.614097 s system CPU. Nextest's 0.087 s is a nested test phase; it is
not the complete cost and is not additive to that cost.
No training-speed or predictive-quality conclusion follows from this gate.

Scoped Clippy ran in a separate copy: 9.440369375 s wall, 9.902194 s user CPU
and 1.213855 s system CPU. It changed zero files. It retained one
needless_range_loop warning, also reported as the duplicate lib-test warning.
This is not a warning-free result. Stock scoped formatting took 0.555494791 s
wall, 0.191223 s user CPU and 0.286920 s system CPU, with zero source changes.
Neither post-test command executed a numerical control.

The freeze binds 223 complete crate files, 23 repository inputs, five pinned
reused helpers/templates and six leaf configuration mappings. The original
source and tested leaf stayed unchanged. This exact source-bound leaf is
not claimed to be the later combined integration tree.

The actual tested executable is 4,334,368 bytes, SHA256
e7c512a06c845596e1987e1cf32528647b0bd31cd0134e6a2a291fe9c60b0d98.
All original Cargo metadata warnings, Clippy output and costs are retained.

## Original readback diagnostics

An initial UI helper tried to decode each binary-read chunk separately and
hit a UTF-8 character crossing a chunk boundary. Joining the unchanged bytes
before decoding corrected that reader; the independent full-file readback
then passed. This was not a native-control failure and caused no replay.
The reader note is retained. A later read-only job inventory command failed
because rg was absent from the remote default PATH; its original exit/logs
and the bounded Python inventory successor are also retained, with zero
model or native-control calls.

## Reconstructing the evidence

Concatenate FEEDBACK_GAIN_EXTRACTOR_ACTUAL_V1.zip.part01 and part02, in that
order as raw bytes. INDEX.json binds each part.
The complete FEEDBACK_GAIN_EXTRACTOR_ACTUAL_V1.zip is 4,728,412 bytes, SHA256
dfb333f519cc0d8b95e129d3a2aff0de9dddf9da271a470163bef407760bf2bc.

The ZIP contains 205 members: 204 original payloads and ARCHIVE_MANIFEST.json.
The manifest gives each original absolute path, byte count and SHA256.
Every member was compared byte-for-byte to its original and CRC-checked.
It retains the unchanged prospective source ZIP, complete original call
prefixes/JUnit/logs, actual executable, source-stage bundles/history,
owned-process costs, post-style records, readback and thirteen durable job
directories. The lossless 4 MiB transport split changes no original bytes.

## Mathematical and implementation boundary

The registered three-input map has independent value, feature and Memory
state reads. Its derived gain includes the state-dependent routing variation
before the sixteen-vertex convex-family argument. The actual tensor products
and outward-rounded matrix entries are computed inside Rust, not supplied
as caller assertions. The result borrows its exact artifact and binds copied
coefficients, anchor and profile. A native weight word Q denotes physical
weight 1; the physical error bound is not divided by Q a second time.

This closes a source-to-gain link for the registered finite operator profile.
It does not adopt an edited model into a live owner, train a model, authorize
source use, reserve statistical risk, establish utility, or establish growth
of a foundation model. Online head adoption, actual old-version dispatch and
full state lineage remain separate owner obligations.
