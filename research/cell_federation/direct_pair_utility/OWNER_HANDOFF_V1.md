# Native Agentd direct-pair current-owner handoff V1

Status: implementation and controls awaiting an independently reviewed source freeze. No build, test, model, provider, or formatter result is asserted by this document.

## Scope and actual caller

This successor closes a composition gap in the existing direct-pair verifier: a native caller previously had no path from the running Agentd product owner to the current learning writer and configured Replay source owner. It adds the process-local `SharedTerminalRuntimeRequestV1::OpenDirectPair` request and opaque `AgentdDirectPairMemoryHostV1` reply.

The request contains a bounded list of task IDs and existing Replay policy IDs. It contains no source text, authenticated principal, trust distribution, signing key, currentness flag, propensity, or candidate-set certification. Before queue admission the actual handle refuses an empty or greater-than-255 cohort, repeated task IDs, and repeated policy IDs. The unchanged queue retains its original capacity and admission behavior.

The running owner checks its existing Agentd identity, Fleet/readiness admission, cancellation, selected product policy and exact learning-sink identity. It reads each policy through the configured `AgentdSharedReplayHostV1`, which calls the real `CognitiveStore::read_shared_experience` with its configured consumer/workspace and Replay purpose. The returned task input is the exact content held by that original owner-produced receipt. A content digest does not grant a source use.

This capability is a local typed composition, not a serialized remote authorization service. The actual product bootstrap/configuration and authenticated caller remain responsible for attaching the correct existing owners. The exported owner type has private fields and no public constructor. Test fixture credentials do not establish that a live user or independently administered Observer has deployed this path.

## Same actual writer and selected-host fence

`AgentdDirectPairTrustOwnerV1` borrows current activated trust through the selected product's actual `IntuitionPolicyLearningSink` mutex and its actual `LedgerWriter`. The added writer method only invokes a synchronous read-only callback on the already owned activated trust. It does not allocate risk, write ledger records, rotate trust, or create another writer.

The original selected-host predicate is factored without changing its conditions. Normal product append paths retain their original blocking writer behavior. This read-only direct-pair path uses `try_lock`: busy and poisoned writers refuse promptly. It never waits on another model/provider action, recursively acquires that mutex, or holds the mutex across Memory I/O. The callback contract permits only bounded verification and cannot return a borrowed reference to the temporary trust reference.

Each read checks the current selected-host identity under that same mutex, actual runtime liveness, cancellation, current Fleet/readiness admission, agent and spawn-generation identity, and agreement between the selected policy's verifier trust digest and the actual writer's trust digest. The actual policy-adoption CAS uses this same writer lock. A capability retained across a selected-policy change is refused. Runtime liveness uses a separate owner-only Arc: the existing model-namespace Arc can remain alive through returned model handles and is therefore insufficient as a liveness fence. No returned model or input handle holds the new strong lifetime. The initial trust-root binding is preserved; adopting another trust root requires a new authorized composition.

A writer with identical trust bytes is not interchangeable: its Arc identity must be the configured product sink. Distribution-only rotation with the same trust contents changes the recorded distribution identity. A previously compared result is refused on final read after that rotation; a fresh comparison may validate under the actual new distribution. A trust-content change which leaves the selected policy's verifier stale refuses this capability rather than substituting the caller's preferred snapshot.

## Two explicit time units

`DirectPairVerificationTimeV1` has private fields and named constructors. The compatibility library path retains its prior Unix-second evidence convention. The native Agentd path samples the real `authbus_ingress::now_ms()` once while holding its actual writer, then derives:

- signed-evidence verification time: that unchanged Unix-millisecond value;
- Memory/source-window and original-outcome time: integer floor of that same value divided by 1000;
- explicit evidence-unit tag: `AgentdUnixMilliseconds`.

No original signed timestamp, grant expiry, principal validity window, or source receipt is converted to make it pass. The new `verify_direct_pair_observations_at_v1` consumes this explicit clock. The old verifier remains a Unix-second wrapper. Native controls exercise second/millisecond interchange refusal using the actual owner and original fixture signatures.

## Checks around asynchronous source work

Construction checks the current trust owner, revalidates the original Memory receipts, then checks the selected owner and source windows after the final await. `input_for_task` checks before and after the actual Memory revalidation. `current` validates the exact plan/source binding, revalidates every original Memory use, then reads the native owner and original source windows.

`admit` checks the real Generator/Evaluator evidence before and after source I/O, requires the same actual distribution identity, and retains the final explicit clock. It is intended immediately before the caller's existing execute-once claim; its result is not a reusable lease.

