# Old-coordinate certificate for one boundary switch

This new profile does not weaken the fixed-frame profile's refusal. It explicitly
constructs the source finite-volume moving-boundary operator K and an immediate
event-cost vector c. Neither can be supplied as a caller's semantic witness.

For an old active bin i, the source uses
cdf(j)=clamp((new_boundary-old_boundary)/H+j-i,0,1). New active-bin mass is
cdf(j+1)-cdf(j). Mass above the grid is retained in the highest active bin;
mass below it enters refractory phase 6. Existing refractory and unused slots
retain their indices. The switch objective charges candidate_cost*cdf(0)
for the instantaneous lower-boundary event. This explicit one-time charge is
not silently inferred from the source's continuation feature.

Let Vb solve Mb Vb=rb and Vc solve Mc Vc=rc for the two nominal F64 reset
components. Their coordinate systems differ. The common-old-frame switch value
is K Vc-c, and its change relative to keeping the old component is

    Delta = K Vc - c - Vb.

The matrix identities give a second enclosure:

    Mb Delta = K rc - rb + (Mb K - K Mc) Vc - Mb c.

The existing verified positive inverse of Mb and its residual enclosure apply
to this right-hand side. We intersect the resulting coupled interval with the
direct interval K[V_c]-c-[V_b]. Equal multiplicative terms in the commutator
cancel exactly; other arithmetic uses outward intervals. Nonnegative right-hand
side implies nonnegative Delta through inverse positivity, independently of
the approximate solve. A zero-cost identity transport between equal systems
has exactly zero Delta.

## What this comparison does and does not mean

The transport coefficients follow the pinned source's overlap, reflection and
refractory semantics. We certify the exact linear problem defined by their
stored F64 words. We report their exact row-mass deviations, and do not quietly
normalize them or claim continuum PDE accuracy. The transfer matrix need only
be finite and nonnegative for the algebraic identity; the source's approximate
conservation check is a separate profile admission check.

The result describes one switch now followed by the new frozen component.
It includes the explicitly declared immediate reset event cost and all future
discounted reward from the fixed new component. It does not certify six neural
ticks that repeatedly change the generator/boundary, adaptive future input,
the readout contrast, or NDU under the real market law. Candidate physical
parameter sensitivities are not production-authorized weight edits.

The original fixed-frame profile continues to reject a changed boundary with
no transport. Here, comparing raw equal indices would be a different and
usually invalid physical question. Exact Fraction checks record both the raw
index change and the corrected common-frame change, without selecting cases
after seeing which one gives a favorable answer.

## Immediate-fee numerical semantics

The point charge is c_i = RN(new_cost * K_i6) for an old active bin, using
one native F64 multiplication. The exact certificate treats this stored F64
charge word as the fee. It does not silently replace it by the unrounded real
product new_cost * K_i6. An unrounded-product objective requires enclosing that
multiplication or subtracting the exact product-rounding difference separately.
Existing refractory rows have zero immediate charge, even when their identity
entry is in column 6. The future reward rc already contains later reset costs;
this declared one-time event is charged only once, before the frozen future law.
