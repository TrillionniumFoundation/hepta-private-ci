# Diagonal Q12 state: frozen qualification plan

This plan is fixed before the first build or native call of this candidate.
The unit under qualification is one new HIA `f0` step/reset primitive, with
the exact borrowed-buffer contract in `buffer_contract.json`. It is a new
diagonal recurrence candidate, not a qualification or replacement of the
existing GRU, a trained PRED component, or a persistent Cell owner.

## Source and build

Freeze the seven named source files with SHA-256. The deterministic generator
is a source emitter; it is not a compiler. Independently regenerate its text
in memory and compare it with the checked-in HIA file before freezing.
Compile only the new module using the previously qualified, clean compiler
revision `ef784f65c50bcc3c72ffffbb715caadcf0f96b44` and its original 679927-byte
B3 image, SHA-256
`8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a`.
Retain compiler receipt, ELF inspection, linker output and the new library.
Do not rebuild or recount the old 83-module bootstrap qualification.

`build.py` and `check.py` require create-only output directories, verify the
complete source freeze before and after execution, and retain a failure
result. No successful rerun may erase a failed build or native invocation.
A correction requires a separately identified source revision and output.

## Independent oracles

The integer oracle uses direct signed Python arithmetic:
`clip((a*H+b*U+2048)//4096, -4096, 4096)`. It does not reproduce the HIA
offset accumulator. The real reference uses exact `Fraction` arithmetic
with the same quantized coefficients. Every trajectory step checks the
actual native result against the integer oracle, state range, and the
coordinate-wise finite-time error recurrence. Exact reference/error/bound
snapshots and every actual raw native call are retained for reconstruction.

## Predeclared cases

1. All 4096 nonnegative and 4096 nonpositive rounding residues, `a=1,b=0`,
   in eight batches of width 1024. Duplicate zero is intentional.
2. The complete 1225-point product of `a` in
   `[-4095,-2048,-1,0,1,2048,4095]`, `b,U` in
   `[-4096,-1,0,1,4096]`, and `H` in
   `[-4096,-2048,-1,0,1,2048,4096]`, in two batches.
3. Two consecutive width-1024 integer steps from fixed seed `2026121959`.
4. A 256-step width-six trajectory with the exact parameter/state arrays
   and integer input formula in the frozen checker. At step 64, persist the
   actual state and remaining 192 input vectors. One fresh Python process
   loads the same pinned library and resumes exactly that suffix. Compare
   all 192 actual states with the uninterrupted native trajectory. This
   checks explicit state continuation, not a process-crash recovery journal.
5. The exact tight-bound example `a=4095,b=0,H0=2048,U=0` for 256 steps:
   native state remains 2048 and its error equals the geometric bound.
6. Two different positive-coefficient fixed states, and the negative-
   coefficient two-cycle, demonstrate failure of strict native contraction.
7. Fixed-parameter versions reachable from a real reset: initialize using
   one nonzero input with `b=4096`, then zero inputs, retaining both the
   positive fixed-state example and the negative two-cycle.
8. A 33-step width-six rational-input trajectory. Convert exact `Fraction`
   inputs with exact half-toward-positive-infinity rounding; include both
   signed half-grid ties and off-grid thirds. Check the extra input-error
   term separately. No binary64 converter is assumed exact.
9. Reset at widths 1, 6 and 1024; reset the completed width-six trajectory
   and check a real subsequent step starting from the returned zero state.
10. Reject short headers, invalid modes and widths, short/long buffers,
    coefficient/state/input range violations, and violations in the last
    coordinate in both step and reset modes. The frozen checker enumerates
    all cases. Every rejection must leave all three buffers unchanged.

Every call uses three disjoint allocations with 16-byte canaries. The trace
records actual before/after bytes, return status, canaries and elapsed time
before correctness assertions. Source and workspace must remain unchanged.
Aliasing, concurrent mutation and invalid addresses are outside this ABI.

## Execution and acceptance

Use Linux x86-64 and the actual new shared library. The parent is bounded
by 120 CPU seconds and 512 MiB address space. The sole fresh-process suffix
check is bounded by 20 CPU seconds, 256 MiB and 30 wall seconds. Retain its
original command, PID, stdout, stderr, return code and resource measurements;
failure or timeout is not retried. Parent and child CPU are separate, and
the child's wall time is contained within the parent's overall wall time.

Pass requires all fixed cases, guards, exact integer equality, reset,
rejections, finite-time reference bounds and saved-state continuation to
pass, with unchanged source/compiler/library identities. Report actual
call and coordinate counts, including the fresh-process suffix separately.
The tight-bound and two-cycle cases are expected limitations, not failures.

No training labels, checkpoint selection, task score, EVAL acceptance,
production issuer, optimizer state, source ownership, model adoption or
recursive self-improvement claim follows from this qualification. A host
must separately bind the parameter artifact, previous state, reset/epoch,
input source and live permissions for a real PRED call.
