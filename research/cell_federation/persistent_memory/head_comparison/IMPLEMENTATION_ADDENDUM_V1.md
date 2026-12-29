# Implementation and measurement addendum V1

This prospective addendum accompanies the unchanged PROTOCOL_V1.md, CASES_V1.json and SOURCE_BINDING_V1.json. Original code baseline is 23d4fa4a5917475272c445976a004580cb9823a5. The prospective protocol alone is committed as e5e30c8f5cb26ae90c273f427860f8fe72db14b3. No case, target, stopping budget or acceptance threshold changes here. At source freeze, no comparison solver, gradient step, feature extraction, model call, Rust build or test has been executed.

## Actual source boundary

The public compile_memory_cell_weight_edit_v1 signature and result type remain unchanged. Its original preparation is extracted into prepare_memory_cell_edit; its actual quantization, represented integer L2, complete serialization/decode, full head bound and cached integer row gates are extracted into finalize_memory_cell_edit. Both are private to memory_model and its descendants. The original public function invokes the original QR compiler between these steps. Request framing and all original integer semantics remain intact.

The original affine compiler now calls one private validate_affine_parameters helper at the original validation point. It performs the same represented increment norm and complete unnormalized row residual sweep, in the same numerical order. The helper also guards its private input shapes. QR dot, sequential hypot norm and group semantics are reused by the experiment-only gradient implementation. There is no new external optimizer API and no dependency change.

Gradient returns GradientParameters plus its own counters or a typed refusal; it never constructs CompiledAffineEditV1, QR rank evidence or a production Memory edit certificate. The test harness consumes actual prepared rows and real finalized integer bytes. The original source weights are the only starting parameters. The analytic witness fields in CASES_V1.json are not deserialized into the runtime Case structure and are never supplied to either solver.

The complete frozen case JSON is a Rust raw string in memory_head_comparison_cases.rs, with exact original bytes checked at freeze. This avoids a new include_str data dependency. The test entry is a dedicated memory_head_comparison_tests.rs module behind cfg(test), with one ignored entry selected explicitly by the campaign. The gradient and fixture modules are children of that test module.

## Honest composite wall phases

The original eleven requested accounting categories cannot all be isolated from the existing QR compiler without repeating work or altering its internal order. The following actual scopes replace a fictitious eleven-way decomposition.

| Actual scope | Work inside the real boundary | Protocol categories |
| --- | --- | --- |
| fixture_materialization | Construct the declared source artifact and request from literal inputs and targets. | Explicit additional setup, charged to each arm. |
| source_decode | Actual MemoryCellArtifactV1::from_bytes and immutable content identity. | 1 |
| prepare | Full request/range validation, source head layout, profiles and request framing, actual hidden features and original integer readout, cache allocation. | 2–3 |
| optimizer_composite, Q | Original affine preflight, bindings and hashing, row normalization and conflict checks interleaved with actual twice-reorthogonalized row QR, basis audit, synthesis, shared represented L2 and full residual gates, actual QR result identity. | 4–6 |
| optimizer_composite, G | Gradient preflight, the same conflict/row normalization opportunities, fixed step-one updates and complete residual checks, then one common represented L2/full residual validation at the first qualifying iterate. | 4–6 |
| integer_finalize_composite | Actual quantizer, post-quantization L2, full candidate bytes, decode, complete head bound, cached integer readouts and strict gates, plus capture of actual diagnostic events. | 7–9 |
| complete_model_audit | Re-decode the accepted full candidate and call actual source and candidate predict_q12 for every original input; compare all raw logits and bit values with cached rows and exact targets. | 10 |
| result serialization | One measured serde_json serialization plus its newline. | Part of 11 |
| publication and identity | Actual content hash, create_new, complete write, file sync and parent-directory sync. | Remaining part of 11 |

A phase is reported only after its actual invocation. A refusal lists the later computational phases as not attempted with a reason. The original error and first failed scope are retained. No missed stage is imputed as a measured zero.

The integer finalizer sends borrowed observations only after it actually produces candidate bytes, a complete head bound, or an evaluated integer row. The row event precedes its residual rejection, so a failed C07 artifact and actual failing row can be retained. The full bound event precedes its budget gate, so a C08 artifact and actual rejected bound can be retained. These are diagnostic prefixes, not accepted candidates. The public production QR wrapper supplies a no-op observer. The experiment captures identical event types and pays their real cost on both arms.

No QR operation is rerun to make a timing category. No different invocation is subtracted to estimate a phase. Every stage clock is wall time. No phase wall sum is called CPU time.

## Enclosing intervals and source of CPU

method_to_outcome_wall_ns starts immediately before fixture materialization and ends after the common gate/full-model audit or first refusal. It includes actual phase clocks, method bookkeeping and diagnostic construction, but excludes final JSON serialization and durable report publication.

invocation_to_durable_report_wall_ns starts at entry to the selected Rust trial, before argument/case parsing, and ends after the result bytes have been durably written. It includes source preparation, every actual solve/update, all attempted validation, result assembly, serialization and file/directory sync. It does not include serialization/printing of its own final stdout acknowledgement. The outer command interval includes that remaining work and child exit.

