# Joint warm margin for a single reusable controller

Study the four [uniform](../direct_flight_uniform/PLAN.md) active
conditions, carrying the remaining zero-trigger conditions separately.
One hidden-history controller, no runtime condition label. For every
active target and every allowed deployment law require at least t
expected full saving versus ordinary broadcast under the zero-extra-
byte [public synthetic opening](../direct_flight_setupcost/PLAN.md).
Also require expected regret at most the best fixed worst regret
on that target minus t, for every law. Average order and response
uncertainty before taking the worst. Preserve all fixed rules. Ignore
no-target ties only for determining t, since they force t≤0.

## Upper certificate from one decision

The old active placement has a single candidate. Before an offer
is open there is no decision. The probability p of buying at the
first open opportunity is the same under both laws. With benefits
24 and 15 and attempted price 11, the independent full saving is
1−7p/4. Under persistence, compared to always asking at its worst
regret 7/4, the improvement is 2p−1/4. Balancing these bounds
forces t≤5/12 with equality only when p=1/3. Any deterministic
hidden-history policy gives t≤−1/4. No universal improvement over
mandatory doubles alone follows.

## Search and transfer

Start with buying every time with probability 1/3 and otherwise
buying only on the second open opportunity. Enumerate every
fixed schedule up to six opportunities, clipping to decline beyond
the schedule. For a pair with one initial decline and one initial
purchase, use the forced weights 2/3 and 1/3. Compare every pair,
including the proposed one. Evaluate the best deterministic schedule
separately. If a witness meets the bound, certify it against every
target-by-law inequality and retain all failures in aggregate.
Also evaluate all prior frozen strategy banks on exactly this joint
criterion. This reuses known figures and aims at an exact finite
frontier, without fresh-data generalization.

Search all deterministic transition machines on two and three
states with two initial roots emitting decline and purchase.
Allow transitions to depend on a purchased outcome. The cheapest
test is a machine that ignores the outcome. It counts opportunities,
never their undisclosed positions. Find the smallest sufficient
state count up to this cap, and retain the four-state construction
implementing the proposed pair. If no small machine works, keep
the unresolved gap. Prefer fewest states, then reply-independent
behavior, then lexicographic transitions. Verify by behavioral replay.

Charge an explicit machine definition plus acknowledgement. Also
show the separate-write fee, provisioned product menu and batch
threshold needed to recover a new installation, including repeated
rotation. Distinguish a preinstalled convention, two legal product
names with a separate selector, an explicit selection field and a
single agreed public product. Report zero-trigger losses when a
bank was installed without need. Compare the worst cold and reused
margins with the best fixed worst regret and full broadcast separately
as well as jointly. Reuse independent mismatch and batch mismatch
formulas, and test the measured menu size or disclose if unmeasured.
Do not count smaller regret as economic revenue. No permissions,
live services or real payment collection are involved.
