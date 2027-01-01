# Completed usage accounting before cancellable presentation — SOURCE_ONLY

Repository: TrillionniumFoundation/hepta-private-ci
Frozen production base: 8835664f9220e3d598daf6cfa5aa5d1f5d7916ae
Execution: 0 H / 0 Rust parsing, compilation, tests, FIX or FMT / 0 model or provider execution / 0 ordinary ref writes.

## Concrete defect and change

The existing outer sampler accepts a response event through its existing first-provider-output gate and dispatches ResponseEvent::Completed. Before this patch it awaited assistant-text flushing, RawResponseCompleted persistence/delivery, and the SessionState mutex before charging the shared Session rollout budget. The actual task abort path can abort the task after its unchanged 100 ms grace interval. A dropped completion future could therefore lose accounting for usage that the outer sampler had already accepted. This is a source-reachable cancellation schedule, not an executed loss or a claim about provider billing.

The Completed arm now synchronously calls the existing record_rollout_budget_usage and retains its actual CodexResult. It then keeps the original analytics, text flush, RawResponseCompleted, token state and extension-contributor order. The extracted token_usage module consumes that saved result without charging again. The ordinary record_token_usage_info entry also charges before its first state-lock await.

Five Rust paths change. The large Session module loses its existing 36-line accounting method block; the equivalent state/contributor body and the two genuine entry paths live in the new 55-line private token_usage module. No error is stringified or reconstructed. No budget formula, fee, limit, privilege, transport, provider request, retry, deadline, cancellation priority or owner-admission rule changes.

## Admission and error boundaries

- The first Completed handled by one try_run_sampling_request attempt reaches the existing break in either the success or error branch. Later terminal events in that same attempt cannot charge through this arm.
- The existing first-provider-output gate can reject a detached task before this arm. Turn timing returns None for Completed before any timing-state mutex await; this patch does not move accounting across an additional timing await.
- Some(usage) invokes the original shared budget exactly once on this path. None invokes it zero times.
- Invalid explicit budget units retain the original Fatal and do not mutate the budget. Valid exhausted usage retains the original SessionBudgetExceeded after charging the original amount. The token-state update and contributor calls keep their old position before propagating that saved error.
- Cancellation/drop after the synchronous charge retains the shared budget effect. Dropping a future can discard its return value; this patch does not promise delivery of an error object or a completion event from an aborted future.
- Transport/provider-policy terminal observation before the outer gate remains outside this accounting boundary. This is not global response-ID deduplication, cross-retry exactly-once provider billing, crash durability, or an assertion that every remotely generated token reaches this host.

## Regression source

Two dedicated unit test functions and one existing integration module with two test_case instances are added. The primary unit test runs the real HTTP/SSE mapper, outer sampler, Session::spawn_task and abort_all_tasks, with a capacity-one test event receiver held full. It checks the real shared budget before releasing the event barrier and again after the real task-body future is dropped. The production channel's normal capacity is unchanged. The fixture proves accounting despite an outstanding event-delivery operation; it does not claim an instrumented observation of an exact internal syscall.

The second unit test holds the real SessionState mutex and manually polls record_token_usage_info once without an intervening await, observes the changed real budget, drops the pending future, and checks it again. It distinguishes moving only the outer call from fixing its own initial mutex window.

The integration cases send two terminal events through the normal mock-SSE client and submit a second turn. They assert the real request's reminder, original error classification, request count and no retry for invalid units. All prior tests remain byte-identical prefixes/modules, including provider-unit weighting, shared subagent usage, exhaustion, compaction, rollback and contributor notification.

These definitions have not run. Existing loopback skip_if_no_network conventions are retained; a later skipped regression is not evidence that its cancellation or duplicate case passed.

## Source provenance and review

Full before/after files, full supporting sources, exact scoped read ledger, all original gate contracts, immutable original responses and saved metadata checks accompany this packet. Full file retention is not full semantic coverage of every support file. The accepted fixed-85f canonical ledger remains 1977/3898, remaining 1921; this repair contributes zero new canonical credit.

The root AGENTS and normal runner/lock/toolchain contracts fetched at this base are byte-identical to the earlier reviewed realtime source packet a251c21de666bf62636515024b80be160645423f. Deeper AGENTS paths and the two new source paths were read as absent. Any later branch must perform exact before/absent guards again.
