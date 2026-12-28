# Typed publication into qualified provider work

Base: `18ea0b5a72293dd3614c15cf51e92516dec8a956`.

## Integration defect

The merged ordinary ObjectiveStart owner constructed an
`AgentdPublishedRunStartV1` from its authenticated, published/read-back record and
the real journal append receipt. State then extracted only the record. Its
configured product-qualified provider received no original publication sequence,
record/chain digest, or replay disposition. The public compatibility
`build_published` method had no configured call site and did not close that gap.

## Change

The configured ordinary and physical routes now call
`build_published_product_qualified_in_context` and
`build_published_physical_product_qualified_in_context`, respectively. Both are
default methods on the existing provider trait. Their defaults preserve existing
qualified/contextual implementations, including registered prediction behavior;
neither invokes a legacy builder.

The worker reuses the existing `OwnedPublishedRunStart`, `owned_for_worker`, and
`as_view` implementation retained from the other merged parent. It copies only
the original immutable facts before dispatch, then borrows those same facts in
the original supervised worker. It does not read a later journal head, reconstruct
an append receipt, create a second publication owner, or expose an owned-form
constructor to external providers.

State uses a private typed source enum. Its production variant requires the
published view; the raw-record variant and raw-record contextual worker entry
points are test-only. The host identity comparison, current RunStart checks,
qualified result validation, physical prompt/request binding, absolute window,
writer custody, Cell preparation, and later policy/learning admission remain on
their existing paths.

## Added regressions

`intelligence_published_provider_tests.rs` is registered under the existing
product ObjectiveStart tests:

- `configured_qualified_provider_receives_original_publication_and_reaches_admission`
  recovers the actual fixture journal, obtains its original idempotent append
  receipt, checks the complete identity/record/receipt in the typed override,
  rejects entry to the raw contextual method, and carries the existing qualified
  product through State to canonical admission.
- `published_default_preserves_existing_product_qualification` passes the
  published view to an existing qualified provider implementation through the
  new default method.
- `published_default_refuses_a_legacy_only_provider` checks that the same route
  still refuses absent product qualification without calling legacy build.
- `published_physical_provider_retains_original_facts_and_writer_after_cancellation`
  blocks the typed physical provider inside the original worker, cancels the
  waiter, verifies the original writer remains locked, then reads the unchanged
  identity/record/receipt and deadline before actual worker completion releases
  the writer. It deliberately returns an observation error and does not claim
  a physical admission or native effect.

`objective_published_provider_tests.rs` is registered under the existing signed
control-socket objective tests:

- `authenticated_objective_start_preserves_original_receipt_after_later_publication`
  sends actual signed ObjectiveStart requests through the control socket and
  AuthBus owner. It compares the provider's first two full receipts to the actual
  objective observations, then replays the first request after the second append.
  The replay keeps the original sequence and record/chain digests, with the actual
  idempotent disposition; it cannot substitute the later journal head. Revoked
  current trust prevents another provider call. The test provider stops before
  admission, so this observation is not product or effect authority.

## Validation and limits

Source review and `git diff --check` pass. The new modules are registered in
existing unit-test trees, and Agentd's Bazel sources already include
`src/**/*.rs`; no dependency or compile-time fixture changes are introduced.

This cloud worktree has no `just`, `cargo`, or `rustfmt`. Rust compilation,
execution of the new and existing invocation/custody regressions, formatting,
and scoped Clippy remain required on the Rust host. This source change is not
reported as a successful test run or full deployment qualification.

The independent Cell plus physical prompt-conditioned scoring contract and the
remaining merged-source reachability audit are separate outstanding work. This
change does not weaken their guards or count them as complete.
