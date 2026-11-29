# Newline-framed supervisord completion

## Observed failure and scope

The official Mac ARM job [141410851665](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46283413248/job/141410851665), associated with source head a4f7ad5974ec15713dc0c0492dd11009de2cd90b, failed the original daemon_product target. Its sole case, product_binary_is_single_instance_owner_only_and_bad_frames_are_isolated, returned "Socket is not connected (os error 57)" after 0.25 seconds. The full decoded job log is retained.

That same job passed exec-server-forward-test in 16.7 seconds. The earlier forward timeout and this new daemon failure are distinct observations. The original daemon error had no operation context; the evidence does not identify which specific half-close or other I/O operation returned it.

## Change

The production control protocol already completes a request at newline. serve_connection retains its original current-user peer check, take(MAX + 1) bound and read_until(newline). It writes a complete bounded reply and closes the response writer. The client therefore need not successfully half-close its own write direction before reading that reply.

This patch removes that redundant prerequisite from SupervisordClient::send and from the two product-test frame helpers. A peer may already have replied and closed by the time a client attempts shutdown; such a shutdown error must not replace validation of the available reply.

The oversized helper still writes all 65,537 original bytes. The original server reaches MAX + 1 and rejects without requiring client EOF. The helper still closes on return. Bounded malformed-frame helpers still require a complete newline-terminated JSON error reply.

The patch adds error contexts to existing operations so any subsequent failure identifies its stage. It does not ignore I/O errors, accept incomplete responses or retry an operation.

## Preserved behavior

- Original full writes, production connect/write/read deadlines, response size bound, schema and request identity checks.
- Every original malformed JSON, unsupported schema, zero request ID, unknown field and non-reflection assertion.
- Original socket and lock owner modes, second-instance exclusion, subsequent health checks, restart epoch, roster and termination assertions.
- Original 65,537-byte input, helper three-second I/O limits, ten-second startup deadline and two-worker test.
- Production peer authorization, server implementation, process identity and all CI settings.

The production change is one removed shutdown call plus an explanatory comment. The remaining two shutdown removals and error contexts are in the existing integration test. The final patch changes two files, with 32 added and 10 removed lines.

## Actual local validation

The local full source snapshot had tree 024c02484fe9b8556bfae02a7b9eb4e311665e2e, exactly matching published a4f7ad5. Local source-only commit f21bfeb is not represented as upstream ancestry.

The original command was run once:

    just test -p codex-hepta-supervisor --test daemon_product --locked

It compiled the actual candidate and test. Execution then failed because the current Linux environment rejects Unix socket creation: the daemon reported EPERM and the original readiness deadline expired. Both automatic attempts remain in the full log: 0 passed, 1 failed, 0 skipped; nextest exit 100. Total invocation time was 168.512146041 seconds, including compilation and both original attempts. This is not a runtime pass, nor a reproduction of Darwin error 57.

The recorded sources stayed unchanged throughout the command. The final original just fmt and git diff --check both passed. Formatting only wrapped the added error contexts in the test; production source bytes did not change. No tests were rerun after final formatting.

Independent static review confirmed the framing, original assertions, bounds and deadlines. It also explicitly limits the causal claim: this eliminates a permitted peer-close race that the protocol does not require, but does not prove which operation failed in the original context-free log. Exact-candidate native Mac CI remains required.

## Evidence

The binary archive includes the complete original Mac job log, local command/claim/result, all original retry output, initial and final patches, original and final source files, formatter records and independent review. A manifest within the archive pins every member. The outer manifest pins archive and source identities.

No local permission restriction, production gate, timeout, retry, ignore, assertion, source policy or repository file-size limit was weakened. The earlier native failure remains a failure; qualification belongs to the next exact published head.

