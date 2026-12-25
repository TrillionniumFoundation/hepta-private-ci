# Cargo target provenance

The Linux qualifier owns each Cargo target from before its first write through
its final input and product checks. Default and native modes use separate
directories. CI runs its original Linux sandbox command through the default
guard before the owner qualifier reuses that directory. If that sandbox command
fails, its claim and report remain failed, and independent owners use another
empty default target. The combined gate still requires the sandbox result.

An origin binds the canonical checkout path, clean Git commit/tree, every
tracked file's actual bytes and executable mode, and both Git link text and
followed source-symlink bytes. Checks do not use Git's mtime cache. Cargo.lock,
Rust/Bazel locks and every helper are included. The canonical path matters
because CARGO_MANIFEST_DIR can be compiled into products.

Compiler/sysroot/tool bytes, Cargo configuration files and selected build
environment values, consumer mode and native inputs are separate bindings.
Native mode re-admits the complete current locked archive/link set. Its stable
identity uses compiler, lock, mode and archive bytes, so a new independently
admitted preparation receipt with identical archives can reuse a native target.
Every run still binds and rechecks its exact native receipt/input bytes.
Wrapper code and policy semantics enter the reusable identity. Only the known
receipt root, generated profile locations and nextest output store are normalized;
their complete actual files are still bound and checked within each run.

A sibling advisory file lock serializes cooperating qualifiers. Origin and
active-claim records are atomically written under that lock. Unknown nonempty
targets are rejected before provenance metadata is written inside them.
Interrupted or failed claims are never adopted automatically.

Completion rechecks source/configuration/native inputs and freezes all target
file bytes, link text and executable modes. HIA build-script dep-info must name
the current literal helper closure (seven independent-crate files, nine bridge
files), and the executed build-script alias must match the compiled binary.
The observed cached helper omitted cargo_native_elf_remainders.rs. Reuse also
checks the complete previous target inventory before another Cargo command.

Failures retain their claim and diagnostic report. Preserve the failed target
as evidence and choose a new empty directory for a new attempt. Default sandbox
evidence cannot be relabelled as native qualification.

Matrix admission checks transported provenance against current source bytes,
the recorded compiler, actual dep-info text and the native build.json archives.
It retains the qualifier's existing scope, without claiming whole-product
qualification.

This is provenance for cooperating runs, not authentication against an owner
able to replace source, target and receipts together. It uses Cargo's existing
locked dependency acquisition contract; current dep-info cannot reconstruct an
unknown populated target's historical compilation.