`compare` verifies the exact artifact pair, frozen plan, original observation records, supplied original claim identity, actor separation and scoped cost semantics. `revalidate_after_comparison` rechecks actual source owners, the same original distribution identity and all three original signatures after comparison/receipt construction. It performs no execution, re-observation, re-signing, reservation, source grant or credit write.

These are separate owner point reads. A source revoke may occur between the final Memory read and the final writer read. Fleet admission is also a separate point read. No method claims an atomic cross-owner snapshot or permission throughout a later asynchronous operation. Already returned input bytes cannot be recalled by revocation; later uses must call current checks again. The final successful selected-writer check is a currentness observation, not a promise against a future takeover.

## What remains open

The adapter does not connect the real deployment to the Python exact-rational reservation/prefix owner, create a prospective evaluator stream, execute candidate/parent arms, deploy an independent Observer, or persist a production comparison. It preserves the separate direct-pair/OPE/ProductQualification types. External-agent visible text remains unable to supply an unknown candidate set or true propensity, so no IPS/DR eligibility is inferred.

It does not solve distributed source truth, cross-owner transactions, cross-host consensus, economic allocation, or full-lifecycle net benefit. Existing direct-pair readbacks keep `DENY_ALL`, `production_reward_authorized=false`, `end_to_end_cost_complete=false`, and `full_lifecycle_net_utility_established=false`.

The adjacent cost-sign analysis remains applicable. A comparison cannot claim that its own not-yet-completed verification/persistence postlude has already been measured. This successor performs no new statistical admission or accounting transformation and does not set postlude cost to zero. Controls record command-level observed wall and kernel wait4 CPU separately from per-event elapsed wall; no difference or per-case allocation is manufactured.

## Finite controls and original retention

The registered O01–O11 unit controls use real isolated Fleet, CognitiveStore and durable learning writer files with the existing synthetic credential fixture. Their pair records honestly state both arms NotStarted, quality Pending, every cost unknown, and no actual risk allocation or execution claim. Successful validation must remain MissingQualityAndCost with DENY_ALL.

O12 augments the existing `canonical_native_owner_adopts_once_and_next_provider_consumes_changed_prediction` integration case. It compares a pending direct-pair record before the existing real training/adoption CAS, requires the old capability to refuse afterwards, and obtains a fresh capability from the current runtime. This adds zero provider, Observer-action, training, publication or prediction invocations. The original case's two mock-backed physical provider calls and original model operations remain the original case, not a newly measured paired-benefit experiment. Its existing censored outcome and synthetic/DENY_ALL boundary remain.

When the evidence-root environment is supplied, each unit fixture disables TempDir cleanup before setup. Every event uses a separate create_new, write, sync file; a later failure does not append to an uncertain prior file. Original validation payload/signature bytes, actual owner directories, original trust-rotation bytes, complete stdout/stderr and JUnit are retained. The integration root is retained after its existing startup, explicitly not before. An incomplete event/command is not a successful control. The caught writer-poison panic is intentional original stderr and must remain visible.

O08 retains a test-only strong reference to the actual namespace also held by production model handles, then aborts and joins only the already owned Tokio runtime task. It requires that namespace to remain live while the separate owner-only lifetime ends; input and final comparison must still refuse. This is an explicit identity-retention fixture, not a loaded-model execution. It does not signal or kill a Rust command. The outer registered Rust commands finish naturally according to repository policy; owned-process collection records original wait4 outcomes and any unresolved tails.

## Source and dependency contract

Source base: 56ccc49c1ac10cff0a28dc45923754bc88f9ac84. The tested source remains an uncommitted overlay until its later normal source commits; every pre-commit test receipt must retain `tested_source_commit=null`.

The Agentd dependency enables the existing intelligence-eval `direct-pair-memory-host` feature. Tests add the already locked workspace `pretty_assertions` dev dependency. The full lock preserves all 1525 package identities, versions, sources and checksums; only Agentd -> pretty_assertions is added. Its pre-existing time edge remains. Bazel receives the explicit existing feature/dependency and shared integration compile-data source. The normal Bazel lock-update gate is required despite no new third-party version.

The scoped gate covers the three changed crates, with the actual CLI build prerequisite for Agentd integration. No workspace-wide test run, old standalone Python DirectPair/prefix replay, numerical campaign or external model activation is scheduled. Failures, stock nextest retries/skips and original lock/gate results are retained separately. After the accepted gate, scoped fix and repository format run without repeating the controls. Actual frozen argv, source inventory and receipt acceptance are specified by the separate execution protocol.
