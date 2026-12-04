# Post-result wording clarification; sealed bytes unchanged

The frozen THEOREM.md section 3 lists four typed contracts and then says
“the last two unconditioned event contracts.” That shorthand is inaccurate:
`FirstHitWinnerConditionalOnHit` is conditional and its two channels **are**
complementary, as the preceding section 2 already states correctly.

The intended nonrepresentability statement applies to the **unconditioned
first-hit winner with its no-hit outcome**, and to the **unconditioned ever-hit
joint law / generally noncomplementary ever-hit marginals**. A complementary
scalar can represent the conditional first-hit winner probability whenever the
conditioning event has positive probability. It needs the separate hit-event
probability if an application also uses whether any hit occurs.

This note corrects only that cross-reference phrase. It changes no formula,
input, implementation, sealed plan, numeric interval, test or conclusion about
the existing endpoint task. The original sealed theorem remains byte-identical.
