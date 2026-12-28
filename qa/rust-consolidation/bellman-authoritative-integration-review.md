# Bellman authoritative integration candidate

Base: `a4ac4f0028`. Source inventory: `39e80cf473ca7e84528ef4437e8b66288bf0d466`,
which audits the `01bb2e01a01244166baf5cdd86864d0043061693` tree. The ordinary
donor was retained by merge `0fc372b25f383d25154414779d0cb57e5d0159d9`.

## API and caller map

`bellman-authoritative-integration-map.json` records all 46 previously unrooted
source paths, their public declarations, the qualified facade exports, and the
37 source files that import this crate. The caller classification is a source
inventory, not proof of runtime execution: 18 are production source files and
19 are tests or examples. The 46 donor files comprise 16 unique modules,
9 divergent modules, 18 regression suites, 2 alternate entrypoints, and one
byte-identical reference implementation.

The explicit qualified facade has 114 default public reexports and 29
feature-conditioned aliases. Its private legacy implementation is not exposed
through a wildcard. The nondefault `qualification-unverified-input` feature
retains the donor compatibility API; it is not enabled by ordinary dependencies.

| Existing caller family | Retained API | Integration decision |
| --- | --- | --- |
| Agentd joint portfolio | Joint world model, entropic/action-table and WorkControl | Keep the root API and pure core implementation unchanged |
| Agentd cognitive ranker/bootstrap | Root pinned tabular loader and payload pin | Keep the existing loader contract; do not relabel an old pin as a qualified V2 pin |
| Agentd shared terminal, publication and cross-owner terminal | Root owner-derived terminal artifacts, source relations and current owner checks | Preserve existing production wiring and its types |
| Cell roles learned runtime | Root world-model prediction | Preserve its public prediction type |
| Agent components | Existing `learning_operator` reexport | The explicit `authoritative` namespace becomes available through the existing reexport |
| Default external qualified caller | Opaque final-use capability, candidate publication view and selected operator | Exercise the actual new namespace against a durable ledger and independently signed rows |

## Implemented behavior

The original root `lib.rs` is retained and gains only the explicit
`authoritative` module. Original pure/joint modules, public type identities and
their test registrations are unchanged. This activates the donor's actual
versioned budget, canonical profiles, independent row verification, terminal V3,
single-use training, publication revalidation and bounded selected-use code.
It does not replace existing Agentd consumers with duplicate donor types.

The donor used two ledger interfaces that do not exist in the integrated ledger.
All trust checks now call `LedgerWriter::ensure_current_trust`, which checks the
current activated root/distribution window. Revalidation of already verified
evidence calls its existing `revalidate_current` method with the original
owner's current verifier. Original evidence, roles, signatures, trust digest,
owner binding and time checks are retained. Negative trust tests now expect the
current ledger's exact `Binding("learning trust is not current")` error; their
expiry boundaries and positive/negative assertions remain in place.

The request types now expose canonical signing payloads, so a normal external
caller can ask an independently provisioned observer to attest the actual rows.
The methods invoke the existing bounded row commitment functions. They produce
bytes, not signatures, verified tokens, fit capabilities or deployment grants.
The raw tabular payload helper stays crate-private in the default qualified
facade. No ledger source or production dependency feature is changed.

## Regression evidence and remaining validation

`tests/qualified_final_use.rs` consumes only the default public namespace. Its
support fixture creates a real `DurableLedger`, witness, signed trust
distribution, authenticated Decision and Outcome, and a dataset freeze. Fixture
keys and host selection witnesses are isolated test data, not production
authorization.

The three new public-API regressions cover:

1. Original owner and signed rows through public request issuance, consuming fit,
   candidate publication view, independently supplied selection, loading and
   actual prediction. The selected model is denied at the original exclusive
   expiry, and its prediction retains deny-all authority.
2. Changed numeric rows with the original observer signature are rejected; the
   original request with cancelled WorkControl is also rejected.
3. Terminal V3 derives two action targets from the original authenticated owner,
   obtains an independent signature over that exact projection, and consumes its
   verified token through the public fitter while retaining deny-all authority.

Comparison with the current Agentd terminal consumer identified two additional
integration defects in the previously unrooted implementation. They are fixed
without changing the existing root API:

- The donor's catch-all event arm silently ignored reservation/V3 events. It now
  uses the current root terminal profile's explicit event classification and
  rejects every reservation, reserved Decision and reserved Outcome. The
  existing `hepta-agentd/tests/reserved_legacy_terminal.rs` durable-owner test now
  exercises both root and qualified profiles: V2 sources still freeze, complete
  mixed sources fail, and each individually included reserved source fails.
  Original root assertions and the no-owner-mutation assertion remain.
- Terminal elapsed time had been added in microseconds to the ledger's
  millisecond clock. `SharedTerminalClockV1::NativeMilliseconds` and the explicit
  final-use-to-learning millisecond conversion establish the existing caller
  unit. Terminal V1/V3 now add elapsed milliseconds rounded upward; a fractional
  millisecond never grants extra lifetime. Neither original observation nor
  absolute trust/signature expiry changes. A deterministic conversion regression
  covers submillisecond, exact-millisecond and exclusive-window boundaries; the
  existing overflow and during-fit expiry regressions are retained.

The donor's previously unregistered regression files are now part of the module
tree, and all preexisting root tests are preserved. The source map is not a claim
that those tests passed or that current Agentd routes have migrated to V3.

Local static validation: JSON parses; no unresolved file paths in the qualified
module declarations; modified/new Rust delimiters are balanced; `git diff
--check` passes. The local cloud environment has no `just`, `cargo`, `rustc` or
`rustfmt`, so native tests, Clippy and formatting are pending on the root's
working native host. This candidate is not a green CI result.

Required native commands from `codex-rs`:

```text
just test -p codex-hepta-bellman-operator
just test -p codex-hepta-bellman-operator --features qualification-unverified-input
just test -p codex-hepta-agentd --test reserved_legacy_terminal
just fix -p codex-hepta-bellman-operator
just fmt
```

The second command intentionally checks the one retained compatibility feature,
not the workspace all-features matrix. The manifest adds that feature but no
dependency or default-feature edge. Root owns the repository lock/format gates
and final integration. No encoder-core, bellman-core, NDU, ledger or HIA source
was edited by this increment.
