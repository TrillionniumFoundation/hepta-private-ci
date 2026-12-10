# Operation-specific receipt ports (research v2)

`CellOperationOwner` adds finite operation contracts to the trusted local Cell
owner. One Cell accepts different required ports for `observe` and `predict`
while retaining one state, identity, epoch, budget and sequence per run. This is
a source-provenance and state-ordering protocol, not evidence of RSI or a
production native Circuit implementation.

## Versioned contract

`CellOperationPlan` uses `hepta.cell-operation-plan.v2`. Every Cell in the
population has 1–8 named modes. Each mode declares disjoint required external
ports, internal receipt ports, typed constants and a small context mapping.
Constants are inserted by the owner. The only context operations are the current
request ID and a declared Cell's partition digest in the same run. An external
input is recorded as external; its real-world truth is not authenticated.

Internal selectors read literal paths below the original receipt's `output`, or
its `partition_digest` / `request_id`. They cannot execute a host callback.
Multiple ports from one source Cell/mode must reference the same original
receipt. Envelopes bind source and target modes, complete identities, run, local
and logical epochs, representation, composition, original intent, receipt and
input admission. The whole plan and mode also enter the request digest.
`graph_definition_digest` compares the port graph independently of population
and model identity; it does not replace those identity checks.

V1 and v2 schemas stay distinct. Opening a v1 policy with the v2 owner, or the
reverse, fails. There is no implicit journal migration. Published v1 sources
and tests remain unchanged. V2 requires `step_mode`; inherited
`historical_receipt` remains a read-only API for exact old receipts.

## State and transaction invariants

1. `after` names allowed immediately preceding successful modes. At sequence
   zero the mode must explicitly permit `null`. Otherwise the owner finds the
   unique receipt at the current local epoch and sequence, requires successful
   applied state without recovery, and compares its state hash with current
   state. This receipt, identity, mode and sequence are recorded as predecessor.
   A settled budget failure is a conservative stop for fresh modes in that run,
   including a pure Cell whose old state was preserved. The owner does not skip
   the failed sequence to select an earlier success. Exact historical reads
   remain available; a new run starts from the registered initial state.
2. Source revalidation, predecessor validation, admission insertion and the base
   intent insertion share one `BEGIN IMMEDIATE` prepare transaction. Failed
   prepare rolls both rows back. An envelope read before another connection
   commits a new composition cannot authorize a later stale prepare.
3. Exact registry type checks precede staging. An unregistered identity getter
   cannot consume a staged admission through a nested public owner operation.
   One owner object rejects reentrant mode steps; it is not a shared-thread API.
4. A previous request is checked against its complete canonical call before
   historical replay. An identical payload with another mode or source receipt
   conflicts. A lost invocation ACK stays pending until original readback; a new
   mode does not authorize repeating the invocation.
5. Inherited SQL guards prevent a plain `CellOwner` from inserting a new raw
   intent without matching admission. Composition adoption and run pins retain
   the group protocol. This gives atomic prepare/current-vector changes, not
   atomicity of an entire multi-step behavior trajectory.

Given an immutable installed plan and trusted owner/component/SQLite execution,
every newly admitted internal port equals a selected value in its owner-retained
original receipt. This does not prove that the input was environmentally true,
that evaluation was independent, or that a host cannot modify code/storage.

`after` constrains the target Cell's latest local state. It does **not** require
every cross-Cell source to be its latest receipt. An earlier successful receipt
in the same run, current epoch and composition is intentionally usable, including
PERC's cue after its marker. A pending later source operation is not a whole-graph
barrier. Applications requiring freshness or synchronised rounds need an
additional declared contract; this version does not infer one.

## Fixed seven-role sign circuit

`sign_operation_plan` binds the seven named Cells to their seven engineering
lineages. It adds neither another trained family nor another Cell.

| Cell/mode | Owner-assembled inputs | Required predecessor |
| --- | --- | --- |
| PERC/input | External cue matrix | Initial state |
| PERC/marker | Fixed `[[0, 1]]` matrix | input |
| MEM/infer | PERC/input logits matrix | Initial state |
| PRED/observe_cue | PERC/input first logits row; fixed observe, cursor 0 | Initial state |
| PRED/observe_marker | PERC/marker first logits row; fixed observe, cursor 1 | observe_cue |
| PRED/predict | Fixed predict, action `[0]` | observe_marker or predict |
| CTRL/decide | MEM logits row and PRED logits vector | Initial state |
| VERIFY/check | CTRL action; same-run ACT partition and request context | Initial state |
| ACT/record | CTRL action; original VERIFY partition and request metadata | Initial state |
| LEARN/propose_mem | Fixed `cell_id: mem` | Initial state |
| LEARN/propose_pred | Fixed `cell_id: pred` | propose_mem |

The identity-bound `NumericAlgorithm("logit_margin_sum_decision")` takes two
binary logit vectors, sums their class-1 minus class-0 margins with `math.fsum`,
and outputs the value and `int(value > 0)`. Seven reported work units are logical
slots (four values, two margins, one decision), not FLOPs or a performance claim.
Old dot/mean-variance branches and identities are preserved. VERIFY-to-ACT still
uses `WorkflowPort`'s original exact verification receipt and target action
binding; a selected `passed` boolean does not grant effect authority. The fixture
records local actions only, with zero external effects.

## Validation scope and separate experiment

The new `test_operation_edges` suite uses actual SemanticComponent,
TemporalComponent, numeric decision, verifier and local ToolCell bindings. Two
tiny source-derived updates support an atomic adoption/cold-reopen test. Its
LEARN port is explicitly a durable protocol echo; its qualification callback
is a fixture acceptance condition. Neither is an independent evaluator or an
E6 training result. No old v1 test method is executed; a new regression fixture
checks that an actual v1 journal stays usable.

E6's driver/scientific freeze is separate from this source stage and frozen E4.
Same-run internal training edges change original partition/receipt identities
even when preserving the numerical 9 MEM / 16 PRED observation multiset. An
experiment must record actual ordered source rows, new owner observations, four
evaluated combinations, group decision and fresh run. A separate owner/process
evaluator is distinct from separate credentials or an independent task family.

No arbitrary database tampering, distributed owner, cryptographic external
origin, optimizer-state migration, native ABI, automatic graph scheduling or
whole-trajectory transaction guarantee is claimed.
