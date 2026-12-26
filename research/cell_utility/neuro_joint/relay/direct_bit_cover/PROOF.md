# Minimum disclosure over an entire realized prefix stream

Fix the replayed assignment and receipt chronology. At each decision
with capacity, let w be the confirmed choice, j another teacher, p
the vector of prior rates and M_i its unit prior mass plus the sum
of the weights of all reports already returned by teacher i. A
weight is two for a doubled same-task observation, otherwise one.
For each report r available at any dispatch, a single binary variable
x_r indicates whether to buy it once, as soon as available or whenever
first required.

For the minimum possible disclosed winner score versus the maximum
possible disclosed rival score, cross multiplication requires

    M_j S_w + M_w F_j >= M_w (p_j + M_j - 1) - M_j p_w.

S_w is the weighted sum of purchased w successes, F_j the weighted
sum of purchased j failures. Use only reports returned by this
dispatch. When w loses an exact tie to j the inequality is strict.
Round the right side up for a weak inequality and take its floor
plus one for a strict one. This gives only nonnegative integer
coefficients. Suppress satisfied constant rows and keep the largest
requirement for every duplicate left side.

The [interval criterion](../direct_needed_bits/PROOF.md) proves
necessity and sufficiency at one decision. By induction, a subset
satisfying all rows certifies the complete stream. The verifier still
makes a purchased bit visible only after its own return. No condition
is imposed after the fifth override. The optimum is retrospective.
A live buyer cannot know which purchases will be helpful.

## Integer proof

The optimizer only proposes an upper-bound subset. Count and verify
that subset using integer inequalities and a separate replay of every
interval decision. For residual requirements b and columns A, take
any vector of nonnegative integers y and positive scale T. All
feasible binary assignments satisfy

    T sum(x) >= b·y - sum_j max(0, (A^T y)_j - T).

Indeed b·y <= sum_j (A^T y)_j x_j, and subtracting T sum(x) gives
the displayed upper bound on the excess. Divide by T and round
upwards. The verifier uses integer arithmetic even if a numerical
LP suggested y. A branch fixes one still-unassigned bit to zero or
one. Remove both fixed columns, subtract fixed contributions and
add the count of fixed ones. If the remaining column sum cannot
meet a row, the branch is impossible. Otherwise the minimum of the
two child lower bounds is valid. At the proof-node limit an open
branch claims only its count of fixed ones. The verifier also works
if the proposed upper bound is suboptimal. No solver success flag
is used as an optimality certificate.

## Earliest receipt dominance

For global updates, exchange a later purchased label with an
earlier unpurchased label of the same teacher and bit. At every
deadline the acquired weighted contribution can only increase,
since all such weights are one. Therefore a minimizing set exists
which is a prefix of each teacher and bit class in return order.
Enumerate these class sizes when their product is at most 100,000.
With keys, this exchange need not hold since the earlier bit could
have a different local task contribution. The integer proof covers
both cases.

The added online rule restricts purchases to a teacher whose upper
endpoint can still beat the leader of the lower endpoints, or the
leader itself. It asks for the bit with greatest weight divided by
teacher mass, breaking ties by interval width then earlier issuance.
If the decision is still ambiguous an unresolved bit on one of these
teachers must exist. The rule never uses the as-yet hidden value.
