# Value of an observed receipt

## Exact finite optimization

Each deployment receives weight 1280. Conditional independent
status with probability j/4 for n windows and k successes has
integer weight 5 j^k (4−j)^(n−k) 4^(4−n). The mixture over
five rates adds one fifth of each mass. The two binary hidden
effects allocate 640 to each possible hidden sign. Empty strings
under both signs coincide, so add both. Conditional on any one
schedule the marginal status in each of the latter three cases
is exactly 1/2. Joint distributions may differ.

Keep a set of weighted worlds at each common history. Split on
the current visible tuple before assigning an action. If a world
has no next tuple, its continuation is zero. This operation
never reveals how many tuples are left to a continuing agent.
Let C denote R+9 plus two for gross feedback. For a given set W
the immediate weighted gain on inquiry is

    I = sum_w mass(w) (success(w) saving(w) − C).

For a decline the label is empty in each world. Continuing and
splitting on the next tuple gives value D. On inquiry, split
first by the received feedback only, continue each class and sum
to obtain A. The optimal value is max(D,I+A). Break ties toward
declining. Backward induction proves this for finite deterministic
policies. Randomization yields convex combinations and cannot
improve the optimum. Each feedback class can copy a decline
continuation, so A >= D for an optimal policy. Paying C includes
the status on failure. An immediate loss may still be optimal if
A−D exceeds its magnitude. Myopic conditioning ignores this
term. Blind decisions use the same visible prefix and ignore the
statuses, while still paying for the confirmation.

For known independent status with only status revealed, every
continuation distribution upon learning success or failure is
the same as on decline. Thus A = D, including at probabilities
zero and one. Gross feedback can reveal schedule composition.
Failure or success under persistent or shared effects can
reveal other hidden bits. None of these conclusions grants a
terminal oracle's saving to an unasked opportunity.

## Minimal two-window probe

Use one or two prices respectively, with R=2, gross savings 15
and 27, and persistent uptime or outage equally likely. Inquiry
costs 11. With no history the first expected immediate value is
−3.5. Declining then asking gives 2.5. Asking first and asking
again only on success gives −3.5 + (27−11)/2 = 4.5. Status
predicts the second outcome exactly. This example uses no gross
feedback. Its two possible futures are a construction independent
of the receipt data. The tests enumerate all deterministic
policies on a two-schedule extension, with and without gross
feedback.

## Forecast and deployment costs

An entry holds the weighted fraction of successful current
statuses in its training group. The squared probability score is
computed on every opportunity after replay, including those
declined. Conditioning a binary observation on a history gives
mean q. At forecast p the expected loss is q(1−q)+(q−p)^2,
so the conditional mean minimizes in-distribution loss. An
unseen history uses 1/2 and declines. The known marginal and
the smoothed count use that same sequence of observations.
Evaluation on a held deployment may make the fitted forecast
worse. There is no independence assumption about the public
schedule placements.

Receipt decisions are functions of common observations only.
Both sides require the same initialization, training law, policy
and time convention. Stored entry counts include reachable and
off-policy branches computed for the comparison, with the number
of positive entries separately. Summed held counts cover sixteen
different fits. They exclude a deployment ID, a hidden table
selection and the work to fit or distribute the table. Deployment
charges below only concern the incremental traffic of acting
on a prearranged rule. The all-window hindsight sum uses the
cheaper status cost. The fixed filter asks exactly for L=6,
which corresponds to two prices on this trace.
