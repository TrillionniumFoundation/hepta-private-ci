# What the coordinator actually observes

A single measured connection represents each sender slot. Create
three new Python interpreters with only their respective stream
endpoint passed explicitly. On a separate local input pipe, give each
worker its own submitted write names and argument objects plus one
recorded write-error flag per group. The workers load the same pinned
public simulator independently and have no need for any other
teacher's messages or the labels. Fresh interpreters prevent accidental
sharing of Python object caches. They do have the same host filesystem
and user permissions. This is a process-level functional comparison,
not private hardware isolation. TCP binds to 127.0.0.1 only, with
TCP_NODELAY. Unix uses connected stream socket pairs.

A four-byte startup profile carries release number, slot, domain
and cache mode. All senders echo readiness in a one-byte status.
Each activation dispatches its group index, in the range 0 to 239
for the one-byte profile. The sender computes (or retrieves) only
the requested candidate's public simulated write effects. It sends
three bytes of metadata and, for a changed state, the four-byte
length of the canonical sparse payload. When a subsequent one-byte
query arrives it sends the complete requested codec packet and
waits for a one-byte acknowledgment after decoding. The application
responds with a one-byte selection to each active sender. Only the
coordinator can compare actual reconstructed states. Identical
metadata and equality imply the same activation prefixes and final
decisions by the induction in direct_compose_needed. The coordinator
stores an independent audit trace separately and checks all outputs
after each batch, outside the individual group clocks. It checks
each sender's recorded byte counts against both directions of its
socket and the earlier in-memory budget. No check can initiate a
candidate request.

A batch start uses two bytes and an acknowledgment per sender,
completion uses another two per sender, and shutdown two per sender
once per subprocess lifetime. Three streams therefore incur fifteen
setup bytes, fifteen timing barrier bytes per batch and six shutdown
bytes. Bootstrap and returned timing metadata are measured separately
and do not count as route packets. Kernel framing, TCP acknowledgments,
OS headers and actual network latency are excluded. End-to-end group
time starts before the first dispatch and ends after the coordinator
has sent the final selections. The enclosed batch time also waits for
the completion barriers, ensuring worker consumption. Sender CPU
includes its calls and response handling, with separate feature and
encoding subclocks. The coordinator CPU and wall clocks are retained
for every pass. Aggregate application throughput counts bytes or
groups divided by the timed batch wall duration. Higher byte throughput
can merely reflect a larger payload, so compare group throughput too.

Run the five codecs once for cold observation, then five rotations
on each set of persistent workers. Only the first pass starts with
an empty controller certificate memo. In cached mode all potential
candidate states are computed in advance, including skipped calls.
No replay cache is used when serving on demand, although the pinned
base simulator remains loaded. Precomputation and fixture preparation
are explicitly excluded from recurring group times and reported as
startup work. The old simulated input has been inspected repeatedly.
No external transaction, measurement of actual LLM inference,
new-user benefit or multi-host scaling follows from this test.
