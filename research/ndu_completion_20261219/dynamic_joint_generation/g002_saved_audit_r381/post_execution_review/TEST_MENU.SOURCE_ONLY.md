# SOURCE_ONLY regression menu

No tests in this menu have been executed. All use isolated stdlib fixtures; no real original ZIP, Tensor deserialization, model, SDK, normal ledger or provider is needed.

1. Inject fdopen failure and a simultaneous close failure before ZIP construction. Assert first_error remains the fdopen exception, close is a secondary error, the original exception is re-raised, and no archive member read occurs.
2. Inject only fdopen failure with successful close. Assert one close attempt and no substituted exception.
3. Mock the owner's clock, signals and direct child. From owner-relative time 228, let both waits time out. Assert at most TERM+KILL once, total requested waits <=10 seconds, direct terminal unknown, and a second end_child/finally does not request another wait or signal.
4. Start cleanup at owner-relative time 235. Assert absolute cleanup deadline238, the first wait at most3 seconds, the next wait0 if the budget is exhausted, and no extension of external240.
5. Return a direct-child exit during either first cleanup wait. Assert that observed exit is retained and later cleanup is a no-op; do not equate direct-child exit with process-tree quiescence.
6. Provide a valid indexed reference to a different saved member for each of initial_current, gradient_point and current_binding. Assert the exact role join rejects it before any PT parse.
7. Use the six actual frozen metadata references. Assert all exact role filenames match; this metadata-only check has already been recorded separately and must not be counted as a new scientific or Tensor-byte audit.

Before any fixture qualification, bind the new candidate/support source hashes and capture the complete stdout/stderr/exit in an isolated normal code-test operation. Preserve the original executed v1 files and audit records.
