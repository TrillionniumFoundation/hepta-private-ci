# Independent follow-up review: factored row envelopes V2

Reviewer: chain_usefulwork. This is the same reviewer as V1; these are two review
revisions, not two independent reviewers. No model, numerical run, LP solve,
native implementation, compiler or test was executed.

## Exact source binding

The complete final source was read:

- /Users/qianqi/hepta-f83-continuation-20261227/factored-row-envelope-v2.md
- 6,634 bytes
- SHA256 51db6a3b66e80153ecacc739baf3c326cfbc979ea074fb458c3a97fe2e6d46ab

Its predecessor remains the unchanged 5,928-byte V1 source,
SHA256 7c39a21f0d6855c8377cb650ce6647ff820bdfe4419228dacaac563a9b3875c0.
The complete V1 independent review remains 5,814 bytes,
SHA256 568e63809206e8b20d0e3da12fe6dbdde683b501cd74af231763ec38d439f37a.

## Three changes checked

1. **Additive error and supersolution reuse.** The new section 3 paragraph
   explicitly separates gain-row reuse from reuse of U. Changed additive error
   components, their derivation domains and source assumptions require the
   corresponding supersolution inequalities to be checked again. The affected
   error closure includes both changed rows and changed error components.
   A uniformly certified retained b may avoid a new b derivation; it does not
   waive rechecking changed rows against U. This closes the operational
   ambiguity identified in the V1 review.

2. **Representation and arithmetic complexity.** The stated sparse count is
   now explicitly for mathematical sets without duplicate rows. Serialized
   multisets must include stored row count or be deduplicated, and coefficient
   precision contributes to bit complexity. Envelope construction, routing,
   dense dependencies and large local representations remain excluded or
   charged as already stated. The text therefore does not claim linear
   bit-complexity in an arbitrary unvalidated input encoding.

3. **Zero contraction boundary.** The displayed transient bound is stated for
   t >= 1, with e_0 <= U+d w supplied separately. This removes reliance on a
   convention for 0^0 when kappa=0. Under nonnegative rows and w>0, kappa=0
   forces every represented row to zero, so T(e)=b and the positive-time
   bound is consistent.

## Decision and remaining scope

Accepted as a conditional mathematical note. The original convex-hull
sufficiency, precisely scoped common-w necessity, complete-domain contraction,
supersolution upper bound and zero-start lower-bound direction are unchanged
and remain valid under their stated hypotheses. I found no remaining blocking
mathematical defect in the three amendments.

Only the V2 text is presented as final. The original V1 text is retained as a
compressed review input, and both reviews have explicit source hashes.
The existing native 16-vertex profile has not been replaced. This review does
not establish actual row extraction, exact/outward numerical certificates,
distributed asynchronous hypotheses, useful-work gains or production/reward
authority.
