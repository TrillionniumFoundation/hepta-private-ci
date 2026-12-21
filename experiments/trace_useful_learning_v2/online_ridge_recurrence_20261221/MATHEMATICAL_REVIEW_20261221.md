# Independent mathematical review — 2026-12-21

Reviewer: /root/source_closure/artifact_relation.
Review method: independent static algebra; no new external retrieval and no
Python, Rust, publication-index, or repository-ref edits by the reviewer.

The reviewer confirmed:

1. The objective uses the Frobenius prior term, with fixed positive lambda,
   fixed W_0, and unchanged feature/target coordinates and normalization.
   A is positive definite and WA=C characterizes the unique optimum.
2. Addition uses the same pre-update P,W for both v and residual.
   Its denominator is at least one.
3. Deletion of an actual current row keeps B=A-xx^T positive definite.
   With t_0=x^T B^{-1}x, d_-=1/(1+t_0) lies in (0,1] and is at least
   lambda/(lambda+||x||^2). Both inverse and weight formulas follow by expansion.
4. Repeated rows require multiplicity bookkeeping. Positive denominator alone
   does not establish that a row existed or that withdrawal is authorized.
5. In the scalar S=2^24, lambda=1/S, x=8 example,
   round(P*S)=262144, rounded P=1/64, and the rounded inverse produces zero
   deletion denominator. Exact d_-=1/1073741825 is positive; rounding that
   denominator to Q24 also gives zero. Exact remaining inverse is S.
6. The moving-anchor values 1/2, 2/3, 3/4, and 5/6 are correct and correspond
   to the distinct objectives stated in the main note.
7. A low-precision inverse-only recurrence needs controlled numerical error
   and a fallback to retained/reconstructible sufficient statistics and a
   stable solve. Epsilon clamping, changing lambda, or ignoring a deletion
   does not preserve the original objective.
8. Accumulation overflow, cancellation, inherited learned priors, cached states,
   and descendant artifacts require separate treatment. Removing a reference
   is not removal of historical contribution.

The reviewer explicitly limited the result to standard fixed-representation
linear-readout RLS / Sherman–Morrison algebra. The review provides no claim of
whole-model BP replacement, measured wall-clock advantage, arbitrary encoder
drift, or automatic provenance deletion.

After this static review, the root agent independently implemented and ran
the finite Python recurrence and batch-reference checks. The reviewer did not
inspect that code; the code's executed evidence is recorded separately.
