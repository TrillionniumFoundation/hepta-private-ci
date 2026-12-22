# Fixed source audit: permission-conditioned production actions

## Scope and outcome

This is a whole-source semantic review at commit 22e9f7df460818ba9aaeadd0e08961ca1e81abda, tree 092e11e2f82905aa9703c3b098e97b69be7d5b0f. It continues ledger 263ae445406f66c8a55bf2b22b9cc4a07a0e2ab7 (3,833 / 15,206). Ten previously uncredited source files, 79,259 bytes, were read in full. Seventeen test methods were read as source; none was compiled or run. Nine new files belong to core and one to protocol. Full entries become 3,843 / 15,206, with 11,363 remaining; core becomes 395 / 704. This is not a whole-repository completion claim.

The concrete integration result is that the actual feasible action set depends on approval policy, effective filesystem policy, execution environment, command origin and live policy state. These modules do not implement a learned NDU controller. An encoder latent alone is not established as a sufficient state for these production decisions. The review found no narrowly justified implementation repair that can be shipped from this batch alone; it records the precise decision boundaries and remaining call-site/protocol qualifications instead of inventing a native failure.

## Complete sources

- codex-rs/core/src/safety.rs — Git 7c93938c7132ca7051da082a935f5d0e5aa34119, 6889 bytes.
- codex-rs/core/src/safety_tests.rs — Git cf947d8d2b808ede8fbe66cbe89f44290fd1137e, 11604 bytes.
- codex-rs/core/src/apply_patch.rs — Git 67b53cb0b6110d163b1485e6d8dbdb6f5036569a, 3426 bytes.
- codex-rs/core/src/apply_patch_tests.rs — Git d845ca92b47187dcd37d44e1fa2ffd054198a235, 612 bytes.
- codex-rs/core/src/network_policy_decision.rs — Git bc5c6e27ea54f4b3e19927a4b71e47aa832d919c, 3841 bytes.
- codex-rs/core/src/network_policy_decision_tests.rs — Git 8888bbe9c2d80415a207fc29114a271caaec7afa, 6677 bytes.
- codex-rs/core/src/exec_policy.rs — Git f24b062469d579929739c2cb4221661499ca9248, 39414 bytes.
- codex-rs/core/src/exec_policy/executable_identity.rs — Git 80d7ab8fc5aba21bf2e548e578db6380f9155b80, 3772 bytes.
- codex-rs/core/src/exec_policy/executable_identity_tests.rs — Git 9f90cd629ba0d333cb98817efc6ef763b4751900, 2289 bytes.
- codex-rs/protocol/src/network_policy.rs — Git 47d8f87122fc101a4f24a899d2ebade8a03f3d41, 735 bytes.

Supporting reread, no new credit: core/src/exec_policy/model_policy.rs, 9ca8bc200ee22dc076778341518aebe80b52e3dc, 1,796 bytes. That exact file already occurs in the prior ledger. No whole-file credit is awarded for exec_policy_tests.rs, exec_policy_windows_tests.rs, external policy parser/matcher libraries, a tool runtime caller, or platform enforcement; they were not newly read in full in this batch.

## Actual patch admission and the execution boundary

In safety.rs, an empty ApplyPatchAction is rejected before policy selection. UnlessTrusted immediately requests approval. Never and Granular with sandbox_approval=false cannot fall through to a prompt when a sandbox approval would be necessary. The writable-path check includes Add, Delete, the original Update path and any move destination; it is not limited to the resulting file. Full-disk write access is an explicit early policy case. Other paths must project to native absolute paths and pass the real filesystem policy after lexical normalization.

The comment about hard links is correctly reflected in the branch: for managed profiles, a path that appears writable is auto-approved only if a platform sandbox is selected. Merely passing a lexical root check is not presented as a filesystem-isolation proof. Disabled and External profiles intentionally omit the outer Codex sandbox. The platform selector here expresses configuration availability, not observed enforcement of a spawned process. This review does not claim to have exercised hard-link, symlink or platform behavior.

prepare_apply_patch consumes these results directly. AutoApprove becomes ExecApprovalRequirement::Skip with bypass_sandbox=false. AskUser becomes NeedsApproval and delegates actual prompting/cached approval handling to the tool runtime. Reject becomes a model-visible error. Thus approval is a real possible state transition, and AutoApprove does not itself request sandbox bypass. convert_apply_patch_to_protocol serializes additions, deletions, diffs and move paths; it does not apply the patch or attest output bytes. Existing conversion comments acknowledge PathUri-to-path event compatibility rather than claiming URI-preserving execution.

All eight safety source methods were read, including explicit deny/read-only subpaths for External policy inputs and missing .codex configuration requiring approval. The one patch conversion method checks only the add variant. Their presence is not native qualification.

## Actual network decision boundary

The protocol predicate is exact: decision must be Ask and source must be Decider. network_approval_context_from_payload additionally requires a protocol and a nonempty trimmed host. A denial is not transformed into an approval request. The payload also carries reason and optional port; NetworkApprovalContext produced here retains host and protocol, not the port. This is an existing host/protocol approval interface, not evidence of a per-request port constraint or a sampled generation law.

