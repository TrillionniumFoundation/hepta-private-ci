# Independent review of the moving-phase reference

## Scope and source identity

The temporal_implementation reviewer read moving.py and the underlying
scalar shape-derivative helpers without modifying either or running a
new numerical experiment. The root reviewer separately read moving.py
and THEORY.md and reported no additional issue within their stated scope.

The reviewed moving.py SHA256 is:

c172b95e96346827f44881cec76cf5843fe1cc38fc8da1c8f68525ead60fe095

The scalar dependency fixed_upper.py SHA256 is:

7c8abb00d3866557b075c53c71d35490f0c39e2d1873ba71246d4d9b87749cb3

The theory reviewed by root is SHA256:

395e6c0f90c53e8432c5f4b46f338a33223a31ad3eb5a4d331004a24a0697854

## Actual-boundary channel chain

The product normalized_call_cost_derivative times cost_slope retains the
changing C(H) normalization and evaluates the derivative at the actual b.
The analogous product for Risk also uses actual b rather than the held
target-cost boundary.

In the lower extension, Risk remains the b-dependent amplitude M(b);
its b derivative is M'(b), not zero. No additional lower-point derivative
is missing because the spatial Risk slope vanishes at the contact.
At the fixed upper wall, the zero spatial slope likewise makes the
constant extension join correctly with the fixed-H shape derivative.

The observation Jacobian includes both signs of the margin x−b and
the independent direct b output. The continuous state Jacobian agrees
with the specified physical x coordinate and three-state dynamics.

## Stage timing and the reverse

Every stage boundary is evaluated from the same original macro-step b0
and the same target, using its absolute stage time. The q and alpha
factors therefore attach to that original b0 and target even in later
RK4 substeps.

The RK4 reverse processes zero-based stages 3 through 0, with the
appropriate full or half stage step, carries the x/v adjoint across
substeps, and sums the held-drive contributions. The stage boundary
cotangents are accumulated with q for b0 and alpha for the target.
The endpoint-b seed follows the same chain.

Only after collecting the target cotangent is beta'(K) applied. The
actual-b field shape chain and the target-cost inverse chain are
therefore distinct and complete. No missing term was identified.

## Qualification and limits

The source-bound numerical evidence is in QUALIFICATION.json and NPZ.
The independent source review does not replace those tests or claim a
new rerun. The initial C1 central-difference failure and the corrected
two-sided contact checks remain separately documented in ATTEMPTS.json.

The review supports the specified exact-boundary/RK4 algorithm, its
actual-boundary field evaluation, and its discrete pullback. It does
not extend the conditional stability argument to arbitrary step sizes,
claim a global trajectory contraction, or certify interval-rounded
numerics. It also does not supply a training or multimodal result.

**Review outcome:** the implementation chain is consistent within the
documented scope. The independently reviewed package is suitable for
publication with its existing numerical qualifications and limitations.
