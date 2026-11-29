# From an original outer witness to a quantitative value upper bound

This pure component leaves the completed five-parent experiment unchanged.
It creates no edit and runs no neural forward, numerical optimizer or new world.
It uses the original shared Q147 ball and the same radius-dependent outward
rounding enclosure. Its conclusions are conditional on authenticated inputs,
numerical premises and a deterministic fixed-B head.

## One forbidden decision

Let U_g be the exact fixed-B Bellman initial upper for graph g. For a row of the
original policy-cell system, let (g,s,a) identify its world, state and winner.
Define U_g^{-s,a} by forbidding action a at s and retaining every other original
fixed-B allowed action at every state, including suboptimal actions and ties.
The finite DAG admits exact backward Bellman evaluation of this family.

For any policy whose global statewise action at s differs from a,
its initial value is at most U_g^{-s,a}, whether or not it reaches s.
Thus d(g,s,a)=U_g-U_g^{-s,a} is a nonnegative exact loss floor for that event.
An avoidable state or an equally good alternative can give d=0.
A tie before s does not force d=0: all optimal routes may merge at s.

No negative infinity is inserted. If forbidding a would leave an empty action
set, the implementation rejects that case. The original policy-cell builder
normally eliminates comparisons at states without any variable rival.
This explicit rejection avoids invalid zero-times-infinity arithmetic.

## The shared-head upper

The original source-bound system has necessary inequalities A_i delta >= b_i
whenever the actual represented head chooses row winner a_i at state s_i.
For any nonnegative lambda, the unchanged exact dual evaluates

    L(lambda) = b^T lambda - ||A^T lambda||^2 / 2.

If L(lambda)>R^2/2, every delta inside the original ball violates at least one
row with lambda_i>0. At that row its actual action cannot be the original winner.

For fixed nonnegative world weights w_g, put F_upper=sum_g w_g U_g.
For every head in the admitted family, some positive-multiplier row i therefore
implies F(head)<=F_upper-w_{g_i} d(g_i,s_i,a_i). Consequently

    F(head) <= F_upper - min_{i:lambda_i>0} w_{g_i} d(g_i,s_i,a_i).

The implementation first binds and checks the complete original multiplier
vector. It sets to zero only entries whose weighted decision loss is zero,
then recomputes the exact dual with the unchanged original A, b and R.
Only if this filtered vector still gives strict exclusion does it issue the
quantitative upper. Deleting multipliers need not improve the dual; there is
no monotonicity assumption, multiplier rescaling or further optimization.

Zero-weight worlds cannot create a positive objective loss. The filter drops
their rows. Their presence therefore cannot manufacture a strict weighted
upper from an obstruction affecting only a task with zero objective weight.

This is a valid relaxation: different worlds and different forbidden cases
may choose mutually incompatible policies. That can make the bound loose, not
invalid. A verified feasible head reaching this new upper would separately
establish global optimality. This component never asserts such attainment.

## Exact arithmetic, binding and execution scope

Nonnegative stored edge weights are used exactly, without renormalization.
Fees remain inside each continuation term p*(V_child-fee). Ordinary Bellman
comparison and the proof above do not require their sum to be exactly one.
All explicitly computed new fractions are limited to 8192 numerator/denominator
bits; intermediate Python arithmetic also requires a future owned CPU/memory
envelope. The original source modules are reused without modification.

Original row, input and whole-multiplier digests are checked before filtering.
The new record additionally binds this source and exact objective weights.
These algebraic bindings do not establish ownership of private artifacts:
source_authenticated and numerical_premises_authenticated remain false.
A real driver must verify original artifact bytes, source pins and numerical
capsule, and reproduce the original full dual fraction before consuming a bound.

Each distinct involved decision has one complete constrained Bellman DP.
All source reconstruction, two exact dual evaluations, graph work, failed
prefixes and final 1MiB certificate serialization are counted or externally
metered. No result is returned after a budget or output-limit failure.

The eight controls include complete finite-policy enumeration, mandatory merge
after an earlier optimal tie, avoidable/zero-edge states, nonunit weights and
fees, a manufactured strict bound of zero, objective weights including zero,
absence of a witness, input corruption, and interrupted execution.
They are not actual checkpoint results or fresh-world validation.
