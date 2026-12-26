# Can conditional discounts close the gap to a learned neural prior?

The [previous transfer](../adaptation/README.md) observed a steep
cost / quality tradeoff for direct vs gradient adaptation. A fixed
additive prior of 16 may be excessive in predictable histories.
Retain every prior training projection and target. No pretrained
parameters or BP in the new methods. Change only the interpolation
between the conditional tables. A count model changes conditional
weights, not weights of a neural checkpoint.

Use the 257-way vocabulary, five-byte context with start padding
and end targets. Compare G with (i) interpolated absolute discount,
(ii) interpolated Kneser-Ney using exact lower-order continuation
counts, (iii) Witten-Bell style local escape mass. See
[Chen and Goodman](https://dash.harvard.edu/entities/publication/73120378-fb0f-6bd4-e053-0100007fdf3b).
Use D=0.75 and the previous smoothed unigram for raw counts, the
same additive floor on distinct predecessor counts for Kneser-Ney.
Use all orders and the same skip-path average separately. Freeze
the full-order Kneser-Ney as primary. Include D=0.5 and 0.9 for
sensitivity only. Show how local supports affect the aggregate,
including non-additivity of naive continuation messages. Demonstrate
that removal of a source's top-order count table plus recomputation
agrees with standalone training. Check normalization and compare
published controls on identical samples. Report CPU and bytes.

Primary quality question on the six [teacher panels](../teachers/README.md)
is whether Kneser-Ney beats pooled G on the new teacher and stays
within 0.01 bits of the R model trained from scratch in each domain
on all six. Rerun that same seeded local network in process to get
paired task rates, verify aggregate scores. Also test against the
mean R on the [two SGD panels](../neural/README.md) at matched
five-symbol information. Rerun the three networks to get paired
averages. No neural outputs supplied to count models. No old labels
can enter training except those in the same training splits.

Whole task resampling across simulated teachers with a shared index
per domain, whole dialogue for SGD. Use 10,000 samples, seeds
24122726–29 for airline, retail, dev and test. Require simultaneous
lower bounds above zero for teacher G minus primary on o4 in both
domains, and above −0.01 for R minus primary on all eight panels.
Ten comparisons with Bonferroni. Require o4 unseen-whole-reply
performance better than G. Report sign and failures. All sets already
known. An efficient narrow solution would not imply replacement of
task learning, long-range language modeling or neural training.
