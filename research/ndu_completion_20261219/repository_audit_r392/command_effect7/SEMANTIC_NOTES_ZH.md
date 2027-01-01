# Command and effect boundary: seven full source reviews

Baseline: 85f378d4738b655294ff3b31647a2817ba87232c. The seven files below were read in their entirety, including cfg(test) declarations, through the EOF ranges in READ_SCOPE.json. They are seven distinct exact rows of the parent's 1,921 remaining paths. Current-main identity was frozen once at 8849d1af11a157f8d8a7fb8965f1df3048d6e9c7; all seven complete current files are byte-identical to the baseline originals. This does not carry old coverage to unrelated current-main files.

## 1. codex-rs/core/src/apply_patch.rs — 93 lines

prepare_apply_patch (22–61) receives an already-parsed ApplyPatchAction and the actual turn/profile/filesystem policies. Its decision is delegated to assess_patch_safety. AutoApprove produces ExecApprovalRequirement::Skip with bypass_sandbox=false; it does not disable the sandbox. AskUser creates NeedsApproval so that the actual tool runtime can use the normal approval orchestration/cache. Reject returns FunctionCallError::RespondToModel with the original rejection reason.

convert_apply_patch_to_protocol (63–89) converts Add/Delete full contents and Update unified_diff/move_path into the compatibility FileChange representation. It intentionally does not carry Update.new_content and converts PathUri to PathBuf. That projection is a protocol representation, not a second filesystem executor or proof that effects committed. A URI-to-path collision or lost committed effect is not established by this file alone: it would require the action's environment/namespace and the actual executor/replay contract. The linked test module was not re-counted.

The NDU connection remains indirect: this prepares an authorized tool effect and its event representation. It contains no neural encoder, joint output law, native cost observation, or risk update. No source-proven new P1 is assigned to this file.

## 2. codex-rs/core/src/turn_diff_tracker.rs — 403 lines

TrackedPath keys include both environment_id and PathUri. track_delta accepts AppliedPatchDelta and invalidates the tracker permanently if the effect is not exact. It does not render an apparently complete diff from a partial/unknown effect. Otherwise it increments the revision, applies Add/Delete/Update, and refreshes the aggregate display.

apply_add preserves an existing baseline when an Add overwrites content. apply_delete keeps the original content if needed and clears current state. apply_update retains the original source, current destination, and rename origin relationships. rename_pairs links extant baseline/current states. refresh_unified_diff sorts displayed paths, uses a handled set to avoid duplicate sides of a rename, and reuses per-revision rendered fragments.

render_diff uses the before/after content objects and git-style blob identity for display headers. Equal before/after contents return None, including a pure rename. This is not newly labeled data loss: the existing support test pure_rename_yields_no_diff (turn_diff_tracker_tests.rs 221–234) explicitly expects None after a real applied rename with identical content. The tracker is a net text-diff view, not a complete rename journal.

The 100 ms similar::TextDiff timeout limits that library's diff calculation, not the number of paths, stored full contents, hashing, clones, or the final formatted string. External modifications, file modes, and general binary/URI semantics are not proved by these text snapshots. No independent cap is invented. This file does not compute physical token/runtime cost or NDU utility.

## 3. codex-rs/core/src/command_canonicalization.rs — 42 lines

canonicalize_command_for_approval first returns the sole parsed plain shell command when available. Otherwise it tags a Bash script with a fixed marker plus shell mode and exact script text; PowerShell receives its own marker and exact script. An unrecognized argv is cloned unchanged. The function is for approval-cache matching, not shell execution or an executable identity check.

The two marker strings alone do not establish an approval collision. The actual ApprovalAction::cache_keys consumer in tools/approvals.rs 197–215 additionally records command.first() as executable, plus environment_id, cwd, tty, sandbox_permissions, and additional_permissions. A direct argv whose first word equals an internal script marker therefore does not automatically share the full cache key of a shell wrapper. This is concrete counterevidence against the tempting marker-only diagnosis. Parser internals and all approval-cache equivalences are outside this seven-file full-read claim.

## 4. codex-rs/core/src/exec_policy/executable_identity.rs — 105 lines

create_exec_approval_requirement_for_shell obtains shell_approval_command. For a recognized configured/system shell or ZshFork mechanism, it evaluates the full command normally. For an unfamiliar executable, it evaluates the executable itself alongside parsed inner commands: a seemingly harmless inner command cannot by itself grant trust to a different executable that may ignore its arguments.

On Unix, the recognized system-parent paths are /bin and /usr/bin, or the configured shell path. Windows uses SystemRoot's System32 and WindowsPowerShell/v1.0 parents and case-insensitive configured-shell matching. These are pathname/configuration rules, not verified file contents, inode immutability, or a guarantee about every executable in those directories. Empty argv flows through to the existing command-policy path; this helper is not described as the entire command-admission validator.

