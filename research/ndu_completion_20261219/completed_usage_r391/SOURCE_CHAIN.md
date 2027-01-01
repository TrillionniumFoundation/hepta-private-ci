# Source closure and cancellation schedule

## Fixed identities

Base 8835664f9220e3d598daf6cfa5aa5d1f5d7916ae. Session mod=5bdd0b54c0ac7c1ca98edbfaf901630df7528545; turn=cc1997a810846dd6c7607685f437e53210dc7576; task lifecycle=49522d88b0b2e1592768835a07fffb6acf8d65f9; rollout integration=d9fc921348a71b85e918e9ca25e9815a75ae1b17. Full source and all remaining pins are in SOURCE_IDENTITIES.json. These identities are for this frozen source, not a declaration that moving main is tested.

## Real caller chain

RegularTask::run calls the actual run_turn/sampling chain. run_sampling_request uses try_run_sampling_request and the existing ModelClientSession mapper. The mapper records provider-policy/encoded-request terminal state before it forwards Completed; those awaits are intentionally unchanged and outside the local admitted-Completed guarantee.

try_run_sampling_request waits for a stream event, rejects Err/EOF, and uses gate_first_provider_output for the first outer event. That gate checks attached task/turn and recovery identity under its existing active-turn guard. After a preceding Created, later Completed reaches its match arm. record_turn_ttft_metric ignores Completed before its own mutex await.

Before the fix, Completed called flush_assistant_text_segments_all, send_event(RawResponseCompleted), then record_token_usage_info. send_event calls send_event_raw; persistence precedes deliver_event_raw and its tx_event.send await. record_token_usage_info acquired the Session state lock before record_rollout_budget_usage. Each can be a cancellation boundary.

Session::spawn_task owns the actual task-body JoinHandle. handle_task_abort cancels the task token, waits the existing 100 ms grace interval, calls handle.abort(), and then continues the existing bounded quiescence/abort/event path. RegularTask has no custom usage-replay abort hook. Abort markers and terminal event persistence do not reconstruct omitted completion usage.

## Counterexample and repaired schedule

1. One attached task accepts Created; the existing first-output gate succeeds.
2. A valid Completed with 30 weighted units is pulled by the outer sampler.
3. RawResponseCompleted persistence/delivery cannot finish (the regression uses a full real event channel); before this patch shared remaining=100.
4. The normal Interrupted abort reaches the actual JoinHandle abort and drops that pending body; no completion usage replay exists.
5. After this patch the same admitted arm first saves the original synchronous charge Result and remaining=70, then executes those same awaits. Dropping the body leaves remaining=70.

The test uses current-thread execution and an actual observed budget value, not a claim that one yield_now orders two unrelated tasks. Its bounded receiver is a test-only timing barrier. Existing production persistence remains another source-reachable wait; no artificial storage fault or real remote provider is used.

## Order and result preservation

Before: analytics → flush → Raw event → state update → budget → contributors → budget Result.
After: budget (saved Result) → analytics → flush → Raw event → state update → contributors → saved Result.

The order among analytics, flush, Raw event, state update and contributors is preserved. The budget effect deliberately moves earlier. Neither a temporary event nor a contributor can be used as a rollback token. The saved Result is an owned CodexResult<()>, not a boolean substitute. Ordinary record_token_usage_info also charges before its state wait, then reuses the same noncharging state/contributor implementation. The after-budget method is private to the Session module family and has exactly those two production callers.

The existing post-loop drain, token-count emission and cancellation precedence remain unchanged. This patch does not turn aborted work into success, guarantee terminal delivery after cancellation, or introduce a provider retry.

## Duplicate and invalid data

The outer loop breaks on its first Completed regardless of Ok versus budget Err; its post-loop code never polls another provider event. The ModelClient mapper itself may terminate after committed provider terminal state. Both are preserved. A second duplicate SSE event is an end-to-end no-extra-charge regression, not a claim that both events necessarily become outer Completed arms.

The original budget implementation validates finite nonnegative explicit units before incrementing its std::Mutex-owned counter. Negative units are rejected with the same Fatal. Exhaustion increments and returns the same SessionBudgetExceeded. No new deduplication store, fee normalization, cap or threshold is invented. No universal exactly-once property across separate attempts or restarts is claimed.
