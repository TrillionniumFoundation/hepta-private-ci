# A lower bound on recursive improvement after transfer reversal

[Empirical policies](tree-policy-plans.json) and [tuning evaluation](tree-policy-evaluation.json)
are known. This is a follow-up diagnostic on the same panel. No tuning example,
record from the nine people or fresh network update enters the fit. The known
reversal is the motivation. No independent confirmation is claimed.

## Comparisons

Keep the same integer market and 24 networks. Use each network's enabled
exchange (schedule 124) as the reference throughout. At every date compare
values of the two books in **the same environment**. Optimize a guaranteed
lower bound on their difference in the local utility scale, using the exact
range of slopes of the parent transform composed with the inverse child
transform on values up to 1. Permit adversarial slope selection separately on
each edge. The root uses .45. Never grant information to the policy from this
adversary. Solve on 7,680 examples. Compare the ordinary empirical optimum,
no intervention, and these two sensitivity models.

1. Replace a fraction of each conditional empirical distribution by any
   distribution on that node's own observations. Keep the actual date
   payoff and subsequent observable child together. Use fractions 0, 1/512,
   1/32, 1/4 and 1. Include the root and final stage.
2. At fractions 1/512, 1/32, 1/4 and 1, allow the contamination part to
   use unseen targets with the same current public prefix and any training
   child. Upper bound text loss increase by extremizing the ratio of two
   mixtures over independent component-to-base likelihood ratios between
   0 and 4001. Physical targets range over [0,1] independently. Preserve
   the common clock, fees, network predictions and proposed quantities.
   No bound for a new action on a missing public history.

Track the maximum lower value in the root **utility** scale and convert to
a conservative CE bound. Check dominance of no intervention, prefix
measurability, margins, revaluation of the selected tree and the bound on
the original distribution. Test small trees against exhaustive enumeration,
adversarial draws and the upper bounds on realizable losses. Record how
often a decision changes relative to all-on. Freeze every policy before
revaluing them on the 3,072 tuning examples. Report every variant even when
none trade. Separately diagnose shifts of observed histories and conditional
outcomes, including missing support. Avoid population coverage claims or
any new selection on the tuning panel.