The Rust report is serialized once. Its serialization/publication costs and complete report SHA-256 identity are emitted in a separate stdout acknowledgement with the fixed HEPTA_HEAD_COMPARISON_PUBLICATION_V1 marker. A leading newline makes it independently parseable despite a test harness progress prefix. The driver requires exactly one acknowledgement matching the original report path, byte length and SHA-256; a result file alone is not completion.

Each outer invocation is the real just test command, including the existing shell adapter, Cargo scoped metadata/build freshness work, nextest, the actual one-test executable and shutdown. The driver uses kernel wait4 for that owned child's user/system CPU and raw resource values. This is complete command CPU, never solver CPU. The observed parent wall interval includes child creation, scheduling and bounded wait4 polling. The high-resolution inner intervals are reported separately. ru_maxrss remains in unmodified host units; it is not subtracted from cumulative counters or represented as a fabricated per-phase peak.

The controller's own loop CPU/wall interval is also recorded with its explicit boundaries. It excludes initial controller preflight and final finish-record serialization; it is not called the total cost of the entire launch. The raw outer runtime job remains separate evidence. No storage, compilation, validation or startup cost is silently amortized into a favorable training sample.

## Frozen execution order and failure behavior

The driver constructs the exact 96-entry order: repetitions 0–5, C01–C08 in order, Q then G for even repetition-plus-case-index and G then Q otherwise. There is no warmup, parameter search, retry, feature exchange, solution exchange, model-port invocation, Cell owner tick or HIA backend call in this experiment. Each entry is a fresh native Rust test process and pays for its own actual request cache.

The child command selects only memory_model::head_comparison::fixed_feature_head_comparison_trial_v1, enables only ignored tests, disables retries explicitly and requests uncaptured output. A common-gate refusal produces a valid experimental observation and a successful harness exit if its evidence is durably published. A harness/process/JUnit/publication/identity failure stops the campaign, retaining every existing file and the exact uncompleted order. A new empty output directory cannot silently resume or replace that campaign.

The driver requires a fresh JUnit with exactly the one selected test, no skipped/failed testcase and successful command exit. Partial reports and nonzero exits are preserved. The report is create-only; it is not an atomic temporary-file/rename protocol and is not accepted before the original successful terminal acknowledgement. No output is truncated or overwritten. A command watchdog only signals its own freshly created process group.

## Exact build and conformance scope

All three crates, hepta-neuron, hepta-types and hepta-infer-core, are copied from the full source-bound tree. The original Cargo workspace remains unchanged. A separate leaf workspace uses the already reviewed exact dependency-lock subset and original package, lints, profiles and used dependency declarations. Every leaf dependency version and checksum is checked against the original lock. No package is upgraded or added.

The retained nextest template differs only by removing package-specific override branches whose packages are absent from the three-crate leaf. The preparation script verifies that semantic projection against the original full configuration. All applicable retries, timeouts and other settings are preserved. The campaign alone explicitly selects zero retries; the standard conformance gate retains the stock retry policy and its raw logs.

Preparation performs source copying, hashes and metadata validation only. It does not compile, list tests by executing a test binary, extract model features, solve or train. A dedicated target-v1 belongs to this comparison and is not another agent's target. Both arms use the same release test executable, and each report names the actual current_exe path. Its bytes are bound after conformance and checked throughout the campaign.

The meaningful conformance command is the original just test entry on all three complete library test targets, with --locked --offline --release --lib. The original 28 Memory/affine API controls must be present as actual passed JUnit cases. All other failures and skips remain separately visible; the new ignored experiment entry is never counted as a conformance pass. The release build and complete conformance cost are retained as one-time setup, not divided by 96 or subtracted from a trial.

Python source parsing and help/version discovery are static preparation, not numerical controls. The actual installed nextest help confirmed --run-ignored only, --retries 0, --no-capture and --no-run. This plan does not need a separate --no-run build: the conformance command supplies the actual executable before the first comparison invocation.

After the approved conformance and the complete finite campaign, run scoped just fix on the tested leaf, retain its original diff, verify the worktree still matches the tested source and copy back only observed authorized source changes. Then run just fmt --base e5e30c8f5cb26ae90c273f427860f8fe72db14b3 in the owned worktree. This exact base includes all new implementation changes while leaving the already committed immutable V1 protocol/fixtures untouched. Preserve both tested and final source identities and the complete post-test style patch. Do not rerun tests after fix/fmt.

No Cargo dependency or Bazel lock changes are introduced. No new external fixture include is added. The scoped three-library evidence is not a whole-workspace, Bazel, provider, owner, adoption or production qualification claim.

## Analysis fixed before results

All 96 original observations must be present before a complete-campaign summary is emitted. Quality comes first, with acceptance/refusal counts and original failure groups for every case and arm. All six outcomes contribute to that arm's reported cost distribution, including refused attempts. A training-time ratio is defined only for a repetition where both methods passed the same complete gate. Otherwise it is unavailable with its actual reason; C04 exhaustion can never become an infinite speedup.

Report separate computational-through-audit, harness-through-durable-report and complete-owned-command wall scopes, plus actual complete-command user/system CPU. Ratios are per paired accepted case and repetition; do not pool unlike problems into a single advertised training speed. The 96 invocations are technical repetitions of eight synthetic fixed-feature problems. This is one untuned gradient baseline, not a best-optimizer result, full-network BP comparison, representation-learning proof, real-user utility, provider adoption, learned Circuit or foundation model.
