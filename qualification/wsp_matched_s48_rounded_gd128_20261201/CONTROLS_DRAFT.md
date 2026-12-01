# Two implemented public controls; not executed or qualified

Exactly two public unittest methods are implemented in test_matched_gd128.py.
They use no original A, p, c, lambda, H or model. There are three tiny core
invocations: one complete128-step endpoint and two predetermined failure
prefixes. These are new public numerical work when eventually run, not zero
optimization. No original control is rerun.

1. Selected row[1,0], parent(1,0), anchor(0,1/8), INNER1/4. Hand arithmetic
   gives Lbar=1, eta=1, c=1/4+7*2^-54+2^-1075. All128 iterates are
   (1/4+7*2^-54,1/8), final selected loss2^-2151, and cumulative iterate
   rounding L1=2^-1068. Final Q words represent(5/4+2*2^-52,1/8).
   The same single invocation also contains an omitted row[0,1] with INNER
   1/8+2^-55. Its exact raw/represented slack is -2^-55. The core must
   return COMPLETE while rejecting all-row acceptance, despite both radius
   domains passing. The hand source-loop census for n2,d2,k1 is2759.
   This does not establish infeasibility of the complete system.

2. Selected diag(1,2) gives Lbar5. The downward binary64 rate must be
   0x3fc9999999999999, distinct from nearest0x3fc999999999999a.
   First, a fixed cooperative stop after one complete iteration retains
   one whole step with74 completed rational primitives and no final-Q
   result. Second, the same fixture with public-only operation cap73
   retains two already rounded coordinates, attempts74/completed73,
   but no complete-iteration marker. No rate, support, schedule or
   alternative candidate is chosen from results.

Only the original5M ceiling is used in any future original call; the lowered
cap exists solely in this fixed public failure fixture. The two controls
do not prove private workload timing,128-step convergence, original
source-envelope validity, model quality or adoption. They do not run the
five-object original adapter.
