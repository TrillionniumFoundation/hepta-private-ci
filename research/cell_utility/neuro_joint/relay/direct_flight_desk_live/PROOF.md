# Physical receipt order on a local reliable stream

The parent is endpoint zero. The other seven processes communicate
with that endpoint through precreated socket pairs. The harness
prepares the public fixed-action trajectory once per placement.
Each endpoint logic receives its own support updates, legs, buyer
requests and historical authorization bits. It reads them at the
matching batch. The trajectory holds fixed the first task policy,
retries, selected tool outcomes and prior authorizations. Only
endpoint one has a task-to-buyer table as a logical input. A forked
process can inherit other memory. The benchmark makes no isolation
claim.

## Order within a barrier

At most one buyer request precedes the sender's data. The root reads
all seven uploads, handles eligible exercises on the preceding
window's prices, merges changes, then chooses the new supplier
match and computes final prices. It sends endpoint one the full
price correction on that endpoint's regular downlink. In directory
modes the recipient replies when its own complete submissions
plus corrections imply a nonempty set, as in the [in-memory
proof](../direct_flight_desk/PROOF.md). The root already knows
the same count from the actual merge. It reads the exact number
of bytes, including the barrier, before addressing the other
recipients. Their corrections include required supplier prices.

The new frame reader consumes one optional partial prefix, one
optional complete-price field and exactly one support field, so a
following confirmation byte is never itself a price. The reader
still handles the existing independent buyer and seller command
frames. Immediate status uses a separate one-byte write. In the
deferred case append the byte to the *next* regular downlink for
endpoint one. Its next ordinary upload can arrive earlier, and
any purchase in the next window can also be handled before it sees
the receipt. Reading that next downlink closes the pending mapping
before even a consecutive mapping can be opened. Every daily last
active barrier has a terminal support frame after it.

Each successful trace is accepted only after all receipt states
have closed, the terminal exchanges and negotiated closes have
completed, both directions agree on every byte, the end support
histories agree and every seller and buyer report the same grants.
The root never obtains an omitted directory confirmation by
replacing it with a purchase receipt. The synthetic lost status
test and separate interruption in an actual deployment must be
rejected. An unfinished report cannot roll back local side effects.

## Fault and cost model

The loss case consumes the full response before dropping its
contents. This is a fault after reading the complete frame. The
root sends full corrections, charges the response and its write,
and gives the scheduler a negative receipt on the next frame. A
real broken byte stream could destroy synchronization. The
interruption closes the write direction before the pending byte,
which must produce an explicit scheduler failure. There is no
reconnect protocol or retry delay assumed here.

Reported writes mean calls to send a complete application buffer,
not system calls or packets. An appended acknowledgment adds a
byte but not a write. The ledger includes all application
handshakes, support bytes, immediate and delayed mapping statuses,
buyer and provider controls, terminal notices and closes. Reporting
pipes are measured separately. Calendar agreement and initial
placement at the directory are supplied externally. One machine's
CPU time and local scheduling variability do not establish remote
throughput.
