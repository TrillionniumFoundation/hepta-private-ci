# Exact owned-kernel cleanup: prepared, but live cleanup is blocked

The Colab numerical task is complete and its result is retained with verified
hashes. Its dedicated kernel remains present. The shared runtime has not been
unassigned.

The existing manager's `release` command is a whole-runtime operation. It
correctly refused this task with `RELEASE_REQUIRES_TASK_OWNED_RUNTIME`, because
the task reused a runtime and owns only its newly created kernel. This refusal
is retained in the execution receipt.

## Separate scoped operation

`owned_kernel_cleanup.py` is an additional, plan-bound helper for this precise
completed task. It does not change the installed manager, its ownership flags,
the account configuration, the selected release or the original job state.
It uses the existing manifest-verifying dispatcher and the unchanged account
backend. The only cloud mutation in the helper is the documented Jupyter
operation `DELETE /api/kernels/{kernel_id}` for the exact owned kernel ID.

The official [Jupyter Server REST API](https://jupyter-server.readthedocs.io/en/latest/developers/rest-api.html#delete--api-kernels-kernel_id)
defines that operation and a 204 completion response. The helper independently
reads the kernel inventory afterward; a request return or exception is not
treated as proof of absence. The pinned Google SDK's
[`ColabRuntime.stop`](https://github.com/googlecolab/google-colab-cli/blob/d2d97794941723ab806c0f3642416691a951ec7d/src/colab_cli/runtime.py)
catches shutdown exceptions, so that convenience method is not used as the
completion oracle.

The private plan binds the original account, provisioning key, endpoint,
kernel and server/client sessions, profile hash, code and payload hashes,
completed job and retained result. Public files contain only the plan digest.

Before a mutation, the helper:

1. Verifies the existing dispatcher and complete selected source/SDK manifest.
2. Holds the original provisioning journal lock and a write transaction on
   the existing SQLite job ledger. The database is opened with `mode=rw`, so a
   missing ledger cannot become a replacement empty ledger.
3. Requires the original `owned_kernel=true`, exactly one kernel creation,
   no adoption of a baseline kernel, the original profile/session identities,
   and exactly the original successful job on this kernel. This stricter
   single-job rule also excludes every active or unknown job on that kernel.
4. Verifies the cloud terminal receipt and the exact result already fetched
   onto the orchestrator before releasing any resource.
5. Reads the live shared runtime, exact dedicated session and idle kernel.
   A nonzero or unknown client connection count refuses cleanup.
6. Persists and fsyncs a separate immutable mutation identity before one
   DELETE. A subsequent call with an uncertain outcome only reads the same
   kernel; it never sends another DELETE.
7. Reads the kernel inventory and assignment independently, verifies kernel
   absence and continued shared-runtime presence, and records whether other
   kernel IDs remain unchanged. An additional observe invocation is intended
   to provide a second independent post-read.

## Validation and the live blocker

The initial helper passed fourteen offline tests. They covered ownership and baseline rejection,
changed session identities, active/unknown or extra ledger jobs, missing
ledger refusal, SQLite writer exclusion, retained-output integrity, persistence
before mutation, lost responses, failed post-reads and no-replay behavior.
They are bounded protocol tests, not a claim of general production qualification.

The live read-only checks passed the original ownership, profile, successful
job, retained-result and dedicated-session comparisons under the original
locks. The kernel was idle, but the provider reported **one open client
connection**. The returned inventory does not identify that connection's
owner. The helper therefore refused with
`OWNED_KERNEL_HAS_CLIENTS_OR_UNKNOWN_CONNECTIONS`.

No DELETE was submitted, no mutation receipt was created, and no ownership
guard was relaxed. The first read-only probe also encountered an SSL error;
the subsequent authorized read reached the live inventory with ordinary TLS
verification. No certificate-verification override was introduced.

This task must retain the cleanup blocker until the original kernel is
observed without client connections, or the connection is separately identified
and its handling is explicitly justified. The result file and numerical
completion evidence do not depend on resolving this cleanup issue.

## Read-only client-lifecycle follow-up

The inspection helper and the installed manager backend use ordinary HTTP
requests for authorization, assignment and Jupyter inventory. They do not
construct `ColabRuntime`, start a kernel client or open a kernel WebSocket.
The helper closes its backend HTTP session in `finally`. Thus these inspection
calls do not themselves explain a new kernel WebSocket connection.

The inspected adapter source already invokes `provider.close()` from the
run operation's `finally`; the provider invokes
`runtime.stop(shutdown_kernel=False)`. In the pinned SDK, `stop` closes the
channels and the local kernel socket, but suppresses exceptions. The existing
receipts contain no separate successful WebSocket disconnect observation.
The previously recorded original adapter process completed with exit 0; that
is retained evidence, not a fresh observation of the remaining server-side
connection.

The dedicated server session ID and the client messaging session ID do not
identify an individual connection in the returned kernel inventory. The
Jupyter [message-header specification](https://jupyter-client.readthedocs.io/en/stable/messaging.html#message-header)
uses a client session ID across reconnects. Its equality therefore does not
establish that the one remaining connection belongs to the original process.
Creating another SDK client with that ID would create a new connection, not
give an authenticated handle to close the old one; no such client was created.

A single additional read-only lifecycle probe attempted to resolve the
original retained release and process identity. Its outer launch became
`launch_unknown`; the original identity was retained. Reading that job and
refreshing the original adapter's process status both hit the SSH original
deadline. There was no new-key replay or repeated inventory polling. The last
confirmed live observation remains the idle kernel with one connection.
No connection-level ownership proof or safe existing-client close handle was
obtained, so the blocker remains. `CLIENT_CONNECTION_LIFECYCLE.json` records
these facts without private operational identities.

## Independently reviewed current source

The later independent review repaired completion-state monotonicity, rejected
inconsistent old receipts before any remote read, and tightened plan/job/session
identity checks. The current helper passes 22 local mock tests. See
`KERNEL_CLEANUP_INDEPENDENT_REVIEW.md` for the precise changes and conditional
no-replay reasoning, and `KERNEL_CLEANUP_CURRENT_REVIEW.json` for current hashes.

These changes have no new live qualification. The original private plan and
`KERNEL_CLEANUP_REVIEW.json` still bind the initial source and its historical
read-only observations. The current helper correctly rejects that old plan
with `HELPER_HASH_MISMATCH`. A later operation must first freeze the reviewed
source under the same original business resource identity and receipt history;
neither source revision nor a new plan may reopen a completed mutation.

## Historical read-only evidence

| Item | SHA256 |
| --- | --- |
| Initial helper used for read-only inspection | `a19135f2671d5834d4c2bc7c0a107896d3c7e53bcdc8c10b1e7e773e610d3a27` |
| Initial 14-test source | `3ffe71cf5a3370de357b8e1f0fd46999ab9e12c51795514aaa47528af1498f51` |
| Private exact plan | `6eae09183875fb89ddae4760df25b489e60c63873e1445cedd811e1c711e2120` |

`KERNEL_CLEANUP_REVIEW.json` contains the initial sanitized live outcome and test count.
`COLAB_RECEIPT.json` preserves the previous whole-runtime release refusal and
the updated exact-kernel cleanup status. Raw operational records remain private.
