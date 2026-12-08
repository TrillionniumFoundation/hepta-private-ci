# Stable normalization in the independent audit

The original v1 audit remains preserved and returned failure. Its retained-run 16 and 17 checks of four-particle normalized weights had maximum scaled differences 8.530509632009853e-11 and 6.623279702466789e-11, respectively, against the unchanged 5e-11 acceptance threshold. Both compared independently reconstructed masses around -1e6 with retained weights.

Version 1 used exp(mass - logsumexp(masses)). Although algebraically valid, subtracting an already rounded large log-normalizer loses the small normalization term. Version 2 uses shifted[i] = exp(mass[i] - max(masses)) and shifted[i] / math.fsum(shifted). On the already enforced finite-mass domain, the denominator is at least one. The mathematical quantity, scientific source, raw records, population, and tolerance are unchanged. Only this reference arithmetic and the audit schema version changed.

The complete v2 audit actually ran on the same seven recovered archives and passed 4,446,180 arithmetic checks; the overall maximum scaled error was 4.778044626618794e-11. This is an audit-algorithm correction, not a rerun of training or evaluation and not a relaxed threshold. The raw 32.80276186496485-second v1 failure and the 38.32214689796092-second v2 result are both retained.

A separate source review by the portfolio_math collaborator confirmed the real-arithmetic equivalence, the denominator bound, the unchanged tolerance and population, and the finite-mass precondition. That peer review did not independently run the original raw data or invoke Torch. The actual raw re-audit is separately evidenced by REVIEW_V2.json and its durable job records.
