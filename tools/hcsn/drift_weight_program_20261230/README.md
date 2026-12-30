# Bounded continuous drift weight programming

This is a separately frozen, restricted numerical experiment. It connects a
continuous reset-neuron response bound to actual stored parameter increments.
The preceding 151-check integration oracle and all older experiments remain
unchanged. Execution status and observations belong in the separately retained
result; the existence of this source does not establish a successful run.

## Object

Fix relative reset distance x=1/2, noise sigma=3/4, refractory time r=1/4,
horizon T=2, and eight possible events. The neuron starts active at time zero.
The calendar drift is a+b*t/T. The only source points are (a,b)=(0,0) and
(-1/4,0). Each has the four predeclared target response changes
`-1/100, 1/100, -1/40, 1/40`. These are synthetic expected-count targets, not
speech/image targets, NDU payoffs or a foundation-model benchmark.

At each source point, `oracle.py` encloses the continuous M, M_a and M_b, and
c=8*phi(1)/sigma^2. M and M_a use the finite constant-drift first-passage sum.
M_b uses the independently derived cumulative zero-slope formula: a dedicated
formula at a=0 and the nonzero-a formula at a=-1/4. All eight event terms and
their exact parameters are retained. This is not an arbitrary nonzero-b oracle.

## Arithmetic and independent controls

`interval.py` uses Python integers and Fraction endpoints with outward dyadic
rounding at 192 fractional bits. Square roots use integer square roots. A
Machin identity with bounded alternating arctangent tails encloses pi.
Exponentials use scaling, bounded alternating series for exp(-s), and outward
inversion/squaring. Complementary error functions use an exact rational
alternating series in the exact rational square q of their argument, followed
by outward square roots and arithmetic. The finite-series tails, rather than a
quadrature error estimate or agreement with another package, justify inclusion.

The declared finite domains are |exp argument|<=64 and 0<=q<=64. Floating-point
inputs are rejected by these strict interfaces. The package uses no NumPy,
SciPy, Torch, finite differences, numerical integration, optimizer or model
checkpoint. Qualification separately compares retained 80-dps integral values
of M_b and new 100-dps mpmath point controls. Those comparisons are numerical
checks; they do not supply the interval proof.

## The actual parameter increment

For the two frozen features (1,t/T), the exact Gram matrix is

    G = [[2,1],[1,2/3]],   G_inverse = [[2,-3],[-3,6]].

Using interval-gradient midpoints ghat, the nominal one-step proposal is
`delta = d*G_inverse*ghat/(ghat.T*G_inverse*ghat)`. The proposed new coefficients
are then rounded to signed Q32 by exact nearest-even integer rounding. There
is no clipping. The response bound is recomputed for this actual quantized
increment, not for the nominal real-valued vector:

    U = maxabs([M_a]*delta_a + [M_b]*delta_b - d)
        + upper(c)*(delta.T*G*delta).

Acceptance requires the actual coefficients in [-1/4,1/4], the target interval
`[M]+d` inside [0,8], and U<=|d|/4. Thus an accepted increment has a real-model
response error at most one quarter of the requested relative count change,
under the fixed canonical reset model. This does not evaluate the new
nonzero-b expectation or claim that its value has been measured. The exact
base expectation cancels because the target is defined as M(base)+d; an
independently specified absolute target would additionally need its base-value
error accounted for. Rejected proposals retain the old applied parameters.
Zero change is a separate no-change control.

The continuous log-boundary modification is exactly
`-delta_a*t-delta_b*t*t/(2*T)`. Each release must reset the absolute state to
`V=B(t)*exp(x)` so that the relative distance remains x. Fixed absolute reset,
state-dependent random boundaries and financial optimal-boundary conditions
are outside this experiment.

## HIA write and rollback

`native.py` binds the already published 13,720-byte HIA ELF by its complete
SHA-256 and retained build evidence. It does not recompile it or claim native
implementation of the interval oracle. The native ABI requires Linux x86-64,
LP64 and little endian. Its return is a uint64 word: the high 32 bits carry
wrapper errors and the low 32 bits contain the Core result only on ABI success.

For each accepted synthetic pair, qualification owns an exclusive live 16-byte
buffer, applies the two Q32 words, observes a stale-expected-value rejection,
observes a bad-extent rejection, and rolls the pair back. Complete before and
after bytes and the complete return word are retained. The actual written
bytes are decoded independently and the finite-response bound is recomputed
for those values. A separately allocated 33-byte buffer checks the wrapper's
32-byte limit without providing an undersized allocation.

This is synchronous conditional replacement and rollback of synthetic
parameters. It does not supply concurrent CAS, crash-atomic deployment,
general borrowed-buffer refinement, native F64 special functions, a real
checkpoint adoption or a training speedup. Rejected proposals cause no native
write. All accepted temporary buffers are restored before completion.

## Reproducibility and accounting

The protocol binds source bytes, the two mathematical derivations, the old
integral result and the retained HIA artifact. Source/protocol publication
precedes the single scientific execution. Qualification records the actual
environment, both base analytic oracle evaluations, independent high-precision
point controls, primitive work, proposal counts, native calls, complete
rejections and nested costs. Counts of numerical checks are not counts of
training samples. No hardcoded expected acceptance count substitutes for the
actual gates; a nonvacuity check requires at least one accepted target per base
family, and every declared target is retained.

Run, after source review and protocol freeze:

```bash
python -B -m tools.hcsn.drift_weight_program_20261230.qualify --output RESULT.json
```

The qualification file is create-only. The source bundle builder in
`research/hcsn_free_boundary_flow_20261230/cloud/build_drift_weight_bundle.py`
preserves the exact input identities and captures outputs, failures and cost.
