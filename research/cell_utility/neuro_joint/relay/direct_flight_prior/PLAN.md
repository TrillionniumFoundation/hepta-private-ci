# Can learning from a cell's older observations improve today's messages?

On all 34 previously paid deployments, train only on local daily
direct fare maxima by directed route and party profile. At close
a cell records the highest available direct party fare it observed
that date in its original selected searches, ordinary retries and
pre-existing first checks. A missing observation does not mean zero.
Use a separate state for every cell and slot. Do not train on the
additional price purchases, paired evaluations, future assignments or
other cells' direct knowledge. Forecast the next observed high before
reading this date. Report squared error for cold and repeated
cell-slot observations separately. Include the number of close-time
edits, storage, host fitting time and chronological examples.

Use a zero prior for missing history. Compare historical maximum,
last observed, cumulative mean by direct update of normal equations,
single-example scalar squared-error backpropagation with step 1/2
and a count-normalized step 1/n. For the latter validate the exact
equality to the normal equation solution, including strict threshold
ties. Keep the unrounded rational forecast. A price forecast never
becomes a ticket or a confirmed quote.

## Fixed budget

Use the same 16-bit cycle with phase zero, per-deployment 336-byte
debit, 511-byte background hold including confirmations and first
registered event per buyer for the entire deployment. An eligible
publication needs a **current day** locally feasible complete
transfer priced below the same-day observed high as before, or below
the forecast. Keep the lowest slot number on simultaneous candidates.
The recipient buys only after comparing the recovered transfer price
against the current confirmed direct fare. No alternative pricing
action is used to train other steps. Include same-day only and
complete publication without price gating under the same quota.
Contrast the pre-budget eligibility, actual sales, invitations, buyer
registration, expiration, budget exhaustion, provenance and net
against the earlier cycle. An improved estimate that displaces a
useful offer counts as a loss.

Keep old costs, acceptance path and 0/8/32 write-fee sensitivity with
coalesced disclosure. No free knowledge of pending peers. The
authorization and grant logic reuses the prior deterministic replay,
not an additional local socket run. Verify that every potential
additional outcome already appears in the paid complete history.
Do not open new test labels. Repeat with reversed simulation traversal
and require identical nonclock outcomes. Public simulator evidence
is conditional on fixed inventory within a day. The deployment does
not assume that past training guarantees future gains.
