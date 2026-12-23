# Retained MEM result qualification

This Linux host example retains one complete native result before committing it
to the existing heterogeneous owner. Production material decoding and commit
checks remain portable Rust. The example's directory synchronization path is
explicitly qualified on Linux.

The result material has version `HPTAMR01`, a hard 16 KiB ceiling, the original
CJ04 header, complete original input, and the existing canonical MEM CommitV1
payload with every original frame and host dispatch wall time. CJ03/CJ04 wire
semantics do not change. A material is result data, never dispatch authority.

## Processes

Build the existing `mem_pair_journal` example from the frozen candidate. Run the
following phases as separate OS processes. `RUN` and `LOST` must be distinct,
absent task-owned paths whose parent already exists. `BRIDGE` is the unchanged
`examples/mem_pair_native.py`; `LIBRARY` is the separately retained frozen HIA
library pinned by the example. Use the built binary's actual absolute path.

```text
mem_pair_journal result-produce RUN BRIDGE LIBRARY
mem_pair_journal result-reject RUN /absent/bridge /absent/library
mem_pair_journal result-commit RUN /absent/bridge /absent/library
mem_pair_journal result-duplicate RUN /absent/bridge /absent/library
mem_pair_journal result-advance RUN /absent/bridge /absent/library
mem_pair_journal result-duplicate-pending RUN /absent/bridge /absent/library
mem_pair_journal result-loss-produce LOST BRIDGE LIBRARY
mem_pair_journal result-loss-cold LOST /absent/bridge /absent/library
```

The planned actual f0 counts are 5/0/0/0/0/0/5/0. These are a protocol, not a
claim of measured execution. Actual counts must be taken from the retained
native JSONL frames and process results. Do not rerun the old four-phase
qualification merely to obtain the new result counts.

`result-produce` creates a private run directory, exactly one result slot, and a
fixed 16 KiB logical result budget. It synchronizes the empty result file and
directory before admission. It commits one explicitly declared Sparse model
fixture, admits MEM WRITE(0), performs five actual HIA calls, seals the complete
returns, writes and synchronizes the original material, and exits without a MEM
commit. The slot is never overwritten or silently reused. This is a logical
capacity bound, not a guarantee that the filesystem has reserved physical blocks.

`result-reject` checks damaged integrity, changed complete input, changed native
status, different header, and another logical owner. Each refusal compares the
entire state/pending, witness file, and journal file before and after. It leaves
the correct original material pending for the next process.

`result-commit` uses no native port or library, consumes the original result and
appends exactly one existing CommitV1 frame. It compares the entire receipt with
the producer's last-two-actual-READ-frame oracle, including the original elapsed
time. `result-duplicate` returns that receipt without changing owner bytes.

`result-advance` advances the Sparse fixture and durably admits a new MEM intent,
without dispatching it. `result-duplicate-pending` reopens and repeats the old
result; current state, the new pending input, witness and journal must all stay
unchanged. The Sparse port is an explicit bounded model fixture, not measured
native model inference.

## Remaining crash window

`result-loss-produce` performs the same five real calls but leaves the precreated
result slot empty. It does not retain original host dispatch wall time in another
receipt. Raw f0 audit traces are not automatically converted into admitted result
material. `result-loss-cold` must report the original durable pending, refuse a
new preparation/reset, perform no native call, and return no completed receipt.

Native completion before successful material synchronization still has this
unresolved window. This feature does not establish exactly-once native execution,
automatic abort or redispatch, hostile-host provenance, or power-failure safety.
The material digest detects corruption; logical owner binding is not physical
inode authentication. The host retains responsibility for the correct
journal/witness/result-store association.

The qualification covers process exit/reopen and successful OS synchronization.
It does not establish scientific E results, general task advantage or RSI.
