# Error accounting for two prospective studies

The original three-arm report records familywise alpha = 1/20. Its actual fixed logarithmic factor was 14 for 9,090 coordinates. The second five-arm study is frozen at alpha = 1/40 and factor 15 for 15,150 coordinates. No value in the original report is rewritten.

The first factor is already conservative enough for alpha = 1/40. For each family F and allowance a, the concentration construction uses a factor at least log(2F/a). The attached standard-library checker uses the positive series for exp(x): the exact rational sum of its first 25 terms is a strict lower bound on exp(x). It checks

    sum(k=0..24, 14^k/k!) > 727200 = 2*9090/(1/40)
    sum(k=0..24, 15^k/k!) > 1212000 = 2*15150/(1/40).

Thus the unchanged first numerical intervals can be interpreted at failure allowance 1/40, and the new intervals use the other 1/40. This is a mathematical consequence of the previously fixed factor; it is not a selection of favorable intervals from the observed results.

Let F1 be the event that any covered first-study bound is invalid. Let H1 denote all information known before the second sample, including the first results and the choice of the clock-gate hypothesis. If P(F1) <= 1/40 and P(F2 | H1) <= 1/40 almost surely, then

    P(F1 or F2) <= P(F1) + E[P(F2 | H1)] <= 1/20.

The second hypothesis may depend on the first study because its inference uses new data and a conditionally valid frozen family. The two studies need not be independent as entire procedures. Within each study, the paired sampling unit and the registered comparisons still have to satisfy their own assumptions.

This accounting covers exactly these two prospective families. It does not certify historical experiments, the implementation of the concentration theorem, the generator's relationship to a production environment, or any unreported repeated trials. The check does not read observations or create new ones.
