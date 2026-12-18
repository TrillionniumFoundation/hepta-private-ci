# Verified UI bundle integration

The existing loopback read-only shell remains available at `GET /` when an
existing runtime is open and no UI bundle is configured. Its HTML bytes, runtime
JSON and HPTA v2 negotiation, closed authority contract, and startup rejection
for a missing state root are retained.

Pass both `--ui-bundle /absolute/path` and `--ui-manifest-sha256 DIGEST` to load
an owned UI build. The gateway verifies the manifest and every asset before
serving an immutable in-memory snapshot. Verified UI assets take precedence
over the legacy shell. Invalid, incomplete, or changed artifacts fail loading.
The anchored file reader currently supports Unix; other platforms return an
explicit unsupported error.

A verified UI may be inspected while the legacy runtime is unavailable.
Runtime and health requests then report unavailable; this path does not
initialize state or acquire owner authority. The optional owner-status provider
is weak and read-only. The existing version 1 release handshake describes the
legacy routes and closed authority contract; its bytes remain unchanged.

Requests must pass the loopback Host/Origin check. Connections, request reads,
API writes, UI streaming, and owner observations retain separate bounds.
Neither UI inspection nor an owner observation admits a command or mutation.

## Source reconciliation

This additive port incorporates the reviewed Gateway files from
`17c6b903a5d5d470b72035f95bb6e087291d7e04` while retaining the existing shell
from `5efbc3b5ef1fee295db0b300fb5d32ebd149cdc1`. One additional real loopback
test checks the no-bundle compatibility path. All incoming bundle, transport,
origin, owner-observation tests and existing runtime tests remain present.
Source reconciliation alone does not establish that the original R3 branch is
an ancestor of main or that graphical browser qualification is complete.
