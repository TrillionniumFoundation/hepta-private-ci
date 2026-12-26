# Bounds from accepted and suppressed quotations

The observer is the root. It retains its own eligible minima, all
transmitted bids, their dates and publication ordinals, plus truthful
notices of checked purchases from buyers. We condition on the earlier
verified facts that every eligible event was purchased, each has a
strictly cheaper transfer return, and each date-slot request occurs at
most once. A production observer cannot infer the absence of censored
events or honesty from the successful notices alone.

## Two histories with identical receipts

At publication 1, peer A bids 50. A buyer later reports having a
direct quote of 70, no cheaper private route, and paying for a better
transfer after publication 2. Peer B might have no affordable offer,
or it might have observed 60 by publication 2. B does not submit 60
over a public 50. In both cases the full-route transmissions, the
buyer's notice and its purchase are identical. But A has gross count
attribution 1 in the first case and 1/2 in the second. B has 0 or 1/2.
No transcript-only estimate can be right in both cases. The worst-case
absolute error is at least 1/4 for either individual because the two
answers are 1/2 apart. This also holds in expectation for randomized
estimates by the triangle inequality. Under the conditional byte
charge a still stronger ambiguity can arise. The previously silent B
could publish when A is absent. Its marginal byte cost need not be
zero merely because its actual upload was empty.

## Sharp count intervals in the projected model

For each incremental purchase with direct price d let t be the last
completed publication of its own date. The event has no cheaper
private alternative. The known suppliers K are peers that submitted
a price strictly below d by t and the root if its own eligible price
is below d. The root observes previous public minima exactly. If the
public minimum immediately before t was at least d, every affordable
supplier would have had to submit by t. Then K is exact. If it was
already below d, each remote nonbuyer outside K can be a hidden
alternative. The buyer is excluded because every offer from itself
would also have been a private alternative.

Let U be these optional senders, k=|K| and h=|U|. Necessarily k ≥ 1.
A known supplier's gross share lies in [1/(k+h),1/k]. An optional
supplier's lies in [0,1/(k+1)]. Everyone else receives zero. To see
attainability, withhold any hidden decreases for this slot. An
optional sender can be assigned the prior public minimum exactly at
t, without submission. All subsequent visible submissions must be
even lower, and all its earlier visible prices were at least d, so
this choice respects monotonicity. Different date-slot keys may be
set independently. Hence each endpoint's bounds add across events.
They are coordinatewise, not simultaneous endpoints of a box. This
is a model of projected eligible minima and notices, deliberately
ignoring constraints from raw legs and hidden application state.

## Net attribution and what an audit can settle

Let W be the observed added price bytes with all senders active.
For each date-slot let f be the first publication with a finite public
price, numbered 1..11. An earlier private finite offer is impossible,
since with no public price it would have been sent. Under any sender
subset, changes for this slot can occur in at most 12−f publications.
Each slot contributes at most six bytes per direction on seven links
by [the optional block bound](../direct_flight_carry/PROOF.md). Thus

    B = 84 × sum over observed date-slots of (12−f)

bounds every subset's bytes from above. The empty subset uses zero,
the full subset W. In a random entry order, an endpoint arrives
first with probability 1/8, last with probability 1/8 and at one
of the six middle ranks otherwise. Its byte marginal lies respectively
in [0,B], [W−B,W] and [−B,B]. Hence the mean lies in

    [(W−7B)/8, (W+7B)/8].

Subtract this interval from 9000 times the gross count interval.
This is a **conservative outer bound** in units of .0001 score.
Containing zero does not demonstrate ambiguity. Also report a
different convention charging every endpoint W/8 of actual traffic.
Only under this convention do sharp marginal gross count bounds
immediately give sharp net bounds.

A binary test on each optional sender identifies the eligible set
and the exact gross allocation. It does not price suppressed
alternatives in every counterfactual coalition. A second option
instead requests all previously suppressed decreases. Merge with
the actual successful bids and the root's private records. This
restores every local decrease, hence every coalition's bid choices
and exact byte cost by induction. These are independent audit options.
Compare signs before audit fees, and report the effect of subtracting
actual audit costs separately. No additional purchase is created.
These are byte costs of truthful retrospective reports with local
history retention, without network recovery or external settlement.
