# Equivalent compiled CPU kernels: measured scope and remaining cost

This is an independent implementation experiment. It does not alter any of
the twenty frozen source roles used by the three-seed audio comparison, and
it performs no fitting. The active density, complete refractory queue,
controller, analytic C/h readouts and full discrete reverse pass remain.

The compiler bridge is a **POSIX CPU experiment, measured on Linux**. It uses
the POSIX `resource` API and an existing compiler accepting the displayed
GCC-style shared-library flags. Windows support is not implemented or claimed;
other POSIX platforms have not been validated by this receipt.

## The measured bottleneck

One preliminary instrumented forward/reverse call on the existing unlabelled
old-calibration features gave the following inclusive profile contributions.
That input scope is retained explicitly in `PRELIMINARY_PROFILE.json`. No
labels, development arrays, or test split were decoded for the profile. All
subsequent candidate checks and comparisons use fixed synthetic inputs.

| Function family | Inclusive time in the instrumented call | Fraction of total |
|---|---:|---:|
| Bernoulli fitted-rate values and derivatives | 0.7593 s | About 48.0% |
| Reset-source normalization and boundary derivative | 0.2459 s | About 15.5% |
| Forward and transpose Thomas solves | 0.2504 s | About 15.8% |
| Analytic C/h readout evaluation | 0.0475 s | About 3.0% |

The total instrumented CPU time was 1.5832 seconds. Inclusive entries overlap
with their callers; the table lists disjoint high-level helper families rather
than adding every profiler row. Profiling changes absolute timing.

Eliminating the Thomas cost alone could improve this measured call by at most
roughly `1/(1-.158) = 1.19`. That observation motivated compiling all three
identified hot helpers, rather than attributing the cost to the band solve
alone. The three helpers account for about 79% of this instrumented call; even
eliminating all of their work would leave the remaining code and state costs.

## What changes, and what remains identical

`kernels.c` implements the same four Bernoulli branches, their derivatives,
the same Gaussian reset smoothing and its derivative, and the same
positive-pivot Thomas recurrence. The transpose path exchanges lower and upper
bands. C compilation disables fast-math and floating multiply-add contraction.
There is no OpenMP or other hidden thread pool.

`compiled_kernels.py` verifies the four relevant reference hashes, loads a
separate instance of the reference batch module, and substitutes only these
three named helpers in that isolated instance. A separately loaded audio
module uses that candidate instance. The imported reference module bindings
and all source bytes remain unchanged. This design makes the comparison's
change explicit and keeps the already sealed scientific experiment intact.

The C reset sum uses ordinary scalar accumulation while NumPy may use a
different reduction order. Therefore the claim is numerical and mathematical
equivalence within declared tolerances, not universal bitwise identity across
implementations or platforms. The actual discrepancies below are retained.

## Prospectively specified synthetic checks

`PROTOCOL.json` was written before `verify_compiled.py` was executed. All
candidate checks and timings use fixed synthetic inputs with the same
batch/width/grid/delay dimensions as the audio model; no dataset is loaded by
this utility. Results in `RESULTS.json` show:

| Check | Observed maximum error |
|---|---:|
| Bernoulli scaled value | `1.07e-16` |
| Bernoulli derivative | `2.23e-16` |
| Reset source | `1.12e-16` |
| Reset boundary derivative | `3.56e-15` |
| Forward and transpose band solve | `0` in the tested cases |
| Complete 120-step forward/reverse chain | `1.13e-15` |
| Best joint objective directional finite difference | `2.51e-11` |

Primitive checks include zero, exact and adjacent branch boundaries at
`+/-1e-3` and `+/-50`, large finite arguments, random arguments, and rejection
of a nonfinite rate input or nonpositive pivot. Complete-chain checks compare
logits, density, age and boundary final state, cumulative emitted mass, every
parameter-gradient group, input gradients and initial-state cotangents.
Mass conservation and nonnegativity pass their predeclared gates. No two-scalar
closure or shortened history is substituted.

