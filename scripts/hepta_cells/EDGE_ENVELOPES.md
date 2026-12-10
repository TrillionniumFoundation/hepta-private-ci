# Owner-mediated receipt ports (experimental Python stage)

`CellEdgeOwner` adds source-checked internal inputs to the bounded SQLite owner.
It does not change the seven roles, training families, effect capabilities or
native runtime. The old `CellOwner` source and combination implementation are
unchanged. This stage is separate from the frozen combination experiment.

## Contract

Construct a canonical `CellEdgePlan` with the current `PopulationPlan.digest`,
an `external_ports` entry for every Cell ID and sorted, uniquely named `edges`.
Each edge names a source Cell/output port, a literal JSON path within a retained
receipt's `output`, a target Cell/input port and one bounded shape schema:
`json`, `number`, `vector` or rectangular `matrix`. Port names are fixed; a target
input cannot simultaneously be external and internal. At most 32 inputs and 32
output port names are admitted per Cell. Each extracted value is at most 64 KiB.

Initialize the entire population, then call
`owner.manage_composition(edge_plan.digest)` and `owner.manage_edges(edge_plan)`.
Create a fresh run using the existing composition contract. A source with only
external ports uses `owner.step(...)`. Its input record explicitly labels those
values as external and does not authenticate their truth.

For an internal target port:

```python
envelope = owner.edge_envelope(
    source_partition, source_request,
    target_partition, target_request, "left",
)
receipt = owner.step_edges(
    target_partition, target_component, target_request,
    [envelope], external={"right": [-1.0, 1.0]},
)
input_evidence = owner.input_record(target_partition, target_request)
```

The selector may, for example, be `["logits", 0]` with a `vector` schema. The owner
retrieves the original committed source receipt. Host-supplied envelope fields
are an untrusted transport copy, compared to a freshly reconstructed canonical
record during target prepare. Recomputing a hash over modified logits does not
make them match the retained receipt.

The envelope binds owner instance, population/circuit/composition/representation,
run, full source and target identities, local and logical epochs, source request
and intent fingerprint, receipt and payload digests, selector/schema, target
request and target port. Source and target must share a current run/composition.
An older successful source receipt in that same run/epoch remains usable; this
does not assert it is the latest observation or meets an application deadline.

Input admission and the original owner's pending intent are committed in one
SQLite prepare transaction. Persistent INSERT guards require the exact input
record even when a caller opens the same database with the base `CellOwner`.
The original pending barrier prevents group cutover before settlement. A failed
prepare rolls back admission and reservation together. Input evidence is bounded
by one record per existing bounded intent, with a 256 KiB canonical record limit.
Envelope validation, hashing and SQLite preparation are owner overhead; they are
not added to the existing component `work_units` or invocation `elapsed_ns`.
These tests make no end-to-end cost or speed claim.

Exact retries bind the complete original envelope/external-input request. A new
source receipt with identical values cannot replace the original binding. After
cutover, exact historical receipts and their input records remain readable, but
old envelopes cannot authorize fresh internal execution. A pending target is
reconciled with the existing readback mechanism, never silently reinvoked.

For records created before edge management, use the strictly read-only
`historical_receipt(partition, component, request_id, original_payload)`. It checks
the original fingerprint, refuses absent or pending requests, and returns only
the retained terminal receipt. It never creates an input admission. Such legacy
receipts remain ineligible as internal sources; `step` does not silently upgrade
them. The newer `step`/`step_edges` retry path compares full retained input bindings.

## Scope and limits

The guarantee assumes the trusted owner process, registered components and its
private SQLite journal. Digests detect mismatches; they are not signatures.
Arbitrary direct database alteration, malicious Python monkeypatching and false
external observations are outside that guarantee. Reopening this stage checks
the retained plan, checkpoint anchor and SQL guards; it does not silently repair
missing provenance metadata. Use a separate owner connection for concurrent work;
reentrant steps on one owner are rejected.

`step_edges` adds no effect grant. Existing component, budget, population and
trusted tool-port rules still apply. The protocol does not certify the numerical
model's accuracy, an external tool's honesty, or the semantic truth of an output.
It does not bind optimizer state or authenticate a model's original training data.
It does not automatically execute a graph, prove feedback stability, make a whole
trajectory atomic, or establish RSI. Native Circuit integration remains separate.

The design corresponds to fixed schema-compatible ports in
`hepta-automation/src/circuit_v2.rs` and unique target input bindings in
`hepta-control-plane/src/organ_graph.rs`; it does not claim wire compatibility.

Run the independent stage tests with:

```bash
PYTHONPATH=scripts python -B -m unittest hepta_cells.test_cell_edges -v
```

The dedicated workflow records the exact source SHA and fails if the selected
test module is absent. The fixtures exercise all seven role labels with one
Semantic MEM and frozen numerical components, using a handcrafted successor for
protocol cutover. They are not trained task benchmarks or independent evaluation.
