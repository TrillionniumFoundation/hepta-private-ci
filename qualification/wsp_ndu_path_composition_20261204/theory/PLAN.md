# Fixed exact synthetic qualification plan

This is a prospective arithmetic qualification after inspecting current native
sources and previously disclosed B49/Q147 results. No new real-model quality
claim, holdout selection, or statistical experiment is planned. Freeze this
document, THEOREM.md, qualify.py and the two source-pin files before the one run.

The eight fixed cases are:

1. A root improves by 2 while an unvisited candidate state regresses by 1.
   New-policy occupancy gives gain 2; substituting old occupancy gives -1.
2. Root one-step advantage -1 is compensated by a future improvement 2,
   giving all-state differences [1,2].
3. Root improvements [0,1/10] have uniform mean 1/20. With a declared unitless
   one-time cost 1/100, mean net is positive but the zero-gain root has negative net.
4. Raw branch masses [3/5,3/5], values [3,0] and fee 1 produce value 3/5 when
   fees remain inside branches, 4/5 with an incorrect external fee, and 1/2
   under a different normalized law.
5. A negative contribution -2 and probability interval [1/4,3/4] require
   lower bound -3/2, not the product of both lower endpoints.
6. Exact Q32 push-forward of a clipped random utility gives expectation 1/4
   where clipping its mean gives 1/2. A second distribution example reverses
   the ranking of a child mean and the true root expected clipped utility.
7. Positive and negative half-ulp products, a fixed 512-step path, and one
   fixed mixed projection path satisfy the derived discount-aware error
   bound relative to the real clipped recurrence on represented inputs.
8. Identical features with opposite requested signs have an exact positive
   margin Farkas infeasibility certificate. A relaxed optimal action program
   need not be realizable by shared parameters.

All values and expected relationships are fixed in the source. Acceptance
uses only integers/Fractions. There is no sampling, threshold tuning, numerical
optimization, native execution, learned-model array read, or parameter edit.
Native sources are hash-checked for scope provenance only; matching their
hashes is not a native semantic replay.

Use the existing cloud executor CPU, one process, CPU limit 10 seconds,
supervisor limit 15 seconds, memory limit 256 MiB. A cloud allocation would
cost more than this tiny deterministic calculation. Preserve any failure;
do not alter a case to obtain a pass. The output must retain all counterexample
quantities, source/plan identities, timing, and DENY_ALL scope.
