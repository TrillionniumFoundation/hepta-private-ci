# Observed GoalError numerical repair: isolated native evidence

This record describes the numerical-repair stage published at
`e98dfdd9f74bbc25d63601eb73de0c7e9ab5fc8e`. The subsequent source-bound inference
stage also extends the math/storage test file; see `SOURCE_BOUND_SCOPE.md` for
its current identities and the larger, overlapping twelve-test validation.

Base: `ba31fbf3e0e0f63bb123a686159cf2077d76e068`. Changed production files:
`codex-rs/hepta-agentd/src/observed_goal_error_fit.rs` and
`codex-rs/hepta-agentd/src/observed_goal_error_math_tests.rs`.

The original positive-label binary loss added a tiny tail to a large logit,
then subtracted that logit; its residual separately used `sigmoid(logit) - 1`.
At logit +40, both became zero despite a representable tail. The label is actual
**GoalError**: a failed executed program, not success. The repair uses signed-margin
softplus and `-sigmoid(-logit)` for this label, retaining its original meaning.

## Actual result and scope

On the existing HeptaRuntime `rog` Linux host, Rust/Cargo 1.100.0 compiled the
complete original fit, model, wire and number modules plus original `hepta-types`
source in a small isolated workspace. No numerical replacement or mock model was
used. This is **library numerical isolation validation, not full Agentd or full CI**.

The original actual-fit regression failed: **5 passed, 1 failed**. The final
repaired binary passed **8/8**: two original mathematical tests, three new
mathematical/fit regressions, two original wire tests, and one printed paired-fit
diagnostic. The original cold-storage-owner test was excluded because it needs
the full Agentd graph; it remains unchanged in the production test file.

For the actual one-step fit with bias +40 and one feature of 1e10, the original
true-label loss and coefficient update were zero. The repaired loss was
`4.248354255291589e-18`, coefficient update `+4.248354255291589e-9`, and next loss
`1.506095883283224e-36`. The false-label, -40 pair had matching losses and the
opposite update. Tests also cover ordinary logits, both labels, finite extremes,
label symmetry, and representable tails through 700; true underflow at 1000 is allowed.

The first harness reused one target directory across two temporary workspaces;
its second build returned the old six-test binary. That attempted after result
is **invalid**, retained under `validation/after-*`, and not counted as a pass.
The successful correction used a new target directory, required a fresh artifact,
and ran the actual emitted eight-test binary. Its build took 3.952 seconds and
execution 0.024 seconds. Both Cargo locks, commands, absolute binary paths,
compiler versions, exact source archive, and raw failed/invalid/passing logs are
retained in `native-validation-evidence.tar.gz`.

Before ELF SHA-256: `2a0d695dee20b6fdffef4a777c05a17b8ce6dcb54e59d3e9a166e52ffa7d5dc3`.
Successful after ELF: `d3272b1d770734225cfc9450d385a72cb152df6193fade2d6e110734dbd29624`.

## Final formatting and source identity

After execution, required argument comments were added and the two files were
formatted on Rog with pinned Rust 1.96.0, rustfmt 1.9.0-stable, edition 2024,
`imports_granularity=Item,skip_children=true`; formatter and `--check` both exited 0.
The original stable-toolchain warning about the nightly import option is retained.
This was the repository's per-file formatter command, not a full `just fmt` run.

Final SHA-256 values:

- Fit: `ef352255efdb5c58fd0cbbce236daec24805348edf705c031ffa808b83161dbb`.
- Full math tests: `960ea716f74087568466cf448ee38a3a44b29e12f76ed385479404527eb246b5`.

The executed fit hash was `aa2a185c9321df91db9ac57e6cb81a2f1dc19aee028659886db7cca1320a9ffc`.
Mechanical comparison confirms unchanged fit tokens after removing comments and
whitespace; selected tests differ only by comments, whitespace, and one trailing
array comma. The excluded cold-storage test body is byte-identical to the base.
`mechanical-source-check.json` records this check. No post-format test execution
is claimed. Formatter commands, outputs, and final sources are in
`native-format-evidence.tar.gz`.

## Artifact hashes and limits

- Native archive: 101,685 bytes; SHA-256 `e70379e68348c3df44d53944c9979f3f4b3cf4f97e858eb87f19089d4f8f2905`.
- Formatter archive: 8,032 bytes; SHA-256 `45e577194fe1338a681166d0fec57a8227164da575d277af34bcfe41f73d7691`.

Both archives, including nested source files, were checked for credential and
temporary signed-URL patterns; none were found. All raw command output hashes
were checked after transfer. The isolated offline build and emitted test binary
do not replace the repository's `just test` gate.

This repair preserves representable loss/gradient tails. Probability-difference
measurements such as `maximum_observed_risk_change` can still round to zero near
saturation; gradient aggregation can underflow and extreme batch loss sums can
overflow and fail closed. These results establish no independent task benefit,
model adoption, complete runtime learning loop, or recursive self-improvement gain.
