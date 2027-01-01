# Independent review of affine target realization

The theory agent independently read edit.py and qualify.py without
modifying either implementation or running additional training.

Initial reviewed source identities:

- edit.py: 684bf51f4eb7ad7c522baf0f37fe3832ce83c30efa5013390e480e3e8b81f6f1
- qualify.py: d02feea0db282e388a04acc1175d9372c4bb5dd401e4e882b73542de313f4e56

The review found the following formulas consistent:

1. Target fields are evaluated at caller-supplied costs and fixed encoded
   coordinates before subtracting the fixed V and W contributions.
2. The affine design is inputs plus an intercept. The augmented least-squares
   solve minimizes the stated prior-centered ridge objective for U and bias.
3. The normal residual, one-anchor rank-one formula, same-family teacher
   shrinkage bound and componentwise contraction-resolvent error bound agree.
4. Every other controller array is retained, so the existing whole-box
   cost-coupling and state-feedback budgets remain unchanged.
5. The contradictory-anchor case is a valid negative control.
6. The qualifier's forbidden-adjoint sentinels establish absence of the
   public neural VJP calls on this path.

The reviewer observed the original qualification job
1a2a0dc14cd-d253-ebdb succeed with empty stderr. Its console summary reported
drive-inversion error 2.80e-14, independent normal-solve error 3.33e-16,
teacher-parameter error 4.36e-6 and additional synthetic-context cost error
at most 7.68e-7. These numbers describe that original qualification only.

The review requested a precise distinction between the instantaneous target
boundary and the next actual boundary. The root implementation owner is
adding the explicit reachable-next-boundary preprocessing and corresponding
qualification. The accompanying THEORY.md derives that extension, its
strict reachable interval and same-old-state error propagation. The
initial source hashes above do not claim to qualify an unseen later
implementation of this helper; the final helper review is recorded
separately when its source is inspected.

Other scope qualifications:

- Positive ridge strength generally leaves a nonzero drive residual, even
  for consistent teacher targets.
- Frozen-context anchors need not represent future free-running occupancy.
- Target discovery from labels is outside this realization operation.
- Numeric derivative estimates and scalar inverses are not outward interval
  certificates merely because the exact-real error theorem is valid.
- U changes can change input sensitivity and actual local dynamics while
  the conservative state-feedback bound remains fixed.


## Final next-actual-boundary helper review

The theory agent then read the complete added helper at edit.py SHA256:

    a660a8ecfb83a9e13ff6c9b75af37e6e685775fde9d671f05851bedab40ec3f4

The matching-matrix and finite-value checks, current invariant box, direct
strict desired interval, inverse-alpha target calculation, second strict
target check, compatible-cost map and immutable return agree with the
derived next-boundary contract. Checking the desired interval before the
inverse also rejects floating-point representations of its endpoints.

The newly authored independent qualification is qualify_next_boundary.py:

    50841573921cba2abfa8a2a5f00957a563d0d44570369c0fd964a52c7792dedf

It uses 16 fixed trigonometric input anchors, different interior actual
boundaries in every cell, and actual cell.initial populations to construct
the summaries. A known same-family teacher supplies desired next boundaries.
It checks only the new conversion and conditional next-boundary behavior.
The original Edit, realize and verify_realization ASTs are compared against
published commit 4307050c1f77e61b3a24312d446b7212f2ce0a62 and are unchanged.
The unrelated original target-only qualification was not rerun.

The new qualification ran successfully as durable job
1a2a0e84923-d253-ee24 with empty stderr. Its retained results are:

- Cost inversion error: 5.56e-16 or less.
- Maximum actual-next-boundary error: 1.780e-7.
- Maximum corresponding bound: 4.423e-7.
- Every individual error is below its alpha-scaled anchor boundary bound;
  the maximum error-minus-bound is -1.131e-8.
- Keeping the mass coordinates exactly the same but shifting old actual
  boundaries leaves the controller summaries and target costs identical.
  The actual next-boundary change agrees with q times the old-boundary
  displacement to 1.15e-16.
- That changed-old-state control misses the original requested next boundary
  by about 0.00703, illustrating the conditional nature of the guarantee.
- Unreachable desired values, out-of-box current boundaries, incorrect
  shapes and both reachable-envelope endpoints are rejected.
- Both neural VJP sentinels remain unused. The computation uses one affine
  least-squares edit, 32 one-step forward runs, 96 population forward solves
  and 1,419 scalar inverse calls.

[NEXT_BOUNDARY_QUALIFICATION.json](NEXT_BOUNDARY_QUALIFICATION.json) has SHA256

    97462eae38178c6079400f7e94ecd8c1ff25f3d7b3d8b20409c13625774f3476

and its companion [NEXT_BOUNDARY_QUALIFICATION.npz](NEXT_BOUNDARY_QUALIFICATION.npz)
has SHA256

    750af05aa92899dec05b3321500c5527090f10a2aff30d15322f79d35b7b56c4

These are synthetic fixed-anchor numerical checks. They are not task
training, useful-target discovery or an unconditional free-running result.
