# Local multiprocess protocol and latency audit

Exercise [the fixed 32-bit signed-bound protocol](../gradient_bounds/PLAN.md)
through local Unix stream sockets, with independent spawned processes.
Bind code, model and prior scores before timing. This is a deployment
cost experiment on previously exposed public histories. No live users,
payments, network service or task-generalization claim.

## Participants and payloads

The client owns a 320-component float32 feature vector. For each request
send the eight strided 40-component slices directly to the respective
processes. Root owns one slice and all layers after the local projection.
Seven other processes see only their own input slice and local static
parameters. The client receives packed two-bit decisions. Include
model provisioning, initial projection, requests, responses, control,
framing and final status. Separate accounting instrumentation and
application data. The existing cap remains scoped to between-node
payloads and packed final status. Report total end-to-end bytes on
the sockets including all headers. Do not assume that any input
shard or the root's own input arrived for free.

Use explicit little-endian message headers with magic, model, request,
type, endpoint, row count and payload length. Reject truncation, wrong
identity, out-of-order requests and malformed expected responses.
Use finite socket timeouts. No shared tensors between processes, implicit
state substitution, timeout replay or untrusted-peer claims. Report
the distinction between transmitted socket bytes and OS internal costs.

## Comparisons

Run three modes in rotated order on the same machine and same data.

* Central reference in a separate process. One full client input and
  the same split projection arithmetic followed by sequential double
  precision addition and readout.
* Distributed full precision with seven 40-byte responses per row.
* Distributed four-byte shared exponent with signed derivative bound,
  two residual waves and a 35-byte cap per row as in the frozen replay.

Use all 83 batches (512 or last partial) per seed, three timed passes,
three frozen models. Additionally run 32 consecutive 32-row requests
per seed from the start, and 64 consecutive one-row requests with a
40-byte cap because a single mandatory frame would exceed 35 bytes.
Repeat these smaller profiles three times. Warm each profile and mode
once per seed. Exclude model setup and warm-up from steady-state time
but report them. Include feature splitting, serialization, exchanges,
projections, inference and status decoding in the client timer.
Report median and upper-tail request times, throughput and bytes. Separate
first cold process launch, model setup and shutdown. Disclose shared
host load. No predeclared latency win.

Require all distributed full results to match the centralized reference,
all emitted compressed decisions to match it, all repeated decisions
and bytes to agree, and original 512-row cost and coverage to match the
frozen replay. A mismatched or incomplete response cannot produce a
valid action. No transport guarantees beyond this measured setup.
