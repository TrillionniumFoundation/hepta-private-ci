# Source-bound actual feedback gain runner V1

The immutable scientific protocol is PROTOCOL_V1.json. This runner selects
only the eight new memory_model::feedback_gain::tests:: controls. No previous
weighted_gain control, Memory prediction or live feedback trajectory is run.

prepare_v1.py reads all files in the complete hepta-neuron, hepta-types and
hepta-infer-core crates from the actual clean worktree and verifies each Git
blob. It freezes the native sources, exact local protocol/runner/collector,
repository tool/config/lock inputs and copied helper/template originals.
The existing preparation helper verifies the package metadata and relevant
locked dependency versions/checksums before the new leaf is populated.

Only the pinned existing execution_support_v1.py and prepare_leaf_v1.py plus
three templates are reused from commit2cbd4cadb1e2bf5b3d500721f680adfc383a60c5.
Each copied helper is bound and its actual import path checked. No old numerical
control runner is called. The prepared leaf and build target are fresh.

The final source freeze, its digest, exact gate argv, INVOKE and durable
START_COMMAND are retained before execution. The final source package is
independently reviewed before the sole main launch. Python optimization must
be disabled. Unexpected Rust flags, user nextest configuration or source
changes refuse execution.

The actual command uses stock just test, locked offline release compilation,
the precise eight-test filter, one test thread and complete immediate output.
The existing local nextest retry and no-fail-fast behavior remain intact.
Any required retry or failed/unknown attempt refuses first-attempt qualification.
There is no outer retry, extra matrix, changed threshold or added prediction.

run_v1.py uses the exact owned-PID wait4 helper, saves raw output before JUnit
parsing, retains the fresh original JUnit and first-attempt evidence, then checks
actual method traces. collect_v1.py preserves duplicate/malformed/partial records;
it validates nested decode/derive/profile/check request-return structure with
a stack, rather than assuming every return immediately follows its request.

The observed call totals are assigned only after the complete owned command,
original first-attempt evidence and all 260 paired method records agree.
Unobserved tails stay unknown on failure. Per-method times are not inferred;
the complete command wall/CPU includes build and execution. Nested counts
are separately identified and must not be added to the elapsed time.

Before and after the command, all frozen actual sources and leaf mappings are
verified. The unique actual test executable is retained. Scoped Clippy/fmt is
a separate post-test stage and cannot replace or rewrite the tested originals.
