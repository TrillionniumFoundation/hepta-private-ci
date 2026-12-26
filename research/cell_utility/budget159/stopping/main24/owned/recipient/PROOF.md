# What one local delivery can establish

Fix a trusted recipient, a fresh database, a single immutable service
archive and a sequence of checked operations. All application writers must
use deliver. The read-only projection binds the original model and target,
writer, service implementation, slot, kernel and lease. A row with no
terminal result admits no operation. If the forward receipt is complete
and the inverse receipt is pending, only the forward is eligible.

For a transition from version n to n+1 the worker checks both n and the
four expected current words in one conditional update. A separate table
stores the caller's key, complete canonical operation and resulting version.
Starting at zero, the actor version always equals the number of committed
transitions. Reading the stored transitions by version yields a chain of
adjacent before and after bytes ending at the actor's current bytes.

Proof by induction on committed transactions. A writer obtains SQLite's
immediate write reservation before looking up the key. Its inspection and
mutation cannot interleave with another writer. For an existing key the
same canonical payload reads the original version, even after later changes.
A different payload is refused. For an unseen key a mismatched expected
version or bytes changes nothing. Otherwise one version step and one log
insert commit together, extending the invariant. An interruption before
commit leaves neither change after recovery. After commit, loss of the
acknowledgment reduces to the existing-key case. This depends on local
SQLite locking, journal recovery, database integrity and a consistent
filesystem. The finite tests cover exits on either side of commit and
do not induce hardware failure.

The parent bytes return at version two. A fresh key carrying the original
forward request still expects version zero and therefore cannot apply it
again. Checking only the bytes would allow that transition. On the other
hand, the same result deliberately requested under a new training episode
and valid current version is outside this fixed test. External effects,
issuer identity, remote duplicate prevention, utility and payment all
require independent evidence. A historical acknowledgement never reports
that its target bytes are still current.
