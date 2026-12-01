# One original ERROR execution: read-only diagnostic draft

This directory prepares one diagnostic for an already acknowledged version-1 execution whose authenticated status and frozen console receipt say ERROR / FAILED. It does not rerun the payload. The original adapter's normal artifacts() COMPLETE requirement stays unchanged.

## Execution status

Version 1 was executed once and stopped with SDK_CONTRACT before provider HTTP because the execution envelope selected the system interpreter instead of the original formal venv. Its complete observed prefix is retained under evidence/v1_failure; the original v1 freeze is retained in evidence/v1_failure/FREEZE.original.json. The version-2 protocol is now metadata-frozen after parent review and adds only explicit interpreter admission; see V2_CHANGE_NOTES.md and DIFF_FROM_FROZEN_V1.txt. No new mock/provider controls were added. A successful later diagnostic claim requires a newly sealed request, formal invocation terminal and complete private evidence readback.

The only preparation reads were the specifically supplied original account source and the two existing log files. The original provider text is an array of stream records, not the account stdout wrapper. Its whole 1725-byte pin is different from the 2286-byte account JSON pin. The original payload receipt records FAILED, complete worker cleanup and the exact 1849-byte execution manifest.

## Files and actual call path

- run_diagnostic.py authenticates its three-file source closure, protocol and private request, loads the original pinned entry/adapter/account guard, and creates one exclusive diagnostic directory.
- diagnostic_core.py admits the original whole inputs and submission ACK, decodes the exact stream-array receipt, and records private evidence and safe counts.
- error_collect.py uses the unchanged selected-account OAuth loader and transport. It allows one Get, one Status, one Files and one Output call. Current Status must be ERROR before Files/Output. There is no submit, update, cancel, quota, inventory, wait, normal artifacts or normal logs call.

No Ledger or adapter object is instantiated. Only the existing ledger lock is opened read-only and held while observing. Original source/config/record/ACK/prior evidence bytes are verified before and after. No new record field, event, slot or normal artifacts receipt is written.

The original account guard may refresh the same selected OAuth credential through its original route. At most one refresh and one introspection are allowed. Credential refresh may update the original credential file and lock; it is explicitly separate from zero notebook mutations. Authentication arguments/results, headers and token values are never saved. The complete four read-RPC returned objects are saved privately.

## Once request and command

REQUEST.template.json is intentionally invalid and contains no account alias, provider reference, IDs or host locator. The private request is assembled from existing authenticated evidence; it must bind eight original whole files: configuration, request record, retained source, the exact submit-response event, original ERROR status stdout, original account-log stdout, provider stream text and the normal artifact rejection stdout. The event must belong to the original record's canonical event index and acknowledge the exact private reference/kernel/version.

The private record/source/event paths must be the account guard's original selected ledger paths. A stale record pin must be resolved from an existing complete observation or a bounded read of that local original file, never by inventing a reconstructed record or issuing another provider mutation. The live diagnostic still independently verifies the official Get/source/private/kernel identity and ERROR status.

After review, only status and private_request_sha256 are filled in PROTOCOL.json. Source files do not change. Invoke exactly once through the original account's existing execution route:

    python3 -B run_diagnostic.py PROTOCOL_PATH PROTOCOL_SHA256 PRIVATE_REQUEST_PATH PRIVATE_REQUEST_SHA256

The output directory must be new, have an existing parent and be outside all protected old source, ledger, credential and configuration trees. Existing output refuses. No automatic retry or alternate account/route exists. An interrupted or incomplete invocation preserves its prefix; it does not authorize repeating it.

## Catalog and manifest

Both catalog methods use page_size=32. Any next-page token or more than 32 rows refuses. The original create-only adapter's pure catalog function is fed those already recorded pages, retaining its display-basename warnings and exact Output full-path authority.

The exact prior manifest is downloaded first, with original HTTPS-host/redirect restrictions, anonymous storage GET and verified Content-Length. All declared payload files must exist in the same pinned Output catalog and match full size/SHA. SOURCE_BUNDLE.zip must match the frozen original bundle. PAYLOAD_RESULT.json must equal the original console receipt before its later-added manifest field. This preserves the original FAILED outcome.

Provider extras, such as rendered notebook output, are downloaded separately with Content-Length and whole SHA, labelled provider_extra and excluded from payload-manifest authority. They never turn a FAILED task into scientific COMPLETE. The original exact-coverage verifier is applied only to manifest plus declared payload files.

## Bounds, cost and failures

The 16 MiB bound covers all newly retained bytes, including prior copies, RPC object serializations, events, downloaded files and final receipts. 64 KiB is reserved inside that bound for final receipts. This is stricter than the old payload-only bound. There are at most 32 provider-file download attempts and no download retry. The original anonymous download helper has its fixed six-hop redirect bound.

The original transport separately caps each RPC response body at 16 MiB. The new aggregate disk bound is not a total network-byte or memory guarantee. If a returned parsed response does not fit, its bounded serialization prefix plus whole serialization size/SHA are retained; completion is denied. The original helper exposes no raw HTTP bytes or exact received-byte count on transport failure.

Thirty process CPU seconds and 600 wall seconds are checked between original operations. These are cooperative observation checks, not an asynchronous hard process/connection deadline. Original per-operation HTTP timeout remains 45 seconds. An external tool timeout can therefore leave an UNKNOWN observation; no automatic replay is allowed. Self cost begins at entry main and excludes interpreter startup and final tail; any formal outer process observation must be reported separately.

Failed stage files are never deleted. A partial download is retained and hashed when the original helper returns or throws; it is never labelled whole-HTTP or payload-verified. A kill or external interruption may leave only the durable attempt record and partial bytes, which is incomplete evidence.

## Privacy and interpretation

All request/catalog/identity/RPC/input/provider files are private. Complete parsed objects are serialized without redaction to private files; this is not a claim that the original transport exposed wire bytes. Storage capability URLs therefore remain private. No retrieved artifact is executed or imported, and no model or archive is opened as code.

Only separately reviewed SUMMARY.safe.json and hashes/counts may be published. No account alias, provider reference/ID, host path, credential or signed URL belongs in this public directory. DIAGNOSTIC_COLLECTION_COMPLETE means only that the bounded original ERROR output catalog was collected and authenticated. The original scientific status remains FAILED.
