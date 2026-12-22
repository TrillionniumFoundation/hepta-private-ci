# Network registration ownership: whole-source audit and minimal repair

## Result

At fixed22e9 commit 22e9f7df460818ba9aaeadd0e08961ca1e81abda/tree092e11e2f82905aa9703c3b098e97b69be7d5b0f, three complete files were read: tools/orchestrator.rs184757bb146da53bf93a5ef848ab96a0d826087c, tools/network_approval.rs13f8a2b3755f6b6cd4fea9d03d57d3ea2eef9f28, and tools/network_approval_tests.rs95ac30a4064066a3e7775a2de5021d4b6f3c88e7. Total93,645bytes;26source test methods,0native executions.

NETWORK-APPROVAL-REGISTRATION-DROP-01 is a concrete local ownership gap: after actual begin_network_approval installs an active registration, dropping the task while awaiting tool.run can discard Active without removing its service-map entry. Normal process cleanup exists but does not own that earlier window. Independent fixed-source peer5d6ac266cd6c0878c6fcf3ff742188d970ee445f/report0c3a1657e61c2aba8da7a21e456eeafb418746de confirms this. No production incident, permission bypass, cancellation frequency or native failure is asserted.

## Actual control chain

Orchestrator admission, sandbox selection, initial attempt and one eligible escalated retry are explicit. Owner network policy, granular permissions, never-ask rules, strict auto-review and real denial classification constrain retry. No unconstrained retry loop or automatic network-policy bypass was found. begin_network_approval precedes awaiting tool.run; conversion to Deferred and explicit finish-on-error occur only after that await. Successful attempts transfer Deferred for later denial handling.

Instant durations are per-attempt telemetry. This module does not establish one remaining deadline across queue, approval, retry and finalization. No separate deadline defect is asserted without an outer contract.

The service owns active calls, outcomes, pending-host generations, session allow/deny caches and a policy-commit lock. Exact execution attribution and environment matching precede use of a call. Multiple untagged active executions are ambiguous, not guessed. HostApprovalKey contains environment, lowercased host, protocol AND port; pending keys also include turn and execution. The previous lightweight host/protocol context must not be mistaken for loss of port throughout the real service.

Session policy commit coordinates persistence with the in-memory cache; copying approved hosts replaces the target cache. This is not proof of arbitrary cross-module/crash/cancellation transactionality. The full26source methods cover key isolation, pending-owner cancellation, generations, denial precedence, active attribution, bounded rejection and repeated explicit finish; none tests Active or last Deferred-owner Drop.

PendingHostApprovalOwner already fails abandoned waiters closed and removes its own pending generation. It does not remove active_calls; its existing test subsequently calls deferred.finish. Separately, full support e01e115e7863a12c307c69bfbca6b284e600fabd defines ExecutionScope Drop, which removes the proxy-state attribution token and closes a watch channel used by remote reviews. That cleanup is real, preserved, and distinct from the service active_calls table.

## Source-reachable early cancellation

Fixed caller bindings are in e662ea022c94c0866701f72f4d871dda94503dec. CoreToolRuntime defaults waits_for_runtime_cancellation to false; the complete actual ExecCommandHandler implementation does not override it. Relevant nonterminal false-flag branches in parallel.rs abort and join dispatch. The real UnifiedExecRuntime has awaited remote configuration/capability, sidecar and process-open operations after registration.

The manager obtains Deferred, a denial monitor and a process entry only after the orchestrator await returns. InitialExecCommandGuard manages a boolean and metrics, not this registration. Normal manager unregister, repeated finish,100ms late-denial grace, monitor, pruning and termination routes remain valid. They do not provide a local owner in this earlier interval.

If the session service remains alive, a stale active entry retains its call/token and contributes to subsequent attribution counts. No real traffic, surviving process, leak rate or indefinite retention beyond service destruction is claimed. Caller/support sections receive0new whole-file coverage; parallel's complete77,062bytes were received but only its production cancellation section is newly scoped-read.

