# Sharp exercise envelope for the six-shift family

Fix a deployment's primary support, endpoint roster, private
inventories, observed purchases and independent seed schedule.
If more than one event per buyer-day passes the complete paid
eligibility check, stop. The argument needs this bound. Removing
the buyer's own bit from the winning quote must leave a supplier.
This holds because the event requires a price strictly below every
available local option.

## Decomposition

At a given date and slot, compare two policies that choose the
same cyclic shift for this slot. At date opening their price
tables and forwarded-seed tables are empty there. The following
items coincide regardless of all other decisions.

* The half to upload at each barrier follows from paid local
  history and previous uploads. Previous uploads are independent
  of every public bid and every assignment. A provisional upload
  competes for a one-per-endpoint slot across routes, but the
  choice never depends on any shift.
* The receiving endpoint for the first eligible seed of every
  owner at this slot is fixed. Reply amounts and complete prices
  depend only on this slot's local records, forwarded seed and
  the previous public price for this slot. Root matches recombine
  same-slot halves and local inventory only. Ties are determined
  by amounts and supplier masks.
* Every buyer sees the same prior price at that slot. No other
  right of that buyer on the same date can be exercised. Neither
  a purchase nor a rejected opportunity changes primary history.

Induction over barriers gives identical price, owner and exercise
sequences in this slot. Thus testing all six constant shifts
reveals the full exercise matrix per date and slot. Any complete
schedule corresponds to one column selection per row. Conversely
each row choice is implementable by a day and slot lookup, with
one inverse per receiver. Summing row maxima is an attained upper
bound for this family. The union of event identities over all
six columns can be strictly larger than a maximum if two events
at the same date and slot require incompatible shifts. Report
both quantities. The replay of the assembled schedule checks
this argument against the runtime.

## Cost

Price packets can contain multiple slots. Frame size need not
separate by slot. Use measured full-frame increments to evaluate
the chosen slot schedule. Whole dates do separate. Primary masks
and the old local screening history on a new date are independent
of all previous shift decisions, the price state resets, and
buyer rights are per date. The exact daily optimum for any of
the registered tariffs therefore follows by maximizing daily net
for each date over six constant-shift trials. This also proves
the placement and common-shift bounds using the corresponding
coarser groupings. All these optimization certificates reveal
future results. They apply only to the fixed paid disclosure
experiment with the current exercise condition.
