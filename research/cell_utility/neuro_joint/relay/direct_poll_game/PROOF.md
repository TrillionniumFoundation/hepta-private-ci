# Minimax query order for the current assignment

Let a worker have posterior mass m, numerator p, s pending
unit-weight reports and d double-weight reports. If a of the first
group and b of the second are ready, the new mass is m+a+2b.
The success increment ranges from zero through a+2b in integer
steps when a>0. Otherwise only even increments can occur. Every
listed combination is realizable. Each such reply charges the
exact count byte and colex payload for a+b positions among s+d.
For identical resulting scores keep the greatest payload because
only this immediate assignment is optimized.

At any point in a dispatch the decision depends on unresolved
workers and the best fixed teacher among fully polled or originally
known workers. A polled worker's outstanding reports cannot become
available again within this dispatch. Previous positions determine
the price of an unpolled peer's ordinal jump, while a polled peer
charges one byte for its subsequent assignment. The worker set
identifies exactly which peers have already been polled. Therefore
the exact maximum among fixed scores with its tie-breaking teacher
is a sufficient statistic for the local game.

A leaf is valid when the winner with all unknowns minimized still
beats every competitor maximized, or the cap leaves no alternative
to fallback. If a forced choice is available, a further query cannot
reduce total traffic. At most one ordinal escape could be saved, whereas
a poll and reply marker require at least two bytes. The parallel
comparison polls all initially eligible workers in one round when
the initial choice is ambiguous, even if some answers are redundant.

For every permitted remaining query count K, minimize worst-case
remaining bytes. For each possible worker add its poll command
cost and the reply-specific size to the optimal child value with
budget K-1. Take the largest sum over that worker's attainable
responses. Minimize over worker choices. A child needing more
than K-1 queries makes the offered worker infeasible. Different
response histories can realize the largest byte and poll totals.
Keep maxima separately. Solve for every K from zero to the
number of eligible peers. Select either the smallest feasible
query budget with best byte guarantee, or the best byte guarantee
with the smallest budget. Tied choices use the teacher index.
The realized path follows the selected contingent continuation.

This minimax result holds only for the current decision against
all combinations of availability and labels of the pending
requests. It assumes no knowledge of mandatory future completion
times. At the next release the object being minimized changes.
A lower immediate worst-case cost need not reduce total measured
bytes. The historical dynamic program instead optimizes a
specific complete path and uses hindsight. Simulated bytes here
use the same frame format and controls as the earlier sockets.
There are no new physical timings.
