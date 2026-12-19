# Execute the frozen integer-kernel router protocol

This stage joins the native implementation from PRs #7741/#7742 with the separately frozen protocol in PR #7738. It runs the same original parent125, training160, anchor60, development-new60 and development-old100 rows. The original native parent and source child are freshly fitted and must match their frozen canonical SHA-256 identities before router evaluation.

The driver prepares the one fixed encoder, verifies that training-label changes cannot alter it, and prepares one source-index substitution strictly as a negative control. Every one of the four native router fits reconstructs the encoder from the full original training inputs. All 56 candidate circuits are evaluated with the original intact/cut-parent/cut-child/mismatched-route interventions. Each output is checked against independent original native parent and full-child baselines.

Actual native operation counters are checked: 645,120 preparation distance terms, 129,024 cold-validation terms, and 655,360 distance terms plus 10,240 divisions for each 160-row router pass. Subprocess wall/CPU also includes source/parameter hashing, serialization, copies, head evaluation, disk I/O and controls; these scopes are nested and must not be summed twice. The encoder's 32,768 coordinate bytes are a payload component, not peak RSS.

A prespecified development-label change must preserve every route and prediction. A valid encoder from shifted source indices must fail specifically with `kernel router encoder identity`; an appended ASCII space must fail specifically with `kernel canonical profile`. Both refusals require native exit 1 and no RESULT file. Unrelated errors cannot count as these controls.

The original crate test and the explicit `--example digits_kernel_router` controls run separately. Their counts are taken from actual logs. The original three examples are built in release mode, the study runs, then scoped fix and explicit-base formatting run with complete post-tool source capture. No manual test runs after fix/format.

Both Python files have actually passed syntax-only compilation in ai395 job `1a22f1bf9b4-4d5a-270`. Their SHA-256 identities are `e42ed1cc36922234b38aa27e8919fc3aaac5fce0975d1b2d44dddedd4fb4b9d7` and `628564860b9800c3839d41d88ac73001e3e8ed74aba5aa455f72c91f49a9e267`. This is not native execution or a learning result; initial scored execution is pending.

The unchanged gate requires zero old regressions and at least 48/60 new correct answers. This is adaptive development following the failed linear-router experiment. The independent UCI 3,823-row final is never loaded or scored here. The topology is authored, all authority remains DENY_ALL, and no adoption, reward, learned graph discovery or BP speed advantage is inferred.
