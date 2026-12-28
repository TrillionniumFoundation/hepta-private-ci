# Canonical pair numerator: complete retained functional evidence

The retained canonical ELF agrees with the independent integer formula and both
reference-VM arms on all 430 frozen cases: 420 returns and 10 aborting inputs.
The exact final ELF also received all-input refinement within the identified
single-function unsigned scalar acyclic model and its explicit assumptions.

This is a functional self-comparison. Baseline and candidate are the same ELF.
The observed 2.5503547203% ordered timing difference is not an optimization or
training-speed improvement. The service outcome remains `inconclusive`.

## Mathematical function and scope

Let Q = 2^24. Four u64 inputs satisfy 0 <= w0,w1,x0,x1 <= Q and w0+w1 <= Q.
The output is the exact integer w0*x0+w1*x1, at most Q^2. Checked subtractions
and checked weight addition preserve refusal before wrapping multiplication.
The multiplication and final sum cannot overflow under the admitted guards.

This function supplies a two-input numerator. It does not include row-wide
Q24 normalization, state-dependent routing, learning, or a four-peer circuit.
The earlier unsupported checked-shift full-row attempt and the rejected
cross-context evaluation attempt remain in the retained original records.

## Exact retained artifacts

`MANIFEST.json` binds 16 immutable inputs by byte size and SHA256.
The two large JSON artifacts are compressed without changing their raw bytes;
their original issued digests are also bound. Python reads integer fields
without a floating-point round trip, including u64::MAX refusal inputs.

`COMPARISON_BUILD.json`, `COMPARISON_REFINEMENT.json`, five SMT-LIB queries,
the object and final ELF retain the actual program-to-image relationship.
The supplied-ELF checker reported seven Core and seven machine terminal paths,
83 decoded instructions, 87 symbolic steps and a maximum modeled stack of
288 bytes. The obligations returned SAT once for a nonvacuous caller contract
and UNSAT for the four violation queries. The exact checker/solver identities,
caller/loader assumptions and unproved obligations remain in the raw record.

The modeled refinement does not establish whole-language soundness, a proof
of the Python checker or complete hardware ISA, or timing and concurrency
properties. No production execution authority is granted by this archive.

## Executed workload and costs

For each native arm, the normal child completed 420 cases with one warmup and
three measured repetitions: 1260 measured calls. Ten additional children
terminated with the expected abort status. The complete reports therefore
imply 1690 workload calls per arm, 3380 in total. They retain case-level
aggregate observations, not 3380 separate call records. Both reference arms
completed all 430 cases. The cost-policy value 1720 is a future invocation
forecast; it is not the actual call count.

The measured normal-call totals were 2313090 ns and 2254098 ns. Timing includes
ctypes overhead and uses a fixed baseline-then-candidate order. The native
child envelope in the cost ledger is 4527446046 ns; the evaluation prefix
through its report is 7596586591 ns. These overlapping quantities must not be
added as disjoint work.

The complete ledger contains 5649 entries: five bound to this context and
5644 unscoped. Its 1449826574196 ns unscoped prefix cannot all be charged to
this candidate. Model tokens, model wall time and caller discovery cost are
unknown. Full search cost and net optimization benefit remain unproved.
Nothing was adopted and no production slot was changed.

## Rechecking the archive

Run `python3 VERIFY.py` in this directory. It checks all retained hashes,
the frozen workload against arbitrary-precision integer arithmetic, all four
return/trap channels, report completion and call denominators, and proof/image
bindings. It neither executes the ELF nor reruns SMT. `SUMMARY.json` is the
result of the actual retained readback; the raw records remain authoritative.
