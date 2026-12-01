# Calibrated native router: two actual qualifications and complete failure history

The new integer-threshold command passed the real original-workspace controls twice. This evidence contains **no public-data calibration, final evaluation, refit, adoption or reward**. Its outcome is qualification of a narrowly scoped native interface.

Native implementation: [PR #7760](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7760), initial source 46311378ca1001e2e37085c66b56c6458999c975. The dedicated fixture-only lane adds its runner/workflow in [PR #7762](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7762), exact tested commit ab5d15b93dc148e6afac88d36c9c52d0d5dca3db, tree 3ac067b2e6a567bffb2e680e6a259860e9c109e6. Both runs used that exact source in the original workspace.

## Actual results

| Execution | Actual identity | Example controls | Original crate tests | CLI refusal controls | Tool order |
|---|---|---:|---:|---:|---|
| Independent Desktop | job 1a22f7bb395-4d5a-3e3 | 7 passed, 0 skipped | 239 passed, 0 skipped | 2 specific refusals | tests, release build, CLI controls, fix, fmt |
| GitHub Actions | run 46560783059 / job 142347408505 | 7 passed, 0 skipped | 239 passed, 0 skipped | 2 specific refusals | same |

The seven example controls include the original three Cauchy encoder controls and four new calibrated-profile controls. They cold-decode real native fixture heads and the canonical encoder, exercise integer endpoints and negative ties, preserve all seven old thresholds/schema, reject malformed/out-of-range thresholds and unknown modes, and prove label-only changes leave route and prediction fields unchanged in all four interventions. Synthetic fixture inputs and weights are not public-model accuracy evidence.

The release CLI separately refuses an off-grid threshold through the old command with exit 1 and the exact reason "route outside frozen protocol". The new command refuses an out-of-range threshold with exit 1 and "route outside calibrated protocol". Neither refusal creates RESULT.json. Generic crashes are not accepted as these controls.

The original predict command remains restricted to its seven frozen thresholds. The separate predict_calibrated command accepts signed integer Q24 thresholds from −16,777,216 through 16,777,216, reports its own schema/profile and retains all original artifact, generation, encoder and owner checks. An equal margin stays with the parent. This command does not select or authenticate a calibration threshold.

[Original CI run](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46560783059) produced artifact 15446336720: 38,816 bytes, 26 ZIP members, SHA256 1ea812c2d2d25b05093e3d6e1c7082279b93fbcd0c45ab1bc18481f1a30b0582. The unmodified ZIP and full job log are retained. Each complete execution has 25 manifest entries, all verified against their original byte manifests.

## Actual formatter output and executable identity

Both runs executed scoped fix and then final formatting, with no manual tests after those tools. The two final source files are byte-identical between hosts. Actual tool output was published as af4784cdbdc057e9664c48dc3033f961f758d154 (tree 27cf31baabe5d0f1b5ddd00c7548f63c9c2fcade), followed by exact GitHub readback of both files.

| Post-format source | SHA256 |
|---|---|
| digits_kernel_router.rs | db2afd93b02d91ba35364f96d3e86cf3db3c66102911f8836247f77dafeb6fed |
| calibrated_tests.rs | a28f34f972b8f76eabbe65600550a668a4cd534c7511ffdb5806da18baa1a00b |

The diff is formatting only. The production change is a line break before .into(); the other changes format the test module. The archive retains both exact before/after sources and the full diff.

The Desktop release executable was built before formatting: 4,338,952 bytes, SHA256 3382f620b623256957e57f592e6d2114a1ae8de136fb43a72b06092dd72cb221. Its actual bytes are included under binaries/desktop-digits_kernel_router. The CI executable identity was 4,338,536 bytes, SHA256 af34846f9de2a6f373f1abe8d34b98dc942a0b188a781a948cf79b52f7b160d9. CI retained its identity receipt, not the executable bytes. These different host binaries are not claimed to be equal or to be built from the later formatted commit. Any combined-source calibration needs its own qualified executable and source binding.

## Measured costs

| Recorded scope | Desktop wall seconds | CI wall seconds |
|---|---:|---:|
| Entire qualification wrapper | 78.922653 | 38.528748 |
| Example test command, including compilation | 18.328826 | 15.199012 |
| Crate test command, including compilation | 14.736511 | 4.727948 |
| Release build | 31.024769 | 12.289353 |
| Scoped fix | 13.342617 | 5.238969 |
| Final formatting | 0.600944 | 0.327486 |

The nonoverlapping command child-CPU sums are 126.548574 seconds locally and 55.861922 seconds in CI. The Desktop outer acquisition/tool/wrapper scope is 184.115499 seconds, including an official direct clone (9.842132 s), fetch (1.920780 s), checkout (92.595299 s) and native wrapper process (79.032065 s). These are nested accounting scopes; do not add the wrapper again to the outer total.

Tools were invoked from /home/qian-qi/.cargo/bin. TOOLS-v2.json preserves path-byte hashes, and each version log preserves actual stdout. The equal cargo/rustc/rustfmt launcher hashes identify the installed rustup launcher; they are not presented as distinct underlying compiler ELF identities.

Evidence acquisition and packaging took 4.641786 seconds wall, including 1.648105 seconds for the original CI ZIP download; package self CPU was 2.677050 seconds. This packaging CPU measure excludes Git child-process CPU. Evidence processing is not training or inference performance.

## Earlier failures remain visible

Three earlier attempts did not produce a test pass:

1. ai395 initial fetch exited 128 after 8.178707 seconds with an empty log; total 8.794159 seconds. A subsequent create-only write reported quota errno 122.
2. ai395 recovery checked out the exact base, verified tools and staged the fixed source. Its first example build exited 101 after 6.724593 seconds because rustc could not write dependency outputs under the quota. Total 18.335701 seconds. No tests completed; fix and fmt did not run.
3. Desktop's first local clone of another agent's partial repository exited 128 in 1.268126 seconds because upload-pack lazy fetching was disabled for a missing promisor object. The source repository was not changed. The subsequent successful attempt used an independent official direct clone and target.

Only our reproducible, already published duplicate evidence and completed private targets were removed during quota recovery. Original model execution records, other owners' targets and root integration files remained intact. Complete plans, sources, terminal receipts, raw logs and cleanup accounting are retained, including the original checkpoint files already present in this branch.

## Complete archive and recovery

complete-calibrated-native-evidence.tar.xz has 1,187,268 bytes and SHA256:

eae0c22be838dc58481a114f3d1e2976f138f15d5f589128adfa57eeb1f7ac07

It contains 197 regular-file members, a 196-entry manifest and 6,346,203 uncompressed bytes. It includes both full execution directories, the original CI ZIP/log, all earlier failure evidence, 94 recorded source files read from the exact Git commit, both final sources, the actual Desktop ELF and the cross-host readback. The 94 files are the runner's recorded source inventory, not a copy of every workspace file.

The archive was constructed by an accepted, successful Desktop job 1a22f84ea97-4d5a-405. Its cross-host verifier checked both original manifests, command ordering and exit codes, actual test summaries, every pinned source byte, the local ELF, and the exact formatter relation. A separate V8 readback independently reconstructed all 19 version-pinned archive chunks, verified each chunk SHA256 and the complete archive SHA256 before GitHub upload.

Run this standard-library-only offline recovery:

~~~sh
python3 recover_verify.py complete-calibrated-native-evidence.tar.xz PACKAGING.json /tmp/calibrated-native-recovered
~~~

It executes no model or test and reads no public or final dataset. A separate recovery launch was requested with stable key hepta-calibrated-native-archive-verify-20261201-d965-desktop-v1, but its MCP acknowledgement timed out without a job ID. That request remains UNKNOWN. One exact same-key reconciliation also timed out, and the read-only durable registry exceeded its inventory source time budget. No recovery execution success is claimed and it was not replayed under a new key. This does not alter the independently confirmed native qualifications or the successful original package verification.

The results-only branch changes no workflow or runtime default. The development-selection and final-evaluation programs are separate work owned by the coordinator. The original 56-candidate experiment remains a recorded failure; nothing in this qualification rescues it or opens the final pool.

## Published object readback boundary

All 36 readable text files at the first complete-results commit were fetched back byte for byte. The published archive metadata identifies Git blob e84bd87133db8738775fb5bcf1954e49dbd9f9e8. The contents reader supplied no body above its inline limit, and an exact Git blob GET was refused by the connector's UTF-8-only reader. Those responses are retained and are not called a complete Git download readback. The complete prepublication archive, including all 19 pinned chunks, was independently SHA256-verified. A later ordinary Git fetch/show can recheck the published archive against the stated digest without executing any model.
