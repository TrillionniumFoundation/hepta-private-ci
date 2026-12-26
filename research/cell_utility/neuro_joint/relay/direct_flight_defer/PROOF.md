# Deferred publication of a consumed support bit

## Model

Each day's stock is immutable and common to all endpoints. A
complete direct answer for a direction has the same three-bit
support d throughout the date. A partial positive answer is a
subset of d. The previous published support a may be stale. In
one calendar each directed pair and profile occurs at most once
per date. The primary choice is determined by its own support
bit. Given the primary response, payment uses only the indicator
of nonzero directional support and that endpoint's daily balance.
All same-batch primary choices are frozen before updates. The base
four-round exchange always completes, including a final boundary.

This intervention concerns only P, a direct search after a valid
transfer. Let p be the profile just served. Every issued P still
selects the cheaper feasible answer immediately. For the rest of
the day the buyer remembers a private complete record when it
suppresses P. It keeps the existing ordinary messages already
queued, and shadows subsequent same-direction messages from that
buyer because their information is contained in the complete mask.
The private mask is used locally. No other endpoint learns it
except through ordinary transmissions or the final repair.

## Exactness

If a equals d the public word is already correct. Every later
same-date report keeps that word unchanged. The sender can omit
the complete record and shadow later same-key observations without
changing any support. This need not require a cost saving.

Suppose instead a is nonzero and d is a plus the formerly clear
bit p. All positive bits in a are true. Starting from a, every
subsequent published or provisional mask for the direction is
either a or d, since a partial report is a subset of d and a
complete report equals d. In particular every mask remains
nonzero. Any divergence between the two executions can only
affect bit p. Every later request for this direction has a
different profile, so its own bit and the nonempty predicate
coincide. An observation on a different request can include this
direction, but it still satisfies the same subset property.

Induct on simultaneous rounds. The same available requests and
daily rights give the same primary action and first response,
hence the same eligibility, paid calls, answer and remaining
rights. A different publication decision for an already deferred
direction cannot cause a second deferral of another bit. While
the only missing bit is p, another profile cannot qualify for
the same one-bit rule. Once the actual public word reaches d it
stays there. Other directions evolve under the same argument.
At the final boundary the buyer sends the complete record if
the last published mask still lacks p. It does not rely on the
other endpoints' unpublished actions. The resulting common final
support equals the always-publish state. Induction across dates
therefore extends to the entire calendar, including all actions,
payments, gains, inventory sweeps and additional wait batches.
Intermediate masks and transmission costs can still differ.

The single P right ensures at most one such marker per buyer per
date. One possible representation stores a seven-bit direction,
three-bit complete value, two-bit profile and a two-bit disposition
in a 16-bit word, including an inactive code. It is local state,
never appended to the on-wire record. The executable Python
object sizes are larger. No claim of fixed interpreter memory.

## Charges and caveats

A complete update ordinarily dominates any later partial updates
at its buyer. An omitted Equal marker can be shadows-only and
cannot increase uplink records. A deferred marker can create one
additional uplink record if an earlier ordinary record has already
been queued on the same key in this interval. It would have
coalesced with the complete P in the base method. Leaving that
ordinary record intact and repairing later can cost an extra
two bytes for a nonroot sender. If nothing was already queued,
the base complete record would have been sent and the delayed
repair can cost at most the same uplink. A prior complete record
cannot suppress that base transmission because p was still clear
in the buyer's own view before payment.

Over all boundaries the same number of directed changes occurs.
Each deferred direction's sole a-to-d change can move from one
boundary to a later one. An unchanged Equal key never moves.
For x changed directions a peer receives min(2x,48) payload
bytes. With no saturation the total downlink is unchanged. Moving
one change costs at most two extra bytes per peer, or fourteen
bytes across seven peers. Saturation means the later change can
cost more even with the same number of total changes. Thus the
wire excess is at most two times the number of previously queued
nonroot deferred markers plus fourteen times all deferred markers.
This upper bound does not guarantee a saving. Actual deployment
counts and saturation remain necessary.

Without the last repair an uncovered p can alter tomorrow's first
query. Repeating profile p on the same date would also invalidate
the action proof. Merely suppressing a transition to the empty
mask can change other profiles' payment eligibility. Cases for
these failures and both byte overheads are in the synthetic tests.
