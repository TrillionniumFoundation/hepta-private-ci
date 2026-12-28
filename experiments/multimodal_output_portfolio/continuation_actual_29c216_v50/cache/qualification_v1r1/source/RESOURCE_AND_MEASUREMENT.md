# Fixed resources and interpretation

## Budgets

| Mode | Work wall | Closing allowance | Absolute maximum | Formal normal | CPU soft/hard | Address space |
|---|---:|---:|---:|---:|---:|---:|
| Source installation | 150 s absolute | none added | 150 s | 180 s | 90/120 s | 512 MiB |
| Corpus preparation | 120 s | 30 s | 150 s | 180 s | 90/120 s | 512 MiB |
| Saved qualification | 240 s | 60 s | 300 s | 360 s | 210/240 s | 1 GiB |
| Metadata serializer | 60 s absolute | none added | 60 s | root metadata only | 45/55 s | 512 MiB or 256 MiB |

Each actual saved-data mode pins one currently allowed CPU. All formal requests set one CPU quota and OMP/MKL/OpenBLAS thread counts to one. No host setting is modified. No mode increases the budgets of the original FULL94 experiment.

The closing deadline is `min(entry + absolute_max, work_end + closing_allowance)`. Work expiry latches permanently and arms that same closing deadline before raising. The handler exits 124 at the hard deadline. Final success exits directly with the timer still armed. The prior durable prefix may remain without a receipt if the hard deadline intervenes; such a run is not a pass.

## Size and memory envelopes

The exact saved-corpus caps are stated in INPUT_CONTRACT. There are six physical private corpus copies at qualification: one unmodified local corpus and five fault copies. Unique compressed CAS bytes are therefore at most 48 MiB across those six copies; entry/index metadata and original source/observation files are additional. Evidence has a hard 128 MiB / 4096-file cap, individual file cap 16 MiB and ZIP allowance 136 MiB. Free-space admission is 512 MiB.

These are hard rejection limits, not a promise that every cap-saturating corpus will complete. Full report token streams also have their own 8 MiB cap. An oversized real graph, unexpectedly large report or incomplete category coverage is retained as failure/partial coverage. The selection and budgets do not adapt to results.

The inherited raw/report/dense memos charge 32/16/8 MiB, respectively, including their declared item overhead. The graph-local proof cache retains only readonly bytes-backed pool proofs, with the original two-part eviction rule. Charged bytes are not claimed as RSS. The qualifier processes at most two inert graph materializations together and drops them between entries; its 1 GiB address-space limit remains the actual failure boundary. Actual RSS is reported.

## CPU and I/O are separate observations

For every complete readback the retained measurements include:

- wall nanoseconds;
- user and system CPU seconds;
- process input/output block counters and bounded `/proc/self/io` deltas;
- wall and process-CPU duration of observed C read calls;
- read-open attempts for each expected CAS and entry path;
- actual cache counters and charged/high-water values.

The same Python C-call profiler runs for original, cold and warm passes. It excludes `/proc/` counter reads. Read-call wall duration includes page-cache copies and operating-system waiting; it is not described as pure physical-disk time. Wall minus CPU is not relabelled as I/O wait.

Revision v1r1 matches every observed exit by the same calling frame and receiver
identity, exact method name/module and strict LIFO order. Temporary bound-method
wrapper identity is a reported diagnostic, not the pairing key. Entered and
completed call counts must match, the stack must be empty, and the same profiler
must remain installed through the call. A mismatched or missing event rejects
qualification. The same observer is used for the ten fault calls as well. An
expected data error cannot conceal a timing/sample or observation-retention
failure: the latter is a separate RuntimeError with the original error preserved
as its cause. No read call, original byte audit or expected refusal is removed.

The original comparator has a separately timed mandatory full-CAS audit before the unchanged original readback. This prevents an apparently cheaper baseline from omitting the gate required of the cached pass. Both the baseline's audit/readback phases and total time are retained. Performance results must state this cost model.

There are two observations per mode, fixed order original/cold/warm repeated twice. The OS page cache is not flushed, external contention is not controlled, and no causal population-level speedup inference is made. Cache cold means empty Python memos, not cold storage. A faster result is never a qualification pass condition.

## Trust and invalidation

A hit is trusted only after the current pass has physically verified every registered compressed and raw CAS identity. Entry bytes are always read again. Internal report keys include the complete graph/reference metadata; internal values are ordered pure metadata and are decoded into new containers. Dense content caching returns a fresh logical tuple per distinct marker instance. Immutable bytes pools make a fresh bytes object per logical slot.

The complete ordered registry and descriptor/path stat tokens bracket the pass. Any error invalidates all memos and latches failure. No hostile-kernel or malicious same-user concurrent writer guarantee is claimed; the production writer is excluded during readback and the qualifier only consumes a genuinely closed source lane. Its controlled midpass mutation tests the stated observable-change bracket.

Source preparation has performed only source/metadata reading, hashing, JSON/ZIP checks and AST/compile-only checks. No timing measurement, qualification, inert decoding, cache function or candidate was executed by the author.

