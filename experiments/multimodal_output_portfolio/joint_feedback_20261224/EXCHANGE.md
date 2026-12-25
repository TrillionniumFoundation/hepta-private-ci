# Can moving orders help at identical spending?

Keep [the high-dimensional GRID contract](FILTERED.md) and [the fixed prefixes](SYNTAX.md).
The pooled 24 and 72 fits are known. The 48 re-fits in the equal-mean study have
been started. No test scoring. This experiment uses all 179 inputs and all 144
physical outputs plus the whole suffix law. Keep four externally determined
delivery dates, no voluntary stopping. Retain the date of each purchased offer.

Train the following three arms from scratch for ordinary leakage, centered
reissue and GRU. Cross each with mean reward and the bounded mixture, where
the high risk weight on a realized date is the original activity code from
training thresholds. Every model encodes all observed inputs and updates
its learned content at every allowed tick. There is no forecast-only loss.

1. Learn a common schedule of orders. Allocate 15 units to the four heads
   and slack with capped proportional allocation. Split each head's capital
   across dates by a learned softmax. Learn both levels.
2. Starting from that parameterization, allow causal exchanges in adjacent
   dates. An exchange of two heads is a signed 2 by 2 circulation. Use all
   six pairs before paying each nonfinal date. Move only within available
   balances. Preserve daily expenditure and eventual total head positions on
   **every** trajectory relative to this network's own unmodified schedule.
   Quantize capital to multiples of 16/2^24 before exchanging and keep every
   exchange on that grid. Include a paired intervention turning off all
   exchanges within each trained network. This leaves its encoder, proposals,
   observation schedule and both budget margins unchanged.
3. Let feedback also alter the eventual purchase mix and the amount retained
   in cash. At each date allocate the current balance by a five-entry softmax,
   truncate at unused head capacity and pay. The date logits are intercepts.
   Reprice the same network without feedback. Do not treat this intervention
   as a pure assignment effect.

Use training subjects 1 to 20, 1,536 AdamW updates of 128 recordings, learning
rate .002 for the original body and .006 for order parameters, norm clip 1,
same three seeds, sample schedule and model sizes as the syntax study plus
the new action layer. Verify common initial parameters and draws. Keep all
54 fits, including null effects. Compare each delivered outcome on tuning
subjects 22 to 25 with actual HIA payments and independent repricing.
Report the different degrees of freedom. Keep prices, scale, deadline and
the two risk evaluations unchanged. Contrast the effect of training from
scratch separately from the paired inference effect. Compare with previous
filtered plans, noting their additional calibration data. Include the mean
and bounded interactions of each body with each controller. Register any
test strategy separately before using subjects 26 to 34.
