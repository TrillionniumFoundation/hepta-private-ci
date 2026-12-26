# Two receipts can be carried by subsequent work

A trusted sender issues at most one unconfirmed application data
frame per direction over a fixed, dedicated ordered stream. All
sequence numbers are in 1..N, where N=576. A reply at n may be
issued only after accepting the complete valid upstream frame at n.
An upstream frame at n+1 may be issued only after installing the
reply at n. Installation here means application to the local
provisional table. Upstream acceptance means incorporation into
the root's received set, without inferring global success. The
committed implementation must follow this state machine on both
ends. This is neither independent evidence nor a receipt suitable
for a third-party payout.

## Prefix invariant

For one link let U be the number of upstream frames accepted at
the root and D the number of downward replies installed at its
peer. In a clean execution D ≤ U ≤ D+1. When installation of a
reply validates the matching sequence, the peer can mark exactly
that upload confirmed, for a total of D. The next upload accepted
at the root proves installation of its predecessor by the sender's
own sequencing rule, for a total of max(0,U−1) confirmed replies.
The final reply has no next upload. Require an explicit final
two-byte receipt after the peer installs it. This alone moves
the root to N confirmations. Use the high bit of the two-byte
word to distinguish that echo from a repeated final upload whose
first two bytes also encode N. Treat any other sequence or wrong
format as an error. A close message never substitutes for a
receipt. No clock beyond the known synchronous index is used.

Induction over send and receive events gives the following
inequalities in each direction at every clean prefix:

    0 ≤ confirmed ≤ applied ≤ proposed ≤ N,
    proposed − confirmed ≤ 1.

An interrupted write can still have been proposed. An installed
reply without a following valid upload or terminal receipt is
pending at the root. The conservative bound on applied count from
the sender's perspective is [confirmed, proposed]. There is no
presumption that an unconfirmed application was undone. Abandon
the stream on invalid input, incomplete frames or terminal failure.
A fresh common base and new session would be required for restart.
Transport costs of recovery and durable retention are not measured.

## Bytes

Keep the same payload, current sequence and descriptor. The old
protocol charges one two-byte echo for each of 2N data frames on
each link. The combined protocol charges one terminal echo on
each link. Hence exactly 7(4N−2) = 16,114 application bytes are
saved at N=576, with no changed data bodies or handshakes. A
terminal receipt is charged to the downlink. The change is a
timing tradeoff, not an equivalent immediate acknowledgement.
Acceptance latency includes a complete root reduction, and the
reply confirmation can be delayed through the peer's next local
computation. Parties that require immediate separate receipts
cannot use this bound as a substitute.
