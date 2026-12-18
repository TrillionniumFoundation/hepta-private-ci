# Scheduler schema binding addendum: actual published caller, no execution

This is a static addendum to the retained45014-byte census draft. It does not
change or execute that source and does not authorize a new receiver, remote read,
verifier or model. Source commit:
622914d5d54edffefc03e893fb8e0d6069a41638
Repository: TrillionniumFoundation/hepta-private-ci
Prefix: qualification/wsp_theta200m_endpoint_byte_preservation_20261218_6016/controller_admission_20261218_v1/

## Actual source identities read

- source/byte_batch_orchestrator.js:10859 bytes,
  SHA2562edb8f23cbda45de1ed6d96950848a9d509f3431ed003d38d7925bf3ef61ecb3
  Git blob5d65854fb8a1eb45b6ae196f8f6cf82762eac8f9.
- frozen/BYTE_ORCHESTRATOR_CONFIG_FROZEN.json:4274 bytes,
  SHA2567f271d528ba18b353e2c16937de62d4dfc36654c64d13cbdd2488f6f7dd3e0f3.
- Actual admission pin is2734099 bytes and
  f27bc18a604c108f1d3ec0bd61abdbaa1b385e16e6f2e1ad71ec642ef4431cc5.
  This addendum reads its declared complete identity and actual published receipt
  sources; it does not reopen/re-run the2.7MB admission or4493-page parser.

The exact execution envelope uses timeout60s/kill-after5s, prlimit CPU30:35,
AS536870912 and NOFILE64, taskset CPU0, existing /usr/bin/python3.13 -I -S.
These are the outer caller's bounds. They do not replace the receiver-bootstrap
limits and do not establish that a child actually ran or exited.

## Exact local ledger grammar

The fixed scheduler root is:
endpoints_transfer/batch_transport_v1/scheduler

Its outer token is batch_0000_attempt_0001, derived from admission batch index
and attempt. Its inner controller token is batchSHA-attempt-0001.json. A future
adapter must derive the latter from the pinned admission; the two names are not
interchangeable.

| Directory | Actual producer shape | Required interpretation |
|---|---|---|
| network_requests | stage=network_request_frozen, full batch, attempt, admission, execution_envelope, source version/archive SHA, timestamp | Written before the h call. File existence does not prove network dispatch or return. |
| original_envelope_pins | hepta.theta-original-rpc-envelope.pin.v1; name/path/bytes/SHA; admission/index/attempt; response timestamp; transport_exception | Pin is written before all envelope segments. It alone does not prove full raw-envelope durability. |
| controller_requests | stage=controller_request_frozen; exact argv/command/stdout/stderr; index/attempt/envelope/admission | Written before local exec. It is an intent, not a Popen/process-terminal record. |
| exec_tool_receipts | hepta.theta-controller.original-local-exec-observations.v1; observations array; stdout/stderr; command_request path | The final actual observation must contain integer exit_code. Missing or session-only observation remains unknown. |
| controller_logs | create-only stdout.raw/stderr.raw | Useful originals, but their existence/size alone never proves process termination. |
| results | hepta.theta-sidecar-batch-controller.actual.v1; stage either transport_failed_without_receiver or controller_terminal with exact fields | Interpret together with the corresponding original envelope or exec+inner-delivery chain. |
| failures | state stage overwritten to orchestration_failed_or_unknown, error, halt_new_requests | Originalv1 loses previous_stage; stage/error text alone must not decide at which operation it failed. |

Successful data responses should use the inner source check and delivery metadata
when preparing a census index; there is no reason to reopen large Base85 responses.
The original pin/source-check SHA still binds the exact actual response. A small
failed RPC envelope may be read to establish the original error without model data.

The caller awaits put(network_requests) before storing its request and before the
h_read_multiple_files expression. It awaits the controller request put before
the exec expression. The published source therefore supports specific dominance
arguments when a retained rejection is demonstrably at one of those boundaries;
absence of a file/PID by itself is insufficient.

## Corrected actual observations

actual/FIRST_SIDECAR_READ_OBSERVATION.json has3724 bytes,
SHA256fd7afd4f298b9346b62d186d1be960a23c0e76c8bb5448b98a774646bb90f4d8.
The original batch0/attempt1 h call returned isError=true and INVALID_ARGUMENT.
The exact original envelope is1335 bytes,
SHA256f28e2281621df9d49a4df17840557616083fa8ed16754062acda68b4cef5537c.
Source and retained outcome agree that the receiver branch was not called:
receiver_invocations=0. This establishes no success of the batch data transfer.

actual/WORKSPACE_OFFLINE_PRE_NETWORK_FAILURES.json has3483 bytes,
SHA25609711fd8055eb567f870f11647b69ebdeea18ec5da61214d1fb932b0ca509c90.
It corrects the earlier provisional phrase 'two reads in flight'. The two scheduled
orchestrations(batch0/attempt2,batch1/attempt1) both failed at the first local
metadata put, before storing the request and before the network expression.
The retained source-defined observations report0 h calls and0 receivers for
that wave. These are not two unknown remote data reads. Possible local metadata
side effects remain separately subject to filesystem reconciliation; this
addendum does not pretend to have reopened those files.

The original single-copy PTY lifecycle is a separate identity from all these data
reads. None of the read API failures or local pre-network rejections can establish
or contradict the source-copy PTY exit. The census's proposed session_id/running/
exit_code adapter still requires the exact actual terminal provider shape before
it can be called qualified.

## Minimal future census adaptation

Preserve the current source and append a versioned scheduler-index adapter only
after the actual local originals are accessible. Bind the10859-byte source,
4274-byte config, original admission, both token forms and all relevant request/
response pins. Compare full expected argv/command and canonical paths, not just
selected booleans. Distinguish:
1. network intent only;
2. actual returned failure without receiver;
3. complete source-validated response before receiver;
4. controller intent without observed exit;
5. parent-observed controller exit plus qualified inner child delivery;
6. source-defined pre-network rejection with its retained exact evidence;
7. unresolved stage/unknown lifecycle.

An outer source result saying terminal=true cannot replace the inner parent
returncode/child/receipt chain. Conversely a qualified inner delivery cannot
prove the outer scheduler has stopped making future requests. Final manual
inventory completeness, stopping the scheduler, and residual ingress
reconciliation remain trusted operator responsibilities. The census must still
never fabricate manual_admission=true.

Actual work for this addendum: five already-published UTF-8 originals read,
complete source-byte SHA checks, static control-flow/schema analysis.
New census/receiver/verifier/remote-host/model/optimizer/DP calls:0.
