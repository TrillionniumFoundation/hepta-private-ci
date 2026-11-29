# Retained evaluation input qualification

The original ProductEvaluationRunnerV1 now has an opt-in retained-input path. Actual provider inputs are losslessly encoded after one original holdout consumption, fsynced, and acknowledged by the existing host-owned HoldoutAnchorAuthorityV1 before computation. The job binds the original immutable holdout namespace, full frozen plan, temporal plans, implementation profile, source-profile identity and all declared limits.

Recovery reads the authority itself and requires the complete local journal tail to equal that independently held anchor. An unacknowledged tail is withheld, not repaired or approved from its own bytes. Recompute has no provider parameter, confirms the original consumption under the current holdout fence, records a new attempt and executes the original evaluator. Old unfinished starts remain unknown and consume their attempt slots.

## Actual validation

Base de7e66dbfabbe445b3454e1b1632d6366264ec91. Final source tree 1cff98ef4512f9fa86eef35d090910c2b7d1d7ae. Twelve changed files, 3243 additions. Original `just test -p codex-hepta-intelligence-eval`: 149 passed, zero skipped, 14.047668897 seconds including compilation; the test phase reported 0.784 seconds. The log SHA256 is 3f024a7eaf91d3ef32eb2b7f5735a2cdc20c5c1ddbdac75fc91121441c84f0e5.

Original `just fix -p codex-hepta-intelligence-eval` passed in 9.267728037 seconds. It removed one redundant clone in each of two test files and did not change production bytes. FIX_REVIEW.json includes exact original preimages, resulting hashes and two small diffs. Final `just fmt` passed with no byte changes. In accordance with the repository workflow, behavior tests were not rerun after the final fix and formatting. Each of the five actual staged source trees separately passed original `just fmt` and `cargo check -p codex-hepta-intelligence-eval --tests`, with unchanged source pins. These type checks do not claim intermediate behavior-suite passes.

Six codec tests preserve all raw fields and malformed/capacity boundaries. Nine actual File journal tests cover lock lifetime, strict recovery, write uncertainty and attempt accounting. Eight runner tests cover full original-receipt equivalence, two-File cold recovery, namespace separation, no repeat release, current plans/fence, ignored raw fields, rejected Finish ACK, and real authority commit-then-Err at Header/Release/Inputs/Begin/Finish sequences. The test authority survives in the same process and implements the original contract; it is not a deployed production authority.

## Scope and remaining work

A source-profile digest is not consent or an independently signed source-use grant. The host must provide its actual authenticated linearizable authority, durable file directory creation, current source-use checks and production provider integration. Encoded byte limits do not bound prior provider allocations or process RSS; journal capacity is logical, not physical disk preallocation. Compute nanoseconds measure only the original evaluator and do not attest energy, total cost or useful work.

An old success digest does not contain the complete old result. This E2 path performs explicit new work after restart and cannot promise delivery of a lost old receipt when no attempts remain. Complete result readback, qualification freshness and commit-then-lost-ACK sink recovery remain separate work. There is no claim of production activation, rewards, new human trials, foundation-model quality or global CI success.

The five review stages contain 758, 735, 311, 695 and 744 changed lines; the final union exactly matches the frozen source tree. The first stage is based on the scoped native lint change, so source-only child CI can exercise its existing format/clippy actions; workflow editing alone did not establish that path.
