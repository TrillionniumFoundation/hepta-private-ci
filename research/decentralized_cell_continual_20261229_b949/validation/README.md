# Native window validation

The implementation was compiled and tested on the isolated ROG checkout at
`dd0d046de9ec30a6dbf89d0e2887c33fd618ef69`, using the repository's actual
`just test -p codex-hepta-neuron` entry point. Runtime job
`1a2c4941ef1-49c7-1bd82` completed with exit code 0.

The complete retained nextest output is [native-nextest.log.gz](native-nextest.log.gz).
Its decompressed 57,487 bytes have SHA-256
`76da9b606909992fcba5bd41837219e7da46d042d592a4864a66392b4f04b6f3`.
The final summary is **396 tests run: 396 passed, 0 skipped**, across 7 binaries.
The test build took 10.40 seconds and the nextest run took 7.221 seconds.
All six new `head_statistics_window::tests` cases are present in that full log.

[final-verification-v2.json](final-verification-v2.json) binds both the tested
source and final source identities. The implementation module and crate exports
are byte-identical between those states. Test-only changes after the run are
parameter comments, rustfmt layout, one automatic redundant clone removal and one
equivalent single-item slice conversion to `std::slice::from_ref`.

As required by the root AGENTS instructions, scoped `just fix -p codex-hepta-neuron`
and `just fmt` followed the successful tests; tests were not repeated afterward.
The initial fix log is [clippy-fix.log](clippy-fix.log), and the final scoped fix
log is [clippy-fix-v2.log](clippy-fix-v2.log). Both exited 0. The new-source lint
warning seen in the initial log was corrected. The final log retains two existing
`cloned_ref_to_slice_refs` warnings in `trajectory_head_tests.rs`, plus the existing
unused optional `imbl` patch notice; no warning-free whole-workspace claim is made.
The formatter outputs are empty, matching the recorded empty-file SHA-256.

The six new cases cover pooled-statistic and independent rational-solution
agreement, actual next-generation CellHead candidate creation, empty-window and
history identity behavior, stale/overlapping input rejection without mutation,
fixed semantic contracts, a genuine 65,536-row capacity boundary with atomic
replacement, and source/partition capacity binding.

The window is an immutable, bounded, fixed-generation data structure. This run
does not constitute multi-process owner CAS, ordinary agent provider integration,
cross-generation encoder learning, complete model unlearning, model-contribution
payment, Bazel execution or production adoption.

The adjacent diagnostic result files were generated again after the original
temporary local environment disappeared. ROG source and log bytes were read back
and verified before publication; no missing historical run was reconstructed as
if it had occurred in the recovered environment.