## Minimal repair

Product eaedeebd13a595d60c5cd9caec0da709426e1276 adds an independent Arc<NetworkApprovalRegistration>. The service map holds the call, never this owner, so it cannot itself retain the cleanup owner. Synchronous register_owned_call creates the call/owner then inserts under the existing mutex. Actual begin returns Active with the owner without an intervening suspension. into_deferred moves the same Arc; Deferred clones share it.

The owner's final Drop compares the stored call and captured call by Arc::ptr_eq while holding the same calls mutex. Only that matching generation is removed, with its outcome; cancellation happens after unlock. There is no strong_count race. A newer replacement is untouched. Explicit finish already removes the call; subsequent owner destruction therefore does not turn normal success into cancellation. Original OnceCell denial caching and token fallback are unchanged.

Policy rules, outcome strings, pending-host owner, proxy scope, late-denial grace and normal manager cleanup are not rewritten. Explicit ID-based finish behavior is preserved; the new generation guarantee concerns abandonment Drop. It is not a general UUID-collision proof or cleanup of every independently retained pending/process state.

## Real before/after regression design

Identical appendfe72dd5fb5994897cdd5da0111aa3b0a141532b3 runs the existing make_session_and_context fixture and actual begin_network_approval. The real proxy builder has managed_by_codex(false), a static configuration reloader, and never invokes proxy.run or sends a request. Fixed builderc723686fed75b1eb8cc3b447af15619543a75432 confirms that branch does not bind listeners. Local initialization performed by the existing session fixture is not replaced by a stub or described as having no filesystem work.

Five methods:
1.active_network_registration_is_released_on_drop: actual begin is visible, drop Active must remove and cancel. Old semantic sentinel ABANDONED_ACTIVE_REGISTRATION_RETAINED.
2.deferred_registration_survives_one_clone_and_releases_last: first clone drop retains live registration/token, last removes/cancels. Old sentinel ABANDONED_DEFERRED_REGISTRATION_RETAINED.
3.owned_network_finish_reuses_outcome_and_preserves_success: repeated finish through two actual owners preserves success or exact denial, later drop does not cancel a successful call. Old positive control.
4.stale_network_registration_drop_preserves_replacement: deliberately replace the same ID with another call/outcome; old-owner Drop must retain replacement identity/token/outcome. Old positive control; no real UUID collision is implied.
5.aborting_registered_attempt_removes_its_active_registration: actual begin reports its ID through oneshot, then owns Active across a deterministic pending await. Real Tokio abort/join must remove it. Old sentinel CANCELLED_ATTEMPT_REGISTRATION_RETAINED. This tests actual registered-object future Drop, not the complete shell/remote dispatcher.

Old testoverlay7114c62c8141164306b9548ace0d0a6272278879 is original tests plus append. After35026ccde0eb8cf8a3acbe97869165017cd1ea68 additionally supplies None for the new optional-owner field in only two old manual Deferred fixtures. All26prior method bodies otherwise stay byte-identical; all five new methods use the same actual old/new entry points.

Native gate: old2positive pass; old3 fail only at the specified semantic assertions; after5pass,0skip. Compilation, setup, timeout or configuration errors cannot count as old counterexamples. No native result is asserted here. Complete patch9a6bc338e2a8d8673f3cabc76c61c2fc22b7bd6f replays both versions without modifying the historical source. Native execution/actual formatting/publication remain ROOT-owned.

## NDU and coverage boundary

Actual environment permission state, host-session cache, pending decisions, active registration identity, cancellation and remaining time/cost constrain any action-dependent forward transition. No latent-only Markov sufficiency or differentiable approval law follows from these sources. Repairing one real lifetime invariant does not supply encoder credit, simultaneous allocation or a trained global-NDU model.

Only three original sources are appended:3843→3846/15206, remaining11360,core398/704. New after-images/tests and all supporting reads/evidence earn0fixed-snapshot credit. No H/ref/workflow/native/model action occurred. The full repository is not semantically audited.
