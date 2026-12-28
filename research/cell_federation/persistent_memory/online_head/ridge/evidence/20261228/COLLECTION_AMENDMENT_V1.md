# Original ridge collector recovery

The first registered Rust invocation succeeded with 326 passed and one original ignored test. The frozen outer collector required its JSON marker at column zero, while the actual nextest success-output wrapper added exactly four spaces. It therefore retained an empty parsed array and exited 1 with `accepted=false`. The original receipt, logs, JUnit and source remain unchanged.

The separate `collection-amendment-v1/recover_controls_v1.py` is preserved in the raw evidence archive together with its reviewed source hash, eighteen input bindings and `EXACT_COMMAND_V2.json`. The root independently reviewed its full source before execution.

The recovery accepts only the observed exact four-space prefix followed by the marker, one complete JSON value and a newline. It rejects unexpected wrapping, trailing content, an aborted control, duplicate or missing C01–C12 identities, unclosed actual call counts, missing required passed tests, a changed test executable, or any changed bound input. Every accepted result retains the full original line, its line number, byte offset, byte count and SHA256.

The recovery copies the original tested executable and writes a separate `gate-v1-recovery/RECOVERY_FINISH.json`. It never starts Cargo, just, nextest, a test executable or model code. Its only subprocess is the existing source-binding helper's read-only Git HEAD query. The original `gate-v1/CONTROL_FINISH.json` remains `accepted=false`; the later receipt states explicitly that it accepted the original gate after read-only recovery.

The recovered source context remains the original pre-format head. After the required formatting step, the original recovery command intentionally does not accept the now-different worktree HEAD. This is an immutable original-evidence reader, not a license to replay the gate or to relabel a newer executable as the original one.

JUnit has 326 passed testcase entries and no skipped testcase entry. Nextest reports one additional skipped test. Its qualified name is `memory_model::head_comparison::fixed_feature_head_comparison_trial_v1`, and its source attribute requires the separately reviewed fixed 96-invocation comparison protocol. The first metadata manifest misstated the module qualifier; the corrected V2 manifest was frozen before the recovery ran. Both versions and the correction record are retained.

The recovery job exited 0. The subsequent registered scoped fix and fmt also exited 0. Fix changed no source. The complete post-test formatting patch and exact tested/final source trees are archived. No test or model was rerun for collection recovery or after fix/fmt.