## Full forward/reverse timing and the cost of obtaining it

Three paired, alternating measurements used `B=32`, `U=12`, `N=32`, `M=60`,
`T=120`, float64, and one CPU thread. Each measurement includes the encoder,
all population steps, analytic readouts, head, full reverse pass, and release
of the retained tape. It includes no optimizer or parameter update.

| Implementation | Median CPU | Median wall |
|---|---:|---:|
| Reference | 0.90054 s | 0.90062 s |
| Compiled helpers | 0.24714 s | 0.24717 s |

The measured complete-forward/reverse ratio is **3.6438** on this reference
CPU and synthetic workload. Compilation consumed 0.17562 child CPU seconds
and 0.17611 wall seconds. Checks consumed 0.58281 CPU seconds. The whole
validation utility, including imports, compilation/loading, checks, and all
six measured calls, took 5.38503 wall seconds. Loading and individual samples
are retained in the JSON receipt. Source authoring/review, interpreter startup
before the utility clock, and final receipt serialization are not included.

This is not an observed training speedup or quality improvement. The frozen
three-seed results continue to describe the original implementation. A new
training experiment would need its own fixed protocol, implementation and
cost accounting, including any feature-statistic construction or compiler
initialization. The synthetic ratio does not revise the old experiment's
update counts, clocks, scores, or conclusions.

## Necessary model cost versus avoidable representation cost

Let B be batch size, U population count, N active cells, M refractory bins and
T simulation steps. The full population stores `B U (N+M+1)` state scalars.
For the tested model this is 1,116 scalars per example. Advancing the declared
spatial discretization requires work proportional to `B U N`; generic dense
controller coupling adds `B U^2`. A compiled implementation can reduce
interpreter overhead and temporary arrays without removing these operations.
The six analytic endpoint readouts add `O(6 B U N)` work.

The current age queue shifts and materializes M entries at every step. That
adds `O(T B U M)` copying and age-tape storage. The finite-delay information is
necessary; this particular repeated copying is not. With zero-based emissions
E[n] and initial age mass r0[k], the release sequence is exactly

\[
R[n]=\begin{cases}
r_0[M-1-n],&n<M,\\
E[n-M],&n\ge M.
\end{cases}
\]

A ring buffer can read the released entry and overwrite it with E[n]. Its
reverse pass sends the release cotangent to the corresponding earlier
emission, or to the initial age entry when n<M. Final age cotangents have the
same explicit index mapping. For the audio objective, which reads active mass
and boundary at six endpoints but has no dense intermediate age loss, the
age-related work and tape can thereby be reduced to `O(B U (T+M))`. The full
M-dimensional information remains. If an objective explicitly supplies a
different cotangent for every age bin at every time, merely reading that
input already costs `O(T B U M)`; a ring buffer does not remove that cost.

No ring-buffer rewrite is part of this measured version. The present compiled
candidate retains the original dense age representation. The reference
training tape was about 190.6 MB at batch 32; much of it also consists of
active-grid rates, source derivatives and intermediate solve quantities.
Removing age copies alone would not remove all of that tape. Recomputing or
checkpointing other intermediates would introduce a separate memory/time
tradeoff that needs its own verification.

At fixed physical duration, refining the time step doubles M and T together;
doubling the spatial resolution N as well can roughly quadruple the leading
`T B U N` work. This explains why correct finite-grid differentiation does not
by itself establish an efficient large-scale architecture.

## Reproduction

Use a fresh build and output location outside the repository:

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python -B verify_compiled.py --build /tmp/hcsn-compiled-check --output /tmp/hcsn-compiled-results.json
```

An existing C compiler is required. The command installs nothing and refuses
to overwrite a native library or result. Native binaries remain outside Git;
the source, protocol, exact reference hashes and measurement receipts are the
portable deliverable.
