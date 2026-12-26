# Provisional local updates, logical groups and accounting

Partition eight contributors into one or two logical groups. Keep
the physical star unchanged. At the start of a block every receiver
has a last published base. After a local query it applies its own
observed evidence provisionally to its current table. Each sender
records cumulative evidence on that day only. At a synchronization it
sends the current cumulative value of each endpoint whose evidence
changed since its last publication. Within each group the root merges
these changes and applies them separately to each member's last
published base. The receiver reconstructs from that same base, not
from its provisional table. A stale bit cleared in a remote direct
answer can then be removed unambiguously.

For an endpoint, compatible incomplete masks join by union and a
compatible direct report determines a unique complete value. A
repeated observation that a sender suppresses was included in an
earlier publication that day, when every recipient in its current
group had the same right to receive that update. It cannot introduce
any new bit or remove an additional one. Consequently merging the
current changed cumulative records onto the previous base is equivalent
to applying the group's complete day evidence to its morning state.
A check verifies this also against reapplying on the provisional
local tables. Changing the groups within a day without re-sending
suppressed observations would invalidate the argument.

For one global group with one round per block, all members start with
the same state. Choices are fixed before observing any return in the
batch. The joint observation depends only on the set of requests and
the common state. Reassigning requests among participants or reversing
the merge order preserves all selected actions and next-round states
by induction. Sender-specific traffic can still differ. For delayed
sharing the provisional states can differ, so this invariance need
not hold. At the end of the very last batch the publication cannot
improve any scored decision. Earlier day-end publications can affect
later days.

Each nonroot uploads two bytes per changed evidence record. Its
downlink uses two bytes for each changed three-bit endpoint relative to
its own published base, capped at 48. The two headers and two receipts
add 10 bytes. Even with no changes the additional cost is at least
70 × 576 / K. This is a bound under the fixed star protocol, not a
universal communication limit. Both logical splits still use all
seven physical links. The adaptive scorer uses exactly 56 directed
counts and evaluates 35 balanced partitions at each of 11 transitions.
It sees only previously transmitted masks, publicly assigned requests
and the morning tables remembered at the root. Changed bits can
be helpful, irrelevant or stale. Maximizing their count alone gives
no theorem about future utility or group-level harm.
