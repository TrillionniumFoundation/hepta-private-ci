# Pre-execution amendment A1: retain and qualify actual attempts

This amendment applies to the unchanged F01–F12 design, numerical source, expected nested-call counts and original stock retry policy. It was prepared before any feature-expansion compilation or test execution.

The initial staged runner counted complete and aborted internal traces. A failing test process can exit before either trace is emitted. A later successful stock retry can then leave one complete trace. Its uniqueness alone does not establish first-attempt execution or total internal work.

The operative runner therefore also examines the original fresh JUnit bytes retained by the existing collector. Each registered new control must have exactly one testcase, containing only recognized successful output/property nodes. Failure, error, skipped, flakyFailure, flakyError, rerunFailure, rerunError and unrecognized node representations refuse first-attempt qualification. It separately requires an actual plain PASS status for the exact registered test name, and rejects original retry, flaky, failure or other non-plain status evidence for that name. Every inspected original status line retains its byte origin and digest.

FIRST_ATTEMPT_EVIDENCE.json is written before a refused qualification is raised. A refusal or ambiguous attempt leaves unobserved internal calls unknown. All complete and aborted traces, raw output, JUnit, command wait4 usage and failure receipts remain available. No missing marker is converted to zero work, and no retry is silently counted as the only attempt.

The four numerical implementation files, three export bindings, twelve test definitions, expected call totals, command flags and timeout remain unchanged. No additional numerical trial or model call is introduced by this amendment.

## Primary format references

- https://www.nexte.st/docs/features/retries/ — nextest records failed attempts of eventually successful tests as flaky results and reports corresponding JUnit nodes.
- https://www.nexte.st/docs/machine-readable/junit/ — nextest emits one testcase per test in a workspace JUnit report.

These references support the format interpretation. The qualification itself uses the actual retained report and original status lines from this run.
