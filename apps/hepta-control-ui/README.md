# Hepta control UI

This source root contains the authority-free presentation core for `ui.control`.
It projects bounded runtime observations and constructs typed operation intents.
It neither issues authority nor writes an authoritative store directly.

## JavaScript compatibility core

The legacy object entrypoints remain compatibility surfaces and continue to
drop presentation-only fields from their outputs. The additive `Local` JSON
entrypoints are versioned, private-workspace internal exports for shadow
qualification. The export boundary is a repository convention, not JavaScript
enforcement. These entrypoints cap encoded input before parsing, require the
repository's lexicographic object-key order, reject duplicate, unknown, missing
or otherwise non-canonical fields, and return frozen primitive-only
projections. They are not registered module ingress or egress and have no
production caller. In particular, the local UI proposal is not
`OperationIntentV1`, which remains owned by `kernel.operations`; a registered,
separately authorized adapter must validate current state and construct that
contract.

`src/agentd_bridge.js` adds the narrow UI/Agentd module-port contract. A
trusted Agentd-owned adapter is injected with only `readRuntime` and
`submitProposal` methods. The bridge returns bounded runtime projections and
proposal-admission receipts; it never exposes the owner-only Agentd UDS,
credentials, HOS2 `D` identity, capability handles, or final-use grants.
`submitProposal` is deliberately not an effect executor: physical execution
and terminal confirmation remain with the canonical Agentd/operations owners.
The bridge is a contract adapter with test coverage, not a claim that a
production Agentd caller has already been composed.

## Rust and WebAssembly application

The source root also contains a Rust presentation core in `rust/core` and a
browser application in `rust/web`. The WebAssembly entrypoint in
[rust/web/src/app.rs](rust/web/src/app.rs) creates the DOM application and binds
the session, operation, and chat presentation flows to a same-origin HTTP
transport under `/api/ui-control/v1/`.

[rust/web/src/transport/browser.rs](rust/web/src/transport/browser.rs) performs
actual browser fetches with bounded deadlines, same-origin credential handling,
redirect rejection, and the applicable CSRF/session request fields. This is a
source-level application and transport implementation; the JavaScript local
exports described above remain a separate compatibility surface.

A matching authenticated backend, packaged deployment, and target-browser
end-to-end evidence remain required. The native gateway's read-only
`/api/hepta/runtime` route is a different interface and does not implement these
session or mutation APIs. Neither frontend supplies FinalUse authority or writes
the authoritative operation store.
