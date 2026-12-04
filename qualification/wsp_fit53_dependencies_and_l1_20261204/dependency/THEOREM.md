# Actual fit53 dependency and noninterference contract

The source is the exact existing HeptaRuntime commit
`1eaaf500e4cbe026ad17dbe411c2ae59ba6ed414`. Its core source SHA-256 is
`2ddf71bb3dd7cb252d0472fdc71c9209cf2e536cb2157643008cb38424343d3d`.
This experiment uses its already-built, CI-bound full Runtime executable.
It neither recompiles the core nor modifies an active model.

## Source-level result

The checkpoint parser stores `core.raw`, `core.physical`, `core.generators`,
`core.optimizer_constraint`, `nominal_raw`, and `parameter_count` as unused
JSON values. The admitted numerical computation uses the 33-by-33 stored
transition matrices, confusion matrix, fixed coordinate order, network arrays,
and public schedule. `Engine::transition` multiplies by a stored matrix;
`mass`, `future`, the nine prediction-bank values, hidden layer, output layer,
and finite-DAG teacher all depend on that path. No arithmetic path reads those
six annotations. The parser still requires their keys and bounded total input.

Therefore, conditional on successful admission/completion with identical
arithmetic environment, replacing only those annotations leaves every
reconstructed causal state, hidden/output word, legal mask and teacher value
unchanged. A proof is structural induction over causal history and the finite
teacher recursion: the initial mass is unchanged, every transition and
observation update is unchanged, and every remaining deterministic operation
receives the same operands. Input hashes, wall time and whole reply metadata
are allowed to differ. This is a noninterference statement about the actual
replay implementation, not an assertion that the modified annotations describe
a mathematically consistent reset process.

An actual raw/physical edit has no effect on this execution path unless the
derived tables are regenerated and bound to the edited physical law. The
existing network-only candidate guard also rejects changes outside `network`;
the read-only replay here does not grant adoption authority to annotation
changes. The valid primitive is a dependency-aware edit transaction that
checks both source parameters and derived tables against the same declared
generator, together with numerical approximation error. That primitive is not
implemented or claimed by this probe.

## Endpoint and repair semantics

The explicit target is `sign(X_deadline6)>0`, including early submit. The bank
contains no-new-observation probabilities at the next, second-next and final
boundaries. Action REPAIR clears the sensor-broken flag and charges its fee;
it does not reset the latent process. Thus this particular checkpoint replay
is not a First-Passage/Reset target or a general NDU objective. Editing the
terminal Belief weights can repair its endpoint controller without resolving
those separate modeling and dependency requirements.

## Fixed actual controls

Before any new replay, freeze the exact checkpoint, worlds 0 and 32, core,
target contract, full executable, code and this statement. In each world run
the same eight causal traces: the initial state, one/three/six WAIT steps,
READ with either successful symbol or failure at its scheduled due time, and
failure followed by sensor REPAIR. The worlds are previously disclosed.

Run five fixed variants in order: original; additive raw/reset annotation
changes with tables unchanged; all six ignored annotations erased; a single
WAIT-output bias increased by 0.25; and every transition matrix replaced by
one half itself plus one half identity. The last law is a sensitivity control,
not a proposed physical model or quality improvement. There is no search or
candidate selection. All 4,324 network words remain identical in all variants
except the one-bias positive control. The first two annotation controls must
match all returned row bytes after canonical JSON encoding. The bias control
must change the WAIT score while preserving all other outputs and teacher
inputs. The law control must change propagated mass on at least one trace.

These ten read-only MCP calls exercise 80 returned trace rows and internally
reconstruct the complete teacher continuations needed by those calls. They do
not constitute a new 792-state performance ablation or a financial evaluation.
The source-level noninterference proof is general over admitted traces; the
finite controls confirm that the bound executable follows the reviewed path.
Every source input and the executable is checked again after execution.
Preserve every executed prefix and fail without choosing another variant.
