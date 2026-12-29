# Sparse compact dispatch on previously seen panels

Keep F and Q from COMPACT.md. The largest measured Q loss on the first
two tasks was 30.2084 percentage points rounded upward. Under an independent
uniform phase in a 12-slot period, each row uses Q with probability 1/12,
so the largest expected loss there is less than 2.52 points. This does
not control the realized loss or the third task.

Primary rule: route positions 0,12,24,... in each held batch to Q and the
rest to F. No label-dependent switch or choice across phases. Time this
rule including all packing, copy and scatter. Use both orderings equally
in twelve timed passes after one warm pass. Compare every routed prediction
to the chosen complete single path. Compare F and Q decision hashes to the
previous measurement. Score also the eleven counterfactual offsets from
disjoint joint correctness counts. Do not select any of them.

Require higher equal-person mean, no lower person or class floor, no loss
over five points, and higher actual correct decisions per scoring second on
every task. For the counterfactuals report the four quality tests only.
Require all offsets to clear those tests for a phase-independent claim.
Fold times use medians, summed within each dataset.
Reference input, attribution and CC BY 4.0 terms are in DISPATCH.md (HARTH)
and PAIR.md (DSADS and MHEALTH). All source signals are public UCI data.
