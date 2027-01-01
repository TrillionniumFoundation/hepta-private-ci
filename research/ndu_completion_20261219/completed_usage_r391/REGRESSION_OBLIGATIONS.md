# Regression obligations — source only

| Case | Actual interface and discriminating observation | Expected original behavior | Scope |
|---|---|---|---|
| completed_usage_survives_abort_while_raw_event_delivery_is_blocked | Real loopback HTTP/SSE → ModelClientSession → try_run_sampling_request, attached by Session::spawn_task; capacity-one real event queue prefilled; observe remaining=70 before releasing it; real abort_all_tasks drops body | Charge remains behind Raw event; pre-release budget observation cannot reach70 | Real task-body cancellation with outstanding event work; no claim of instrumented exact read/send syscall or real provider execution |
| usage_accounting_survives_drop_while_session_state_is_locked | Real state Mutex held; manually poll actual record_token_usage_info; assert Pending and shared budget70; drop future then guard | Pending state lock leaves budget100 | No Tokio MutexGuard crosses an await in the fixture; no isolated mock counter |
| first_valid_completion_only | Actual test_codex request receives Completed30 then duplicate70; second turn request must retain remainder70 and no Error | Existing uniqueness behavior should remain unchanged | Compatibility through actual mapper/outer consumer; no cross-attempt response-ID claim |
| invalid_completion_does_not_charge_a_later_duplicate | First Completed explicit units−1; exact Fatal and Other, only one request, following duplicate not charged; second turn's actual reminder100 | Existing validation and no-retry behavior should remain unchanged | Invalid budget units, not an assertion that arbitrary malformed provider payloads are accepted |

Two unit functions plus two parameterized integration instances: four intended instances, zero actual executions. All existing tests remain; no test filter is introduced. Ten seconds is the new cancellation fixture watchdog, not a production timeout change. The integration wait helper retains its original bound.

The default Session fixture's HeptaTurnRecovery-disabled condition is asserted before the task starts. This is an explicit fixture precondition, not a production feature change. A normal later run must expose any fixture/precondition failure rather than relax the gate or suppress the assertion.
