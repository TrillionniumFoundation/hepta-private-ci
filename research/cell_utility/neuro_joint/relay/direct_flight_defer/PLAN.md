# Can a buyer safely postpone a paid direct support publication?

The [2 by 2 study](../direct_flight_factor/PLAN.md) separated
ordinary publication from private retention. Keep mode 11, the same
single right, previously examined 16 arrival orders by four
placements on both rosters, and the original order apart. This is
protocol evaluation on the same public simulator, not generalization.
Charge .10 per issued query and .0001 per application byte as
before. Do not evaluate inventory before the source lock.
Analytic proofs and exhaustive synthetic tests are separate from
the public inventory run and must be valid for all allowed masks.

## Rules

At each paid direct check after a feasible transfer, let a be the
latest **published** three-bit directional support at this buyer
before the current four-round interval. Let p be the profile just
served and d the low three bits of the complete direct response.
No other endpoint's private observations are available.

* Always publish P using mode 11. Replay the earlier locked path.
* Equal. If d equals a, omit this P publication and shadow subsequent
  same-direction evidence at that buyer which conveys no additional
  state change. No extra word is transmitted.
* Deferred. Also if a is nonzero, the bit p is clear, and d equals
  a with exactly that bit set, defer the complete mask. It describes
  a profile already consumed and makes no previously nonempty mask
  empty. Keep the buyer's own immediate view and withhold later
  evidence on this same key at this buyer. At the start of the last
  synchronization if the last public mask still lacks p, include
  the complete response using the ordinary record. Do not wait for
  the other cells' final transmissions before this decision. No
  new synchronization. Restore the exact day-end public state.
* Forget. Same withholding, without a day-end repair. Include the
  resulting changes to further calendar actions, charges and hits.
  This is an intentionally inexact ablation.

Suppressing a P must not erase already queued ordinary updates.
Each buyer has at most one P-marked key per date under the shared
right. Count local state and checks and relay costs. The claim
requires a full schedule in which every directed pair and profile
occurs at most once per date, truthful immutable same-day support,
completed ordinary synchronization, and decisions that depend on
own support bit and mask nonemptiness only. Preserve counterexamples
to broader claims, including repeated profiles and permanent omission.

## Checks

Lock source and selected trajectories before paired evaluation.
Require exact agreement of actions, purchases, improvements, scans,
delays and each day-end state of Equal and Deferred with Always.
Do not require intermediate public states to agree. Compare uplink
and downlink separately, maximum synchronized changed-direction
counts and saturation. Give a rigorous byte bound and do not
assume that deferral always saves bytes. Require Deferred to have
strictly fewer mean bytes in both rosters and no larger wire total
on any new placement for the separate cost claim. Verify reverse
reduction, missed repairs, shifted receipts and the earlier cost
ledger. Keep any no-change, adverse and failed cases visible.
