# Native Rust validation

Normal runtime job `1a28d8cefa4-774e-7f90` checked out commit
`128d50e7969cc729032b5f777a6247a9b5e77e66` and exact tree
`6d415d3d81a37c9314339eb02f550dbff3a9c7e7` in an isolated Mac task directory.
Missing promised Git blobs were recovered with their original object identities;
the source revision was not substituted. Existing worktrees were not changed.

`just test --locked -p codex-hepta-ndu` passed **181 tests across eight binaries**,
with zero skipped tests. The complete build and test command took 40.234835125
seconds; the nextest execution summary reports 0.798 seconds. These are observed
durations for this host and warm dependency cache, not clean-build benchmarks.

`just fix --locked -p codex-hepta-ndu` passed and produced an empty source diff.
`just fmt --base b87a300e4df3072c9e3914b9ce87a90eff96ac7d` passed. Its retained
diff changes four completion-related files: whitespace, trailing commas, and
rustfmt wrapping of test expression bodies. The root reviewer checked and applied
that diff. Tests were not repeated after formatting-only changes, following the
repository instructions. Cargo.lock was identical before and after the run.

The receipt, normal process status, and stdout/stderr files are originals with
retained byte lengths and SHA-256 values. ROOT_REVIEW.json records the relation
between tested and formatted source, plus two earlier pre-compilation retrieval
failures. Those earlier attempts ran no tests.

The result covers the NDU crate, including completion-aware solver and owner
integration tests. It is not a whole-workspace CI pass or a neural generation
quality result. Rust integration media digests are fixtures, not natural model
outputs.
