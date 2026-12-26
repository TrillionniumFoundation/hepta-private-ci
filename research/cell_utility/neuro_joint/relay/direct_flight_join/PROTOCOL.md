# When can the two sides consider an operation complete?

Assume one reliable dedicated stream per peer in one known session
and the [existing control state](../direct_flight_ipc/PROTOCOL.md).
Disclosures are required on all seven remote links. A peer derives
the rank dictionary from its price history, including earlier
submitted bids. The last ordinary support exchange changes no
price, as it takes place at session end. Any final buyer decision
is completed before this reply. These properties permit coalescing.

1. The root sends its final ordinary reply followed by a two-byte
   request in a single application write. The peer can install
   the support reply after consuming its known length. A missing
   request prevents the combined response.
2. The peer sends the two-byte terminal receipt followed by the
   disclosure. The root reads the terminal receipt and can mark
   the support complete. It still needs the self-delimiting
   disclosure. Losing that body leaves a completed support exchange
   and an incomplete audit.
3. Once all reports have been accepted the root sends each peer
   its acknowledgment and close frame together. The peer knows
   that the disclosure was acknowledged only after it reads the
   two-byte acknowledgment. It cannot confirm close before the
   complete close frame arrives. The root knows that a peer has
   closed only on checking the ordinary return receipt.

The old order sends these three appended items separately. Each
link thus removes exactly three application writes, preserving every
field and byte. The support-only control stays unchanged. The
difference in arrival order of information is real. In particular,
a missing late audit on one link can keep earlier peers waiting
for their own acknowledgment. The measured times use one shared
host clock and record *reads* at the receiver. Completion of a write
does not prove its bytes were consumed.

Any missing or invalid field aborts the ordered session. A replay
after an interruption starts with fresh endpoints, context and
empty progress records. Previous partial application and local
costs cannot be undone. A previously executed tool is not thereby
granted a second sale. There is no cross-session enforcement of
payment uniqueness or durable rollback here. A fresh run checks
only deterministic re-execution. The measured workload is a local
simulation on fixed historical inputs.

All wire comparisons use the prior record as well as an independent
same-run unmerged arm. The three logical pieces still count toward
the assigned phase's bytes, including the acknowledgment in the
close write. Count the physical sendall only once, with the carrier
phase. The hypothetical added overhead h is priced per application
write. Subtract h times the extra writes relative to the same
support deployment. This does not estimate a network packet size.