denied_network_policy_message returns a message only for the exact parsed deny string and distinguishes explicit denied domains from missing allowlist, local/private-address, method and proxy-disabled reasons. Unknown reasons receive a generic denial explanation. The helper is presentation logic and does not independently enforce a request.

execpolicy_network_rule_amendment maps the four supported protocols and Allow/Deny to Allow/Forbidden, with the explicit normalized host argument used in the justification. It does not independently prove equality of that argument, amendment.host and context.host. Callers remain responsible for the host binding; this source review neither declares a bypass nor adds an unsupported host-rewriting repair. Six actual source methods cover the decision/protocol mapping, protocol aliases, denial messages and amendment construction. No network or file operation was performed.

## Actual command policy and mutable state

ExecPolicyManager takes a current Arc policy snapshot for a request and combines it with the environment policy and AllowPrefixRules mode through the supporting real model_policy.rs. IgnoreForCyberModel filters Allow prefix rules while retaining other prefix restrictions, network rules and host-executable identity state; requirements are then merged. This is a real policy mode, not an NDU probability or a learned allocation weight.

Command decomposition preserves a command origin for platform-specific unmatched-command heuristics. An explicit forbidden policy result stays forbidden. Prompt rejection distinguishes a policy-rule prompt from a sandbox prompt; Never rejects both and Granular checks the corresponding setting. An Allow result bypasses the sandbox only when every parsed command segment has an explicit Allow policy match. A heuristic allowance is therefore not itself the condition for this bypass. Requested prefix amendments are rejected when empty, in the exact banned-suggestion list, already in conflict with matched rules, or unable to allow every parsed command after adding the proposed prefix.

The unmatched-command branch handles dangerous-command classification and the Windows managed-filesystem-without-backend case before general approval policy. The latter is a concrete instance where the same textual command and filesystem policy shape can have a different admissibility result depending on platform execution configuration. Never allows otherwise unmatched commands while relying on sandbox protection; it is not a statement that all commands are unrestricted.

The complete loader reads enabled configuration layers in precedence order, respects the user/project ignore flag, sorts rule filenames and merges mandatory requirements. Its parse-error wrapper intentionally falls back to requirements-only (or empty) policy and preserves a warning; I/O errors propagate. Consequently a policy parse warning can change the effective action set and should remain an observed state/result rather than being hidden behind a fixed latent or a successful load flag. This is the explicit current behavior; this batch does not reinterpret it as a newly proved security defect.

Prefix and network amendments acquire a semaphore and persist via spawn_blocking before replacing the in-memory Arc policy. Concurrent logical updates are serialized by that semaphore. The source does not claim that disk persistence and in-memory publication are a single atomic transaction across process termination or future cancellation. We did not run a cancellation experiment and do not claim a lost-update defect. A stateful controller that uses the live API should bind the policy version/snapshot and process outcome rather than assuming the proposed amendment has already become effective everywhere.

## Executable identity and public state

For an unfamiliar shell executable, executable_identity.rs prepends a separate executable-only policy check to the parsed apparent commands. Inner command restrictions can tighten the result but do not grant executable trust. Configured shells, exact system-parent directories and the explicitly selected ZshFork path take the existing trusted classification branch. Parent-directory traversal is not normalized into a trusted system parent. The Windows source fixture checks case-insensitive identity. These are source-level classification rules, not cryptographic or inode attestations of a loaded binary, and no binary identity or process execution was measured here.

A production finite-budget state contract should therefore expose the effective approval mode, filesystem/network policy version, selected environment/platform enforcement configuration, executable classification/origin, remaining resources and pending/completed approval outcome. These are observable administrative state components of the constrained control problem; target labels and future outcomes must remain excluded. A proposal is not yet an executed transition. Denial, required approval, actual execution failure and successful materialized output must be distinct outcomes with their actual time/cost, not collapsed into a differentiable decoder head.

The already proved finite-tree dy+dp rules can apply after a finite, nonanticipative transition model including these outcomes is specified. This batch does not provide that transition model, a policy likelihood, an encoder-sufficiency proof or gradients through real approval, file and network effects. Existing frozen research studies, native results and source-only pending repairs remain unchanged.

## Evidence and remaining limits

All ten file blobs are bound through complete fixed Git tree evidence, with the two exec_policy child files linked by the actual subtree 0c1672d1dbb0e0ca7811d67cf99843a9e51b9cf8. The coverage append checker checks bytes, trees, identity, order and old-row preservation; it does not mechanically substitute for the semantic reading reported above. Source test count is 17, including one Windows-only method. No H, native compiler, shell test, model, application network operation, workflow mutation or ref mutation occurred; ordinary Git reads and immutable evidence-blob writes were used. The two pending production fixes on PR8785 and HOOK-STDIN-DEADLINE-01 are not claimed qualified by this review.
