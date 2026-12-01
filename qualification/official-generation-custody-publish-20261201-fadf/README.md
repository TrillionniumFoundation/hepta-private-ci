# Publish four approved original artifacts

This is a transport stage for evidence already independently read and reviewed.
It does not invoke the original artifact reader, import ZIP contents, install the
wheels, generate TestSpec objects, or execute a task, model, Docker, or training job.

The only target is the new reference
`refs/heads/evidence/official-generation-originals-fadf`, at the already reviewed
commit `18b9a0a9d4847df66c5e62e9ab585b487cffe33f`, tree
`db57095fb7c35aba451298fc0499fc607b931ddf`, parent
`d82cbcd834782f474c29f0ec178dcee552225e92`. The 25 approved paths and bytes are
fixed by `APPROVED_PUBLICATION.json`; its full SHA256 is checked before any remote
mutation. Twenty-one small original assets are copied verbatim. Four complete
original ZIPs are downloaded by their fixed artifact IDs and checked against their
original whole-file byte length, SHA256, and Git blob identity.

## Authorization and resources

The workflow uses ordinary same-repository `contents: write` and `actions: read`
permissions. It runs only for the exact owned publication branch, on the first
workflow attempt. It has no dispatch endpoint or configurable target. The script
allows GET and POST only: it never updates, force-updates, or deletes a reference.
An already present exact target is a read-only completion; a different target is
a refusal. A create conflict is followed by one exact readback, never an update.

The repository token is sent only to the fixed GitHub repository API prefix.
Redirects are disabled there; artifact download redirects use separate requests
without Authorization. No token, signed URL, or arbitrary exception text is
printed or preserved in public receipts. Every request gets a durable intent
before it begins. Requests have no retries and share a 900-second deadline;
the workflow has a 20-minute limit. The body budgets are 320 MiB sent and 256 MiB
received, reserved before each attempt. A response reserves its maximum plus one
overflow-detection byte; unused bytes are released only after a complete bounded
read. These are application-body budgets, not TLS or network-wire accounting.
The output directory is create-only with at least 512 MiB free before starting.

The publisher preserves the original commit's author, committer, timestamp offset,
and final message newline. API-created blobs, tree, and commit must match their
approved identities before reference creation. An API canonicalization mismatch
fails without substituting another commit. The pure controls reconstruct these
original commit bytes and exercise duplicate JSON, nonfinite JSON, token origin,
method, and budget refusals; they make no HTTP requests.

## Existing failure and outcome

`NATIVE_PUSH_FAILURE.json` retains the one real native Git push: exit 128,
`fatal: unable to get password from user`, and the subsequent target-ref 404.
This was missing native credentials, not an automatic approval rejection.
No credential file was inspected and no native push was retried. This stage uses
the repository workflow's normal authorized token; it does not transfer or extract
credentials from another session.

Actual source bytes before and after, all request intents and bounded response
receipts, complete downloaded originals, and the terminal result are uploaded even
on failure. A transport timeout leaves the remote outcome unknown; it is not
permission to repeat a write. The original e1/e2 source references and all
scientific results remain unchanged. This stage is NOT_RUN until its own fixed
workflow actually executes.
