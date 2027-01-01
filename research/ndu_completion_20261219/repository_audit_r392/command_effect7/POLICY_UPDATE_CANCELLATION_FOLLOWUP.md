# Policy append cancellation: narrow source obligation

Status: source-reachable cancellation window; no execution, no incident claim, no patch in this audit packet.

## Fixed source and real call chain

The complete baseline/current-main exec_policy.rs is f24b062469d579929739c2cb4221661499ca9248 (39,414 B), equal at fixed85f and main8849d1af11a157f8d8a7fb8965f1df3048d6e9c7. The supporting caller snapshot is research8835664f9220e3d598daf6cfa5aa5d1f5d7916ae.

For exec approval, session/handlers.rs::exec_approval (196–224) awaits Session::persist_execpolicy_amendment; that method (session/mod.rs 2529–2545) awaits ExecPolicyManager::append_amendment_and_update. The supplied decision is only notified afterwards, with a warning on a persistence error.

For network approval, network-proxy/http_proxy.rs::http_connect_accept (267–285) wraps evaluate_host_policy in NetworkRequestDisconnect::track_http_request. network_policy.rs (338–356) awaits the configured NetworkPolicyDecider. core/tools/network_approval.rs::build_network_policy_decider (1010–1025) directly awaits handle_inline_policy_request. The approved NetworkPolicyAmendment branches (854–950) await Session::persist_network_policy_amendment, which awaits ExecPolicyManager::append_network_rule_and_update after live proxy mutation.

request_disconnect.rs::track_http_request owns the policy future; its guard publishes elapsed disconnect metadata before that future is dropped. This code intentionally supports an abandoned request. This audit has not read all server/runtime transport teardown paths and does not assert that every TCP disconnect drops a particular future at a particular point. Dropping/aborting the owning asynchronous operation while the append await is pending is the precise lifecycle precondition.

## Minimal source counterexample

1. A reaches append_*_and_update, acquires the one-permit borrowed semaphore guard, and starts the blocking append closure.
2. A's async caller future is dropped after that worker has started but before the JoinHandle await completes.
3. Dropping the JoinHandle detaches the worker; dropping A's borrowed permit releases this manager's update serialization. The worker may still complete its authorized disk append.
4. The policy.store code occurs only after the removed await continuation. It is therefore never run by A, even when the disk append succeeds.
5. A later current() can observe the old policy while the policy file includes A's amendment. Another update can obtain the manager permit before A's worker has quiesced.

No conclusion about corrupt file append, disk atomicity, rule precedence, or cross-process lock behavior is inferred without the blocking writer's own source. A later unrelated append is not proved to reload the omitted file amendment: these two methods clone current(), not the file, for their memory update.

## Counterevidence and bounded claim

Session::persist_network_policy_amendment holds its managed proxy refresh lock, checks the approved host, and mutates the live proxy first. Its on_policy_applied callback is invoked before later fallible persistence awaits. PendingHostApprovalOwner stores that drop decision, removes only an Arc::ptr_eq matching generation, and publishes to its existing waiters. This closes some live-response and same-host cleanup hazards. It does not transfer the ExecPolicyManager permit or in-memory commit into the started disk worker.

Thus the finding is not described as a demonstrated permission bypass or production loss. It is a persistent-file/current-policy completion mismatch under cancellation. The file and memory operation require an owner that survives an authorized operation's awaiting caller.

## Smallest candidate direction to inspect next

Move the update transaction's lifetime into the started blocking operation: use owned shared policy/semaphore state, acquire an owned permit before submission, and transfer both that permit and the existing append→typed-result→memory-publication sequence into the one closure. The permit must cover the worker's entire outcome and publication. Cancellation before submission must still have no write, and a dropped async caller must not spawn a replacement operation. The original file error/JoinError types and rule semantics must remain unchanged.

Before writing a patch, read all direct manager construction/field callers, the two blocking append implementations, their file ownership/locking contracts, existing update tests, and applicable AGENTS. A meaningful regression should freeze the actual disk transaction after it starts, drop the awaiting owner, and verify both pending serialization and final current()/reloaded-policy agreement; include a later second amendment and the original error path. Do not replace that with an isolated semaphore test, a longer sleep, or an authorization-policy change.

## Official Tokio contract used

The exact-version API pages successfully returned tokio1.53.3:
- https://docs.rs/tokio/1.53.3/tokio/task/fn.spawn_blocking.html (retrieval turn777907981view0)
- https://docs.rs/tokio/1.53.3/tokio/task/struct.JoinHandle.html (retrieval turn777907981view1)

The first states that a started blocking task is not stopped by abort; the second specifies detachment on JoinHandle drop. These API facts support the lifetime analysis but do not constitute a test of this repository. No external document body is republished here; the exact URLs, retrieval references, and this limited paraphrase preserve the source attribution.
