# Exact gain for a specified conditional model

Let Y be the one-hot answer and M its probability vector under the
current evidence. Unhalved multiclass Brier loss has conditional mean
1-||M||² when predicting M. With additional evidence Z the Bayes gain
is E||M_Z-M||² by iterated expectation. The equality is relative to
the assumed model, which can have wrong probabilities on a fixture.

Keep the conditional independence assumption of direct_cancel_cells.
Each remaining flight i has three masses d_i for departed, n_i for
normal and c_i for cancelled. Write s_i=n_i+c_i. Let P be the product
of all s_i, and Q the product of all n_i, set to zero when reservation
metadata already activates an exception. The answer vector is
(1-P,Q,P-Q). Let A and B be the respective leave-one-out products for
i with the same convention on exceptions. Upon observing i, the new
nondeparture term is P'=A times the indicator of a nondeparture. The
new normal term is Q'=B times the indicator of normal status.
Hence P=s_i A and Q=n_i B. Also E[P'Q']=n_i A B=A Q, since a normal
status implies nondeparture. The exact gain becomes

    2(Var(P')+Var(Q')-Cov(P',Q'))
      = 2[A(P-Q)(1-s_i)+B Q (1-n_i)].

This uses only multiplication, addition and subtraction. For positive
s_i and n_i it is equivalent to
2[P(P-Q)(1/s_i-1)+Q²(1/n_i-1)]. With s_i zero the recommendation is
already known to be referral. With n_i zero the normal branch is absent
but observing a departure can still matter. Empty leave-one-out products
are one. Both products for every i are computed by two directional passes
per channel. Subtracting a known unit price from an actual purchase
leaves an optimal single observation at the largest gain, and ties
with no purchase are resolved by skipping. When Q=0 and P is positive,
value ordering agrees with departure probability. When Q>0, an
informative cancellation outcome can reverse that ordering.

## Mixtures

If the selected index is known, chosen independently of hidden outcomes
conditional on existing evidence and with distribution w, the expected
gain is the weighted sum of the single-index gains. This includes a
no-query alternative with gain zero. Under a common price it cannot
strictly improve on the best deterministic net value. A constraint on
average purchase volume can still require randomization at a threshold.
If the observer sees only the returned category and the selected index
is hidden, the observer's posterior is the conditional expectation of
the index-aware posterior. The squared norm identity bounds the hidden
gain by the index-aware one, with equality exactly when the latter
posterior is determined by the visible signal almost surely. Do not
average posteriors with prior weights after observing a signal whose
distribution depends on the index.

The gain formula can be wrong for correlated legs. If two legs always
coincide, each with half probability of departure and otherwise normal,
reading either gives the precise answer and actual Bayes gain one half.
Independence with the same marginals gives one eighth. There is no
claim about subsequent adaptive purchases or about actual realized loss
on a deterministic held request. A learned forecast can get worse after
observing a true status if its joint assumptions are poor.

## Experimental boundary

Each policy reads one public simulated reservation before choosing.
It receives only that record's permissible features and at most one
additional status. The test collector audits complete observations
after forecasts are committed. Its results cannot be accessed by
the policy. Prices are in hypothetical squared-loss units, with
identical mandatory lookup fees omitted from differences. A false
request for confirmation is an offline forecast error. It cannot
activate a write operation.

Account membership follows direct_cancel_read. For the narrower
experiment all flight numbers of an evaluated request must hash into
one panel. Remove that entire panel from the training observations
for the restricted table and compare against the full table on
exactly the same requests. Opposite panels are separately fitted
and applied only to the corresponding held cases. This design ensures
flight-number separation in each fit but still shares calendar and
simulation structure, and selection of single-panel requests can
change itinerary difficulty. The original full evaluation retains
mixed requests. Neither split implies an independently sampled fleet.
