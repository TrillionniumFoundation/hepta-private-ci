# An over-approximation for selective disclosure

A direct reply determines three availability bits on one directed
route. A transfer observation can add only the positive bits of
same-date individual legs. Whenever a bit is determined, its value
agrees with the full direct reply for the date. The checker requires
this for both candidate responses to every query. Write C(q,a) for
the covered bits and X for the vector of current direct availability.
Combining a set of responses retains the old state on uncovered bits
and writes X on their coverage union. This also proves that record
order, repeats and omission of unneeded facts do not alter this union
interpretation. It would not hold for mutable within-day inventory.

Let L and U enclose the date's opening state S bitwise, initially
L = U = S. At a decision on slot i, let A contain every bit that
could already have been determined by an action in an earlier round.
Then direct is possible only if

    U[i] = 1 or (i in A and X[i] = 1).

Transfer is possible only if

    L[i] = 0 or (i in A and X[i] = 0).

Take these as relaxed action sets. They ignore dependencies among
different requests. Add their possible coverage unions to A **after**
all decisions in the round. Accumulate the per-request intersections
of admissible coverages into G, a subset of guaranteed disclosures.
This induction permits selective withholding of any record, including
a local one. It also covers any broadcast strategy using subsets of
earlier rounds.

For a directed triple with at least one positive bit in L, a direct
action is unavoidable over the date. Otherwise no action could have
removed that bit and its own query would have taken direct. This uses
the full three-profile roster for every directed route. Add the whole
triple to G at day end, never before a possibly late query. Every
actual end-of-day coverage C then satisfies G ⊆ C ⊆ A. Since all
produced evidence is finally merged, a valid new pair of bounds is

    L' = (L minus A) union (X intersect G) union (L intersect X)
    U' = (U minus G) union (X intersect A).

For any location, if its opening value and the replacement agree,
they remain unchanged. Otherwise G forces the new value, A permits
it and outside A the opening bound still applies. A second implementation
uses scalar sets of possible values and explicitly considers covered
and uncovered cases. Neither relaxation promises all combinations are
jointly realizable.

For each query take the best minimum-fare success over the relaxed
actions, using paired information only for offline evaluation. Summing
these maxima gives a rigorous upper bound for the entire calendar.
A feasible witness shares every actual selected reply with every cell
after each complete round. Its choices must lie in the relaxed sets.
Whenever witness and upper scores agree, they certify the optimum for
this fixed support policy and allowed disclosure family. Otherwise
the difference is an explicit residual. Even equal values say nothing
about utility at a nonzero communication price.

A feasible query missed by every allowed action has a singleton
relaxed set in this binary task. When that action is direct but
infeasible, a contemporary negative availability fact would be needed
to clear the old positive. When it is transfer and direct alone wins,
a contemporary positive fact would enable direct. A feasible direct
that loses on price requires changing the decision rule to use other
information, such as a relative-price indicator. A second query on a
selected failure can only be triggered by observing that failure.
A suboptimal feasible response has no such signal. These diagnostics
do not give a real controller free knowledge of which queries to retry.