The Windows branch may parse PowerShell script segments before inserting the executable segment. The restrictions are combined in the main manager; this file does not independently approve each segment. No new bypass conclusion is inferred from its name.

## 5. codex-rs/core/src/exec_policy/model_policy.rs — 60 lines

Honor returns the current policy Arc. IgnoreForCyberModel constructs a policy that removes only base PrefixRule entries with Decision::Allow. Prompt/Forbidden prefix rules and non-PrefixRule entries are retained. Network rules and host_executables are carried over unchanged.

current_for_environment applies RequirementsExecPolicy.merge_overlay after that filtering. The behavior must therefore not be summarized as globally removing all possible Allow rules, including an explicit environment requirements overlay. The enum is a configuration-selected policy behavior, not an optimizer or a learned NDU controller. This review concerns functional policy composition and does not investigate cryptographic protections.

## 6. codex-rs/core/src/safety.rs — 193 lines

assess_patch_safety rejects an empty action. UnlessTrusted immediately returns AskUser; the adjacent TODO does not itself establish a violation. Never and a Granular policy without sandbox approval forbid escalation. Other supported policies proceed to the writable-path assessment.

is_write_patch_constrained_to_writable_paths accepts explicit full-disk-write policy, otherwise requires local absolute cwd and normalized source/destination paths. Normalization handles lexical current/parent components and rejects traversal above the root; Update validates move_path in addition to the source. This is not a filesystem canonicalization or hardlink proof.

Crucially, for a managed permission profile even apparently writable paths only auto-approve when a platform sandbox is available. Disabled/External profiles deliberately do not impose an outer Codex filesystem sandbox. If a managed sandbox cannot enforce the policy, the function asks or rejects according to the actual approval setting. prepare_apply_patch preserves bypass_sandbox=false. The lexical path helper cannot be isolated from these enforcement conditions to assert a real sandbox escape.

## 7. codex-rs/core/src/exec_policy.rs — 1,129 lines

ExecPolicyManager holds an ArcSwap policy and a one-permit async semaphore for updates. Child policy sharing compares effective policy-source directories and requirements. Runtime evaluation parses command segments, resolves host executables, obtains the model/environment policy, evaluates all commands, and distinguishes explicit policy matches from heuristics.

Forbidden produces the original typed rejection. Prompt handling respects Never/UnlessTrusted/OnRequest/Granular distinctions and the source of the prompt. A matching explicit Allow may bypass the sandbox only when the evaluation covers all command segments as explicit policy matches; a heuristic allow alone is not that authority. IgnoreForCyberModel disables the derived allow-prefix suggestion path. Requested prefix suggestions must approve every evaluated command and must not be one of the prohibited broad prefixes; existing policy matches prevent casually widening them.

Policy loading gathers eligible layer rules, ignores the documented disabled user/project layers, sorts actual rule files, parses and merges policy, and then merges the configured requirements. The special parse-warning path returns requirements-only policy with a warning. It is not a blanket conversion of directory/file I/O failures to success. Error rendering tries to attach source-line context while retaining the structured underlying error.

append_amendment_and_update (443–491) and append_network_rule_and_update (493–537) serialize the async caller, spawn blocking disk append, await its typed result, and only then publish an updated ArcSwap policy. Their semaphore permit and the memory commit remain outside the blocking closure. A dropped awaiting future can therefore detach a started append and release the update permit before the worker has finished; a successful detached disk write has no remaining code path that publishes that amendment in this manager. This is a concrete source-level cancellation window, not an observed production incident. The exact caller path and counterevidence are in POLICY_UPDATE_CANCELLATION_FOLLOWUP.md.

The normal Session network caller updates its live managed proxy first and synchronously marks the pending owner's drop decision before later persistence awaits. PendingHostApprovalOwner also removes only its own Arc generation and wakes its original waiters on Drop. Those mechanisms matter: this review does not claim that the live proxy necessarily forgets an approved deny/allow, that an HTTP disconnect always reaches the window, or that an unapproved action is authorized. The narrower open obligation is persistence/in-memory-manager completion ownership. No new arbitrary timeout, cap, permissions change, or science execution is proposed here.

## Cross-file conclusion and credit limits

These sources implement approval, command identity, effect presentation, and policy updates. They do not supply the missing neural encoder→joint law→NDU objective or a measured physical-cost bridge. The actual generation/controller caller must not count these policy heuristics, diff timings, or protocol projections as NDU evidence.

Seven exact canonical files are proposed for new full-read credit; all support files, repeated source reads, current-main identity checks, official API documentation, and this report receive zero additional credit. The parent accepted total remains 1,977 until Root independently accepts the ordered delta. No Rust test, compiler, formatter, H job, model, provider, or ordinary ref operation was executed.
