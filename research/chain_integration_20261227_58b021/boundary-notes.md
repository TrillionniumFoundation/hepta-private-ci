# Evidence interpretation

`native-validation.json` contains successful original child commands bound to the source commit. Raw wrapper receipts remain verbatim. In particular, the Hepta test wrapper's collection failure remains exit 4 even though the original Nextest child passed. Pre-source format/fix records and the failed first Chain attempt are outside the successful source-run roster.

The `source-review.json` receipt was produced before the native evidence review and explicitly did not grant native qualification. The original source-freeze inventory likewise states that tests had not yet run at freeze time. These historical statements are accurate and are not retroactively rewritten. Later native results are recorded in their own receipts.

`before_inputs_sha256` and `after_inputs_sha256` refer to the complete canonical projection of the fixed execution-input rows, not the pretty-printed original inventory-file hash. Original pre/post inventory files remain in the native archive. Every recorded row is retained; the only recorded source symlink is the original bubblewrap LICENSE-to-COPYING link, with exact link bytes. A reviewer has independently checked the complete row sets and the effective source delta, without claiming to have downloaded every raw input file anew.

The source and metadata objects are separate. Only the final metadata ref is created. The actual source commit message and raw identity remain unchanged; the metadata commit carries `[skip ci]`. All 73 workflow files in the fixed Git tree were read and blob-verified: no push configuration selects this new branch, and no create-event workflow exists there. This is not a guarantee concerning external hooks, future workflow changes, scheduled jobs or maintainer actions. Skipped CI is not successful CI, and the Git Data API does not execute local Git hooks.

Resource statements distinguish cgroup CPU/memory controls from sampled task-file limits. The latter is not a hard filesystem quota. Cache cleanup is limited to this task's regenerable incremental directory, with the original failure and per-file cleanup list retained.

The initial unpublished metadata draft placed all rows in a single 3,818,955-byte JSON file. Publication preparation detected the original 512,000-byte blob policy before any metadata apply/commit/push. This revision uses ten complete input parts and a small index, without modifying the policy or its allowlist. The original draft and its limited review are retained separately. The canonical whole-input digest is unchanged.

Raw failed-attempt logs include the actual partial last line, including its trailing space and missing newline. Full `git diff --check` observations are preserved if they flag that original evidence. Formatting checks on newly authored Markdown/JSON use an explicit path scope; raw logs and patches are checked against their original byte digests and are never reformatted.
