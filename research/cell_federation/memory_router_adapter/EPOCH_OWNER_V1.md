# Continuing cold-query owner entry and transition, V1

The stopping derivation is preserved at the stable repository path
research/cell_federation/memory_router_adapter/stopping/DERIVATION_V2.md,
commit 9a5e29816316f4c0a97ddba45abf220e43bb4410, SHA-256
1127a9075ae3b89fb1eaa6990ece3ff7e7a7176ddee193baceba573cd88812b0.
Its original version and both independent reviews remain separate.

## Explicit initial adoption

EpochOwner is created once with a planned immutable model, the actual
MemoryBuilder, one distinct InputAuthority, one actual RiskContinuity observer
and privately claimed synchronous workers. The planned model is only a byte
binding; it has not yet been adopted or evaluated. Its first snapshot has no
artifact identity or active context.

adopt_and_enter performs the one explicit controlled local adoption. It uses
an owned input permit, executes a fresh actual Rust initial readout, rechecks
complete origin/model/authority, and only then publishes ArtifactBinding plus
the first cold context. Regular enter refuses before adoption. The adoption
method refuses after adoption. Neither is production/statistical adoption.

All later enter calls preserve the exact artifact, raw manifest, selected
configuration, compiled build and generation zero. They accept a new owned
query permit and new actual readout, never arbitrary model edits. A previous
context must have closed through the stopping interface. This initial finite
API has no warm copy, abandonment, model-edit or reset operation.

## Global state and actual failed work

The continuing owner holds its risk-observer claim, worker claims, model/input
registries, never-reused labels, all successfully owned origins and an append-only
exposure/audit stream. Entry consumes its context label before any real readout.
A failure cannot reuse that label, reset capacity, refund risk or clear source
revocations. Every attempted builder execution remains in its original files,
including cases that produced no locally issued origin.

An exception after entry began retains the previous context/state/read
histories/latest records and all global claims, then poisons the same owner.
A returned Memory origin followed by failed publication remains real charged
work. No JSON recovery constructs private authority. The owner is in-process;
process restart/crash recovery is a separate unimplemented contract.

The existing RiskLedger is read through its actual snapshot API before and
after governed work. These observations preserve a prefix and remain separate
transactions; they neither allocate a trial nor make query publication atomic
with an external statistical evaluator.

## Lock and quiescence boundaries

Entry holds owner then input guard across the actual builder call. The builder
takes its own lock then model guard. After it returns, brief ownership/attempt
checks finish before entry acquires a new model guard for publication. The
builder is never called under its already-held model registry.

Advance holds owner, input guard, model guard, then the claimed host worker.
All Cell slots use the same frozen old context, independently materialized
value/feature inputs and full fixed map. Both guards retain unresolved dispatch
tokens if governed completion is unknown. Their completion recording errors
are retained separately from the primary worker exception.

The exact initial worker has only synchronous host computation and no
asynchronous resource. Confirmed quiescence depends on that implementation and
its private claim, not an arbitrary provider assertion. Native/remote/parallel
workers need another reviewed completion contract.

## Clocks and whole-batch publication

The context's transition is local tau. The global audit sequence never resets.
Each successful whole-batch state publication records its sequence as sigma(tau).
Initialization at tau zero is explicitly center publication, not Cell execution.
The ordinary D=2 state history and four latest materialized actual updates are
separate. Atomic batches publish both only after every slot and both authorities
have been checked. Partial errors retain the old whole batch.

The audit uses ready records before the protected assignment and returned
records after successful guard exit. A later failure/poison record can retain a
ready candidate without making it a successful publication. Evidence consumers
must match the returned record and final owner state, not count ready records
alone. Actual call counts come from original worker and builder request/return
prefixes; verified_blocks is never labelled total actual calls.

## Stopping and capacity

advance enforces the fixed 78/52 transition caps and registered round-robin H.
No changing parameter-age map is available inside a context. diagnose computes
the residual/envelope OR condition under current source/input guards and risk
observations. finish performs the same check and closes only when the numeric
condition passes. A false early stop result keeps the context active. Both
operations perform zero new Memory or Cell calls, while their real checking,
SQLite, synchronization and logging costs remain observable.

A numeric pass cannot bypass authority or completion. A closed context and its
complete latest records/read history remain in the global completed-context
ledger before the next independent center initialization. Context count is not
learned Cell growth or an independent reward sample. The finite audit/source
budgets are joint fail-closed limits, not a promise that every nominal maximum
can be reached after unrelated prior use of a shared registry.

Only source parsing and required formatting precede this commit. Complete new
controls, exact aggregate call ceilings and source package bindings will be
reviewed before actual query execution.
