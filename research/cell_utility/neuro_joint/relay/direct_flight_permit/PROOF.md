# A one-bit spending predicate and a one-byte receipt

## Sufficient statistic

The cost of every activation is eleven. Suppose both endpoints
start with the same public policy and common reset counter. The
coordinator keeps the exact nonnegative balance B. The remote
recipient starts with one bit e = [B >= 11]. It does not
receive B, the current gross amount or an advance indication of
success. In addition to its common visible history, it needs to
know the previous purchased status and e.

Induct on active windows. Both choose the same action from the
same prefix. A decline or an action that cannot be funded changes
neither balance nor permit. An attempt debits eleven at the
coordinator before any status is observed and closes the remote
permit until settlement. At the next barrier the coordinator
adds the trusted realized savings g once and sends

    z, e' = [B − 11 + g >= 11]

where B was pre-debit. Failure has g=0. The recipient installs
the new bit and the common purchase history is updated from z.
An outstanding receipt blocks the next decision and session
reset. After the final barrier the history can be cleared
without clearing credit. Thus all purchases, refusals, gross
amounts, and coordinator balances match exact amount return on
the same path. This argument needs identical exogenous feedback
for actions taken, constant cost and no other operations on B.
A hidden deposit changing 10 to 11, or a price change from 11
to 12 at balance 11, can break agreement. After any such change
a new agreement is necessary.

The recipient receives only the public permission predicate
and success bit per receipt. The predicate and other observations
can reveal information about the balance. There is no privacy
or independent verification claim. For a new setup with no prior
knowledge of the initial predicate, transmit one byte and require
a one-byte echo on the existing session. If both must be sent as
new messages add sixteen more units. Deduct the agreed setup
cost first, then initialize the predicate from remaining funds.
The exact-amount control additionally presumes a common initial
balance. Its distribution is outside the action ledger.

## Finite clock codes

Index active barriers continuously across deployments,
slot = 132 episode + t−1−floor(t/12), for active t starting
at one. A terminal barrier has no new purchase. A permission
receipt uses 4 (slot mod 64) + 2z + e'. A second profile
compares actual amounts on the narrow fixed corpus. Each
accepted gross amount is a multiple of three up to 36 because
there are at most six other price corrections and each reduction
uses a whole three-byte price item. The code checks that premise
on every purchased window. Failure is symbol zero. Accepted
amounts use 1+g/3. Pair these fourteen symbols with slot mod 18
and leave four byte values unused. Enforce the limit for the
current full-list width on decode.

At a known pending slot every admissible payload at a distinct
residue has a distinct byte, so a detached stale receipt from
one to 63 active positions earlier always fails the permission
check. The amount version covers one to 17. At the very next
distance the exact old byte is valid again. No claim extends
to sessions losing their identity or authorized profile. For a
stateless receipt carrying every one of K symbols at every slot,
the K-code sets of any W+1 consecutive slots must be pairwise
disjoint to reject stale bytes at all ages 1..W. Hence
K(W+1)<=256 and both periods are sharp for their declared
alphabets. A constrained state machine with impossible symbol
combinations is a different coding problem. Four outcomes can
arise at a funded decision in the broader model with balances
11 or 22 and accepted or rejected zero-credit transactions.

## Scope of replay

Each endpoint consumes only its own observation and the encoded
receipt. The two instances run in one process. This checks
functionality, not actual process scheduling or independent
settlement. The simulation halts on a missing required response.
It does not silently recover after applying a stale receipt from
a reused slot. A deterministic amount and permission comparison
on the same inputs excludes network delay and computation fees.
