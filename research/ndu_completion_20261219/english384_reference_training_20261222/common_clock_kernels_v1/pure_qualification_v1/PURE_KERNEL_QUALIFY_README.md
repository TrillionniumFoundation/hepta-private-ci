# Once-only pure-kernel qualification package

Status: SOURCE ONLY. No Python parse, compilation, candidate execution, H request, model call or fit was performed while preparing this package. Independent exact algebra was used to freeze fixture expectations. The Python runner has only a nonexecuting textual delimiter check; that is not execution qualification.

## Complete payloads

- PURE_KERNEL_QUALIFY.py is the fixed runner source.
- PURE_KERNEL_QUALIFY_INPUTS.json contains exact UTF-8 of the two original pinned kernels plus all 129 fixed cases, synthetic P transitions and analytic expected values.
- PURE_KERNEL_QUALIFY_H_REQUEST.json is the complete argument object for h.process_start. It uses desktop, /usr/bin/python3.12, -I -S -B -c with the exact runner, exact INPUTS on stdin, H timeout 60 seconds and MemoryMax 512 MiB. There are no omitted script, argv or stdin fields.

The runner verifies the complete stdin byte count and SHA256, then verifies each kernel's original byte count and SHA256. It calls compile and executes each module definition in its own ModuleType. Only then does it invoke the pure functions. It never reads FIT/CAL/TEST, fits or exports a model, creates a file, invokes Owner.run, opens a network connection, starts a subprocess or accesses Git. The fixed input P table is an analytic protocol fixture, not a new scientific objective or a read from the saved fit table.

The runner installs a no-I/O audit guard after its standard-library imports. It permits only the two pinned source compilation/definition loads. The process requests a 512 MiB address-space limit and zero core-file size. SIGALRM stops work at 45 seconds; final receipt work has a 55-second absolute deadline. The H supervisor's 60-second timeout is the outer limit. Receipt output is bounded at 512 KiB, with an earlier observation budget. Any receipt loss/overflow or finalization failure explicitly returns qualified=false.

## Running and retaining the one attempt

1. Verify each extracted payload against this package's manifest. The H request's script and stdin must equal the separate runner and INPUTS payloads exactly.
2. Submit the complete H request once, using its fixed idempotency_key. An uncertain acknowledgement is reconciled under that same key; it does not authorize a new-key replay.
3. Retain the actual native H request, acknowledgement, process identity, full stdout/stderr and terminal process result, including errors or a timeout.
4. A successful qualification requires native exit 0, qualified=true, all_planned_cases_finished=true, all 129 cases passed, both exact source pins, both definition loads and zero forbidden-effect attempts.
5. A failure is evidence. Do not silently change the input, tests, kernel, limits, key or expected values and report that as the same once-only attempt.

## Coverage and oracle independence

R1: 4 outward-rounding cases, including negative nongrid points and both endpoints.
R2: 7 exact exponential fixtures plus 24 flow/P/duration fixtures. Exponential expected constants use the closed polynomial with common denominator 32^48*48!, generalized to the actual rational argument; they are not produced by the kernel's recurrence.
R3: 4 algebra/filtration groups, including actual late_backup, semigroup/inverse, secants, positive-law conditional means and the common-prefix sign reversal.
R4: all 10 precommitted fixed and all 10 queried successful terminal leaves. Expected states are computed from the fixed service-block specification and cumulative event-prefix accounting, not by calling candidate transitions for an oracle.
R5: 6 selector/ticket cases. Consumed successor state rejects selection. The immutable parent remains reusable for offline pure branching; this does not claim effectful exactly-once enforcement.
R6: six service positions times two settlement facts, plus cheap second-head failure and one explicitly offline right-only terminal-algebra fixture. The latter is not a reachable head0->head1 program path.
R7: 18 negative guards. Deliberately mutated external-state fixtures are labeled boundary_fixture; they do not assert complete external-state schema validation.
R8: 12 exact binary64 and target/support boundary cases.
R9: two complete analytic joint-loss/Hessian/bound fixtures, with zero and nonzero ridge.
R10: one unequal-menu case with menu sizes 1,2,3,4, unequal column supports, frozen full Hessian, gradient and quadratic second-difference expectations. Its oracle uses the separate sum-of-pairwise-differences-square polynomial.
R11: 9 L1/L2/bias and malformed-profile cases.
R12: 8 actual rounded full-matrix candidate-gate cases. In particular, improving one column's absolute target error changes F from 1/1024 to 21/16384 and must be rejected globally.

Every recorded observation includes exact expected and actual values. Fractions serialize as decimal numerator/denominator strings. State vectors use the declared state_columns mapping. Every case reports its result and kernel work counters; the report preserves the first unexpected failure, completion counts, per-group counts, all called top-level function counters and completed affine-product receipts. Expected negative tests can set kernel meter first_error while the case passes; these are not confused with the runner's first unexpected failure. The original kernel meter complete flags remain unchanged.

## Scope of a future pass

A pass would qualify these tiny pure-kernel behaviors. It would not qualify the complete graph adapter, fit/projection loop, original constraint/ridge source bindings, typed export/readout, full pre-prefix Episode operator, physical services, data generalization or model adoption. The graph adapter must still keep raw phase-state construction private and preserve full visible transcript grouping.

The peer review authorizing this matrix is immutable blob 403d5484ca08e969c8b8a3cfdfc0565029721b76, 15,032 B, SHA256 14720bd05d7a7c1fb3ecbe2d2296b613f9dd48eedb742a23d44bd945020dae20.
