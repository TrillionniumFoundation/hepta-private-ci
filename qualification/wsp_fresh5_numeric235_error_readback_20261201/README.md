# Original numeric235 ERROR diagnostic — DRAFT

This sidecar reads the single original retained-32 qualification execution after
its provider state became ERROR. It never starts a notebook, runs downloaded
Python, decodes scientific arrays, or changes the original ledger. The normal
COMPLETE-only artifact route remains unchanged.

The source is a narrow adaptation of the previously used ERROR diagnostic at
`310e908b3bfc9c63ff11a9e0c3e61c8e1afffc22`. `SOURCE_MAPPING.diff` records every
change. The account guard, transport, single-page catalog, anonymous download
and complete HTTP-length checks are reused. Seven original inputs are bound by
full byte hashes; the existing ledger lock is acquired read-only and all original
bytes are checked before and after the four read-only RPCs.

The original numeric console did not expose its manifest hash. This sidecar
therefore does not claim a pre-known manifest hash. It admits only the exact
manifest path returned for the authenticated original private version 1, within
64 KiB, then checks its schema, fixed filename domain and exact coverage against
the original source-bundle pin, independently logged owner and stream pins,
the complete external receipt, and the failed notebook receipt. The optional
scientific archive must match the original owner's whole pin.

All new private evidence, returned RPC serializations, downloaded files, and
final receipts share a 72 MiB cap. The catalog is one page per method, at most
32 files, with at most 16 manifest payload files. The sidecar does not follow
pagination or retry failed transfers. Its exclusive output claim is synced
before any RPC.

Current state: source parsed only; no sidecar invocation, no new controls,
no provider calls from this preparation. The original qualification remains
FAILED. Scientific array and arithmetic call counts remain unknown until its
retained failure records are read. A complete diagnostic collection would not
constitute numerical qualification or task-quality success.

All private requests, raw account/provider identities, signed output URLs and
downloaded private evidence remain outside this repository.
