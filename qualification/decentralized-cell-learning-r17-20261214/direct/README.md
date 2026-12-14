# Direct candidates with exact integer acceptance

This additive comparison addresses an observed cost in the completed R17
experiment. At width 256, Engine A spent 27.03% of its measured CPU time in
the inherited RLS recurrence. At width 8, that stage alone still exceeded the
complete floating-resolve control. The direct route replaces candidate
calculation while retaining the exact ridge state and Engine A certificate.
The protocol explicitly treats R17 results as known development evidence.

## What changes

The live binary-row state, identities, Gram matrix, RHS, ridge and query
schedule stay the same. After every insertion or deletion, DIRECT_A copies
that state's exact moments, converts them to binary64, and computes a fresh
Cholesky candidate. It stores no recursive inverse. Copying, conversion and
solving are inside the candidate-calculation cost and the total measured loop.

Before issuing an action, it transcribes the candidate with the frozen Q24
quantizer and applies the frozen exact-integer residual certificate. A
refusal remains an abstention. The route does not repeat the same fresh
solve as a nominal fallback; its zero-fallback policy and all refusals are
recorded explicitly. RLS_A retains the original candidate and fallback flow.

Changing the candidate can change Q24 rounding, proposals and refusal sets.
Those changes are recorded, including loss of previously accepted rows. The
two routes must agree whenever both certify an action at the same exact
state. Floating-resolve disagreements are reported as diagnostics and do not
become false-certificate counts by treating floating argmax as truth.

## Why the acceptance proof is unchanged

Let `G = lambda I + X^T X`, `T = X^T Y`, and `Wstar = G^-1 T` denote the exact
ridge system and solution. The floating solver produces only a candidate W;
its numerical error is unconstrained by the acceptance argument. For its
exactly transcribed integer candidate Q with denominator D, form
`R = GQ-DT` using the unchanged Engine A arithmetic. For actions a,b and a
binary query x,

\[
 D x^T(W^\star_a-W^\star_b)
 = x^T(Q_a-Q_b)-x^T G^{-1}(R_a-R_b).
\]

Since `G >= lambda I`, the second term is bounded by
`||x|| ||Ra-Rb|| / lambda`. The same strict squared integer inequality
therefore establishes the same exact-ridge action. The selected candidate
method is not a premise of that theorem. Zero RHS and exact first-index ties
retain the original special cases. A bad candidate can increase refusals;
it cannot bypass the integer predicate.

On this profile the moment entries fit exactly in binary64 before solving.
That fact does not make factorization or solve exact, and the code never
uses it as a correctness oracle. The independent test includes deliberately
zeroed candidate solves to check that the complete action loop still refuses
unsupported proposals.

The original block recurrence solves a matrix whose dimension is the batch
size b. A direct candidate solves the d-dimensional Gram system. Avoiding a
large b-dimensional solve when b exceeds d motivates the width-256 case;
it is not a claim of a universal speedup. Preserving state, certification and
other costs limits the achievable end-to-end gain. On R17's measured Engine A
program, even zero-cost recurrence removal could improve total time by at
most 1.149x at width 8 or 1.370x at width 256. The new solve has positive cost.

## Reproduction

From this directory in the repository:

```bash
python run.py --mode full --output results
```

The runner locates the sibling `fast/` package, verifies the seven frozen R17
execution files and their original manifest, and uses the sibling historical
R13/R15/R16 artifacts through the unchanged recovery helper. For the temporary
workspace the corresponding sibling is `r17_fast/`. `--fast` permits an
explicit location. The inherited fast implementation is never rewritten.

To prepare an offline cloud bundle from a repository checkout:

```bash
python ../fast/make_cloud_bundle.py --output /tmp/r17_fast_inputs.zip
python make_cloud_bundle.py --base /tmp/r17_fast_inputs.zip --output /tmp/r17_direct_inputs.zip
```

Extract the bundle and run:

```bash
python direct/run.py --mode full --output results
```

The protocol fixes widths 8 and 256, three repeats, and the three programs
RLS_A, DIRECT_A and FLOAT_RESOLVE, randomized with seed 17018. Every measured
run also supplies the complete output comparison, avoiding duplicate full
semantic-only passes. All 18 runs, arrays, refusal identities, candidate-solve
counts, stage costs, CPU/wall samples and hashes are retained. The cloud task
budget is 600 seconds, with one numerical thread; the program exits when the
specified work finishes. `--mode unit` runs only the independent small oracle.

## Local correctness result before formal cloud timing

The complete direct event loop passed 108 independently constructed systems
and 2,996 action queries against exact Fraction solutions: 2,806 accepted,
190 refused, and zero false certificates. One hundred systems use ordinary
Cholesky candidates; eight deliberately supply zero candidates, producing
171 refusals and 51 correctly accepted zero-state/zero-query/tie decisions.
Insertion, partial withdrawal, complete withdrawal, exact state rebuilding,
per-event candidate refresh and the declared zero-fallback policy are covered.
This is numerical evidence on small systems, not a model-quality result.

Formal timing results will be added after the frozen cloud comparison. Keep
this experiment separate from the earlier same-candidate A/B optimization;
it allows candidate and coverage changes that that comparison did not.
