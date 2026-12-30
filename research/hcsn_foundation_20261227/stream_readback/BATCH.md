# Reading requested ranges in a fixed order

This opt-in experiment plans a known sequence of byte ranges for an
immutable, independently approved snapshot. It is independent of the
default loader. No weights, host identifiers, accounts, or transport are
part of the example.

Run `python3 -B -m unittest test_piece_batch` from this directory.

A request is one or two triples (file number, byte offset, byte count).
File numbers index sizes. For every referenced position the trusted map
pins[(file, slot)] must contain (actual byte length, raw SHA-256 digest).
All arguments stay immutable. A single power-of-two file layout is one
possible source of the positive, uniform piece width. The last piece of
each file may be short. Never treat values supplied by the file provider
as independent approval.

Call partition(requests, width, sizes, pins, budget) for a predicted byte
count and a list of contiguous half-open groups. For each group [i,j),
call gather(requests[i:j], width, sizes, pins, budget, fetch). The callback
fetch(file, slot) must return the complete bytes for that position. The
first occurrence of a content key is used. The caller is responsible for
availability, timeouts and retries. A batch returns only after each key
has been checked. Consume the returned buffers in order, check the
application's own manifest, format and window identities, and release
the batch before requesting the next group.

For an empty cache per group and no prefetch, define C(i,j) as the sum
of lengths of the distinct piece keys requested in [i,j). The minimum
payload for the first j requests is the minimum of D(i)+C(i,j) over
all i<j whose output length fits the budget, starting at D(0)=0.
Every feasible plan has such a final group. Replacing the prefix by
an optimum cannot change the final group's cost. The planner uses
fewer batches to break ties. This does not minimize latency or model
the cost of arrival delays, fetching metadata, or reusing warm state.
A quadratic scan is appropriate only for small offline workloads.

The budget covers staged output bytes. Piece scratch, allocator overhead,
membership tables, returned application data and the source itself are
extra. Bound the host and input independently. Each plan has at most
2048 requests and 32768 piece intersections. Individual groups have
at most 32 MiB staged output and each fetched piece is at most 16 MiB.
The implementation has no publication, billing or model activation role.
