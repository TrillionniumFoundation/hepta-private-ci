# Stable endpoint-control reference v2

## What this revision fixes

This is a separate numerical revision. The v1 endpoint source (4190cd95),
shared-moment source (9465b421), original 17-test and 6-test receipts, and the
observed-failure transcription (91c37612) remain separate immutable evidence.

The v1 shared-flow formula subtracted large nearby values during contraction.
It returned negative scale for M=1e-8 and the wrong positive control direction
for M=1e-10. V2 evaluates the same geodesic as a nonnegative sum. For u=t/T,

  M(u) = sinh((1-u)D)/sinh(D) + M_final*sinh(uD)/sinh(D)
  c(u) = c_final*sinh(uD)/sinh(D).

Log-sinh ratios use expm1 and log-sum-exp. A small-distance sinhc expansion has
terms through D^6, used only for |D|<1e-3. The pure-scale case c=0 uses the
exact mathematical special case M(u)=exp(u log M), a=log(M)/T, b=0.

For c!=0 the controls are evaluated without differentiating a cancellation:

  theta0 = asinh((M^2-1-c^2)/(2*M*abs(c)))
  theta(t) = theta0 + (t/T)*D
  a(t) = (D/T)*tanh(theta(t))
  b(t) = sign(c)*(D/T)*sech(theta(t)).

Only the rational ratio inside theta0 is constructed exactly from the supplied
binary64 coefficients. This avoids squaring very large floating-point
coefficients, and retains the c^2 term at M=1 even when floating c*c underflows.
The signed log-asinh conversion then returns to binary64. The complete flow,
its derivatives, the control and its minimum-energy objective are unchanged
mathematically. The identities M'=aM and
c'=c_final*cosh(uD)/(T*sinhc(D)) give stable derivative evaluations.

Minimum energy is computed from total path length, not squared control rate:
||displacement||^2/(2T). frexp/ldexp exponent bookkeeping avoids intermediate
overflow and underflow, including T=1e-308 and T=1e308. State time is normalized
before multiplying total displacement; D*t need not be representable.

The single-pair affine flow uses logcosh and signed logsinh ratios. It supports
the observed 1e200 -> -1e200 example with finite full flow (1,-2e200), without
forming the overflowing sinh intermediate from v1.

## Mathematical reachability and numerical support are distinct

The exact shared-moment equations, IDs, contract digest, residual and positive
scale check are unchanged. Positive rational scales such as 1/10^400 remain
mathematically reachable. Their numerical path construction raises
NumericalRangeError when the coefficient cannot be represented, rather than
UnreachableEndpoints. The same distinction covers overflow, nonzero shift or
single-endpoint underflow, and nonzero energies outside binary64 range.

Distinct scalar endpoints whose asinh coordinates round to the same float,
and distinct norms whose log coordinates collapse, are explicitly unsupported.
For example, 1e200 and its next float cannot quietly produce an identity
control while state(T) returns the requested endpoint. This restriction is
separate from the retained and disclosed 64-eps angular collinearity convention.

This is a numerical reference, not a complete exact decision procedure for
all finite input tuples. Ordinary floating-point rounding remains. Ill-
conditioned matrix action, unrepresentable intermediate coordinates or output
components, and coordinate resolution may still require a numerical-range
refusal. No claim of historical-weight recovery, a new LLM forward, native
crate validation, physical decentralized training, or quality-preserving
training acceleration is made by this revision.

## Verification protocol

The source manifest pins seven actual source files by Git blob identity.
The qualifier checks every pin before importing the test modules, records
SHA-256 and size before and after execution, and keeps full test log and
boundary-output bytes. A fresh output directory is required.

The three original test files are byte-identical: 12 endpoint tests, five
shared-affine tests, and six moment tests. Sixteen new tests cover the observed
counterexamples, representable extreme-horizon energies against an independent
100-digit Decimal arithmetic oracle, true range failures, tiny-distance/tiny-
horizon controls, complete-flow RK4 for a strong contraction, and exact-moment
error classification. This is 39 tests, not a reuse of the old 23-test receipt.

An endpoint return alone is not the acceptance criterion. The tests include
control/derivative checks and an independent RK4 integration of both affine
flow coefficients, as well as the unchanged original dynamics/PMP/variational
checks. The RK4 contraction case uses 12,000 steps.

## Actual execution and frozen files

The frozen bundle was executed once on Mac with Python 3.14.3 and NumPy 2.4.2.
It passed 39/39 tests, zero failures/errors/skips, in 0.402542625 seconds of test
time. All seven source Git pins and SHA-256 digests matched before and after.
The original 23 tests were actually rerun against v2; old receipts were not
reused as acceptance evidence.

Representative retained outputs:
- M=1e-10: final flow (1e-10,0), a=-23.025850929940457.
- Homogeneous 1->2, T=1e-308: energy 2.4022650695910073e307.
- The same endpoint, T=1e308: energy 2.402265069591006e-309.
- Single affine 1e200->-1e200: complete flow
  (1.0,-2.0000000000001617e200), finite with ordinary floating error.
- M=1, c=1e-200, T=1e-308: initial controls approximately
  (-5e-93,1e108), energy approximately 5e-93.
- Positive exact slopes 1/10^400 and 10^400 raise NumericalRangeError.
- Distinct +/-1e200 nextafter coordinate-collapse cases pass explicit numerical
  refusal tests; they are not treated as mathematical unreachability.

Artifact Git blobs:
- SOURCE_MANIFEST.json: 4015b106d9e222a36d8af13586de8ab26f46258e
- endpoint_controls.py: 8669f5b9621fe04aa09bbbd0657a95bd60c7f662
- shared_affine/shared_affine_moments.py:
  0d1188487265343117aa7db81867276bd1c68f4c
- test_stable_endpoint_boundaries.py:
  f718a849c7ff377aa7a3c1e5213917958d952f7d
- qualify_stable_endpoint_v2.py:
  1aaa3a954ad85f219cd9b81f4545517d32152ddb
- RECEIPT.json: e671fed674099017f95754b12f36d8023ce3a8ec
- test.log: 41733cd759b1c0781fe50ec36dc7446233b086e8
- BOUNDARY_RESULTS.json: 91bcea52713ec502d95b734cb1a62ba96e6832f1
- Complete execution evidence:
  dd0fd8f329d2b3d58b4df4a0251165301b8c20d1

Durable job: 1a28772c020-774e-4399.
Idempotency key: pft66c-endpoint-stable-v2-4015b106-20261217-v1.
A prelaunch shell-size/NUL validation refusal is retained in the evidence as
execution_started=false. The actual qualifier process exited 0. No Rust gate
was repeated.

The known reproducible v1 failures are repaired and tested within this scope.
This does not close unrestricted numerical precision, general nonlinear weight
identification, or training-performance requirements outside that scope.

