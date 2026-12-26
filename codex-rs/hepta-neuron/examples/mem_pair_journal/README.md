# Mixed Cell owner qualification

This executable exercises `CellOwnerJournalV1::open_heterogeneous` with one
Sparse partition and one persistent first/latest MEM partition. They use one
locked journal, frame sequence, witness and admission capacity. The namespace
is `(complete CellScopeV1, operation_id)`: the same bare operation name is valid
in different scopes, but a scope cannot occur under both state kinds.

Ordinary `open` and ordinary V1 readback use CJ03. Explicit guarded Sparse
entry points use their separately bound CJ04 header. The heterogeneous entry
requires its own CJ04 header and binds the ordered typed partition table,
definitions, initial source frontiers and writer epochs. The guarded Sparse and
heterogeneous profiles keep distinct complete headers and admission checks;
their shared historical eight-byte magic does not select a recovery profile.
MEM definitions bind the width-one HIA ABI, library digest and both register
generations. Unknown versions, altered tables and unknown record tags fail
before recovery can repair a file.

## What is executed

The Sparse path uses the existing real prepare/infer/decide/commit transition
with the explicitly declared bounded model fixture in `sparse_fixture.rs`.
It does not demonstrate a native model inference backend.

The MEM path uses the original HIA library with SHA256
`22eb4b16ef2102a866361c76cbbbb9d06b936dfb9b3192b4d1d084e3507844b8`.
Its ABI is the persistent-register Q24 V1 kernel used by
`scripts/hepta_cells/native_persistent_pair.py` and
`research/cell_biomimetic_20261221/continuation_v2/persistent_memory_pair/pair_fixture.py`
at commit `cbae9bf26407225452148539dc1cacf6b4ceea1c`.
The frozen shared library must be supplied explicitly; this example never
downloads or substitutes it.

`mem_pair_native.py` checks artifact identity, uses distinct guarded buffers,
calls the actual `f0`, and preserves its raw inputs, status and complete output.
The Rust validator checks every returned byte and commits the actual returned
checkpoint bytes. Its pure reference only validates those bytes. The journal
retains the returns and revalidates them during cold replay.

This narrow profile reads both slots after each macro. HOLD uses 2 calls;
WRITE uses 4 calls plus 1 if the first slot was empty; RESET uses 4 calls.
Valid zero remains distinguishable from an empty slot. A source-frontier
reset changes the owner epoch and creates fresh local registers; it is distinct
from the MEM RESET action.

## Running the qualification

Build after the scoped crate tests and before the final repository fix/format
gate. Run the four phases as separate processes. `RUN_LIVE` and `RUN_REJECT`
must be new directories under an existing parent. Set `BRIDGE` to the absolute
path of `examples/mem_pair_native.py` and `LIBRARY` to the frozen shared object.

```sh
cargo build -p codex-hepta-neuron --example mem_pair_journal --locked
target/debug/examples/mem_pair_journal live "$RUN_LIVE" "$BRIDGE" "$LIBRARY"
target/debug/examples/mem_pair_journal cold "$RUN_LIVE" /absent/bridge /absent/library
target/debug/examples/mem_pair_journal reject "$RUN_REJECT" "$BRIDGE" "$LIBRARY"
target/debug/examples/mem_pair_journal reject-cold "$RUN_REJECT" /absent/bridge /absent/library
```

The live phase expects 22 actual HIA calls across six MEM actions and two
Sparse commits. It records raw native JSON lines and complete state/receipt
observations. The cold phase checks both states and all eight receipts without
constructing a native port. The reject phase preserves one actual HIA result,
then explicitly flips one returned byte at the host boundary. The owner must
leave the admitted intent pending and commit no numerical state. The final
cold phase verifies that this remains pending with zero native calls.

Reported `dispatch_wall_nanos` includes transport and Python process startup.
The bridge separately records the measured `f0` interval. Neither measurement
is a performance comparison or evidence of task quality.

## Deliberate remaining limits

These four phases hold unresolved admissions and perform no automatic abort
or re-dispatch. The separate retained-result slot and its eight-process
qualification protocol are described in [RESULT_READBACK.md](RESULT_READBACK.md).
That slot reconciles an explicitly retained complete return; native completion
before successful material synchronization still leaves an unresolved state.
A frontier reset refuses unresolved admissions. Lost acknowledgement of a
complete journal commit is recoverable by replaying the original bytes.

The native port is a host implementation contract, not proof of execution by
an arbitrary third-party port. This example qualifies the supplied bridge.
The slice does not activate Agentd, add an automatic model policy, integrate
all seven lineages, establish an RSI result or demonstrate useful learning.
