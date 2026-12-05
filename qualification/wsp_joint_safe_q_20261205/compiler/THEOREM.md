# Joint linear and clipped-cost policy improvement on a fixed finite closure

This is a new compilation problem against the true trained fit53 policy, not
against the already edited safe79 policy. The original 64 TRAIN schedules,
29,215 native States, separately normalized physical T and TRAIN-fitted decoder
C reference are fixed. The already executed NDU qualification supplies the
fixed Q32 cost convention and its complete 199,931 augmented-state closure.
No blind256 outcome enters this construction.

## Two advantages, one action set

Let pi(s) be the actual original 608e action, including its native tie order.
Let Vlin be the original policy's linear expected endpoint reward minus future
action fees. For each legal first action a, its linear advantage is
Alin(s,a)=Qlin^pi(s,a)-Vlin(s). Every quantity is enclosed by exact Fraction
arithmetic over the qualified probability simplex boxes. The old action has
advantage exactly zero by identity. For two terminal actions, use their common
endpoint posterior instead of subtracting separate value enclosures.

For NDU, use S=2^32, individually round the actual nonnegative edge fees to Q32
by nearest/ties-to-even, and use the existing cost-only profile: unit discount,
clipped realized terminal outcome minus accumulated future costs, saturation
[-1,1]. The additional cost coordinate c does not enter the native policy,
features, transition law or legal-action set. It is distinct from the fixed
native State.charges field. Define VN(s,c) and QN^pi(s,c,a) for the same old
policy, propagating costs along edges and clipping at realized terminal outcomes
before taking expectations. No immediate fee is subtracted a second time.

The finite set D starts with (s,0) for every native State and is closed under
**all legal reference branches**, adding each edge's rounded fee. It is not
merely the set visited by pi. Existing qualification fixes |D|=199,931 for the
complete 64 TRAIN schedules. Every candidate policy that selects legal actions
therefore stays in this domain from any included context. This result is not
a certificate for arbitrary nonnegative initial c outside D.

For each State, define

    Safe(s) = {pi(s)} union {a legal:
                 lower Alin(s,a) >= 0 and
                 lower AN(s,c,a) >= 0 for every (s,c) in D}.

The native baseline action is checked legal at every row. For NDU, its advantage
is exact zero by identity; two terminal actions use the same endpoint law;
other choices use conservative interval subtraction. At c>=2S every realized
payoff is -1, so every legal action has zero NDU advantage. The minimum lower
bound, its cost witness, minimum upper bound and first negative/uncertain cost
are retained for every legal action, including exclusions.

## Safety of any new argmax in this set

Suppose a deterministic policy pi_new(s) always chooses an action in Safe(s).
For either objective, the difference between its value and the old policy's
value is the old policy's one-step advantage for the selected action plus the
expectation of later policy-value differences under the same transition law.
At terminal actions the second term vanishes. Reverse induction on the finite
strictly advancing tick order makes every difference nonnegative. For NDU the
induction uses (s,c) and its closed successors (s_next,c+fee). The argument holds
for every common law enclosed by the probability boxes, not by treating old
and new paths as independent probability draws.

If a prescribed TRAIN root action has **strictly positive lower advantages for
both objectives at root c=0**, selecting it yields strict gains for both at
that root. All other roots remain nonnegative, so each uniform 64-root mean has
a positive lower bound at least that target advantage divided by64. This is
not strict improvement at every cost: saturated contexts necessarily have zero
gain.

## Parameter compilation

Keep the original encoder, Belief, physics and all non-network fields fixed.
Only the three existing Q rows and biases (147 F64 coordinates) can change.
For every legal action outside Safe(s), require its new score below that of
the old action. This sufficient constraint allows all safe actions to reorder.
At the one selected root, require the target to beat every legal opponent.

Use exactly the prior qualified affine construction: displacement L-infinity
<=16, L1<=128 including biases; final margin delta=2^-20 and n_Q*2^-35 native
score error allowance. The implied absolute Q coefficient bound is below17
for the actual original model. The solver uses2delta internally, with the same
error allowance; the serialized exact gate keeps the original delta.
Unchanged terminal comparisons use actual(score,-index) order. No false
positive margin is imposed between two immutable scores.

One numerical minimum-L1 LP proposes parameters. Complete serialized Fraction
checks, actual full native forward/DP for both objectives, and protected-word
verification are independent required gates. LP infeasibility/status alone is
not a rigorous infeasibility proof. A failure stops this fixed target; it does
not authorize choosing another target, relaxing a margin or changing a budget.

This is finite-domain, data-based parameter fitting/compilation. It does not
maximize all root values, prove minimum L0 or exact LP optimality, authenticate
a market law, provide a population-decoder guarantee, or establish general
NDU safety. The stronger all-cost breakpoint theorem remains a separate,
unimplemented extension and is not substituted for this finite closure.
