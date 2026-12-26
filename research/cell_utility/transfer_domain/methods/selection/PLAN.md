# Can teacher transitions improve method selection with call timing held fixed?

After [prior-turn timing](../context/README.md), the same 5,583 accepted true
calls include 1,553 wrong service-method choices. Dev has 30 pairs but only 27
method names. Collapsing equal names might improve transfer while conflating
providers. All SGD material here is reused. No new data, automated invocation,
or claim that a correct service and method imply correct arguments.

## Alternatives

Preserve all 24,363 prefixes, the full declared catalogue and the previous
frozen binary interaction gate. Fit two additional 53-column one-hot
readouts on the 50,623 training call positions. Apply penalty 4 including
intercept and quantize to Q24 as before.

* Recent uses the 3,649-column timing view including bias. Reuse causal inputs
  but learn a separate target only at observed calls.
* Transition uses the same first 2,624 coordinates (drop cross-word products)
  plus the 1,024-dimensional four-user, last-action text view from the old
  method selector. Add 256 signed buckets of the most recent service family
  (strip only a final numeric suffix), method name, and joint pair. Normalize
  this block. Unknown history maps to zero. Append bias for 3,905 total
  coordinates. Never expose any current or future teacher action.
* Original is the previously frozen 1,025-column method selector. Reproduce
  its original projected scores and the frozen gate before comparing.

Use three transfer matrices on each head. The baseline C is the original
description cosine. M has entries 1 when method names are identical, 0
elsewhere. Test C, M alone and (C+M)/2. No candidate filtering. Use the
mean of Original and Transition under (C+M)/2 as the preselected primary.
One extra comparison changes only the transfer of the same mean to C.
Ties are errors. Compare raw action rank on all calls as well as end-to-end
gated accuracy, first and later calls, repeated or changed service, and
out-of-catalogue identities. Also report sensitivity to completely new method
names and equal-name collisions across providers. No parameter prediction.
For each exact representation, compute a within-panel lower bound from the
multiplicity of different actions sharing an identical input. Check how much
exact provider identity contributes relative to scoring names alone.

## Registered criteria

The primary must beat Original C and Transition C on dialogue-macro full
accuracy with both Bonferroni-adjusted paired bootstrap lower bounds positive
(10,000 draws, seed 24122685), reduce wrong selections with unchanged missed
calls and false positives, and lose no more than 5 points in raw rank on
the 214 calls with a completely unseen method name versus Original C. Keep
failure of any criterion visible. Reproduce the original Q24 weights and
the timing gate. Provide separate proof and verification of normalization,
basis equivalence or its failure under renaming, and count the cost of the
extra head. Do not train on the dev labels.
