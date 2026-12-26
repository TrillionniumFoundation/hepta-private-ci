# One existing receiver can supply addresses

Fix the scheduler's index j before any orders. It is one of seven
active nonroot peers. It has the same public window calendar and
the table of buyer identities as the previous external scheduler.
All suppliers upload as in final broadcast. On the next-window
keys let F be the final price dictionary, H the disjoint union of
j's submitted complete prices and completion answers, and D the
corrections j would receive in the full broadcast.

Every key in H already has an admissible complete price in this
window. Each belongs to F and F(k) <= H(k). A key in F without
a submission by j gets a correction. A key in H gets a correction
exactly when F(k) < H(k). Therefore overwriting H by D gives F,
even on ties and cross-endpoint joins. Provisional, rejected or
wrong-window submissions invalidate this identity. A partial
seed alone is never included in H. The experiment independently
checks equality at every possible receiver before looking up any
address. When F is empty there is no response and no negative
poll. There is no need to observe silence to decide that fact,
since the sender already computed F.

## Ordered exchange

At a regular publication the root first sends the scheduler its
ordinary full downlink. The scheduler reconstructs F. In the
fixed nonempty policy the scheduler replies only if F is nonempty.
The reply names the barrier in one byte, then three bits per buyer
in increasing order of the recovered keys, rounded up to bytes.
An accepted reply targets the other six recipients. A correction
is still sent to each winning supplier without that price.
Targeting changes no candidate, award, order or price on successful
delivery. Co-location lets the scheduler see all active prices and
the buyer map together. The old scheduler saw only the active keys.

The two acknowledgment variants send exactly one status byte for
every expected reply. The barrier byte means acceptance and 255
means rejection. In the immediate variant confirmation costs an
extra write. In the deferred variant append it to the scheduler's
next regular downlink. This is the only possible pending status.
Both sides know when it is due because both computed the same F.
The enclosing ordered data frame identifies the pending barrier.
At barrier t+1 consume that status before recording the next
address reply. There is always a next frame after an active
barrier, including the terminal support-only frame each day. The
negative receipt in the missing scenario assumes an available
scheduler unable to return an address, with the normal data
channel still available. A lost transmitted reply would also
incur its bytes and write.

The receipt reports mapping acceptance. It does not certify
delivery to buyers, grants or consumption. The root acts when the
map arrives. In the deferred variant the peer may have transmitted
its next ordinary upload and a buyer may have already acted
before the scheduler learns about acceptance. When the service
requires earlier completion use immediate confirmation. A dropped
next frame leaves the receipt unresolved and prevents a clean
close. This is an in-order, single-session protocol, without
reconnect semantics.

## Ledger

For one nonempty publication write B for the sum of packed
broadcast corrections, A for packed corrections sent only to
buyers or winning suppliers, and P_j for the difference between
broadcast and targeted costs at j. Let R be the response length.
With correct addresses, incremental savings versus broadcast are

    B - A - P_j - R - 1 - m c

where m is one for deferred receipt and two for immediate, and c
is the fee per extra write. All corrections are measured in full
frames. A separate query with cost Q for the request pays R+1+Q
in address bytes and three writes without P_j. Thus deferred
co-location improves on that service exactly if Q+2c > P_j,
conditional on equal scheduler service and latency costs. In
particular avoiding the request can still lose to separate lookup.

If separate lookup and co-location start at the same point, the
latter sends a full regular downlink instead of a short request
before it can receive the map. Recipients other than j wait for
that complete first hop, resolution and the reply. Broadcast may
otherwise have sent all corrections concurrently. Incomplete,
late or stale assignments default to full delivery, conditional
on remaining time. In the wrong-address diagnostic a former buyer
may recover only when it is the scheduler. On the fixed paid tape
the correct decisions have no competing grants for a buyer-date.
Missing recipients remove exactly those controls with no
replacement. The program checks this identity against the earlier
wrong-address replay. These calculations use no changed labels or
business actions.
