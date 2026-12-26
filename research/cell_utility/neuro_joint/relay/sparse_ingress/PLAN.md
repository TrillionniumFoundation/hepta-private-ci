# Bit-exact sparse feature ingress over the existing local transport

Test the [split residual protocol](../split_residual/PLAN.md) using the
same [multiprocess benchmark](../transport/PLAN.md) roles, model
snapshots and test panels. Freeze program and prior results before
timing. Compare raw and sparse feature transfer with central, full
precision distributed and split-residual distributed decisions. The
central and full controls use the same sequential float64 reduction.
No training, change to model structure or clinical, financial or live
tool action.

## Feature contract

Each remote and the root receive 8 binary structural features and
32 lexical float32 values in strided order. The central process gets
64 binary and 256 lexical features. Accept only positive one and either
zero sign in structural positions. Transmit two structural bitmaps,
one for one-valued entries and one for negative zero. Reject intersections.
For lexical entries send a bitmap of nonzero raw IEEE float32 words,
so negative zero has an explicit payload and positive zero is omitted.
Append indicated words in original row and coordinate order as
little-endian values. Reject nonfinite words, noncanonical explicit
positive zero, wrong size and malformed records. Define empty support,
one and last bits, subnormals and maximum finite values in unit tests.
Keep the model's input contract separate from the serializer's finite
domain. Prove the round trip and worst-case byte bounds.

## Measurement

Use the same precreated Unix stream pairs, nine independently spawned
processes, versioned 20-byte framing, 12-byte diagnostic counters,
direct client input to all required processes and two-bit decisions.
For split responses include an extra request and response phase for
the low-bit and exact bitmaps, including empty frames. Keep the 35-byte
inner cap per row for batch sizes 512 and 32, and 40 for singleton
requests. Include every ingress byte at all eight endpoints as well
as the central comparator's full ingress. Use an explicit mode value
in the existing header to distinguish encodings. Include packing and
decoding in latency. Report cold setup, warm-ups, per-method median,
upper tails, throughput, application and total byte breakdown. Record
shared host load and distinguish steady data bytes from kernel overhead.

Use all 83 batches per seed with last partial, the first 32 batches of
32 and first 64 singletons. Warm up all six modes once per seed and
profile and rotate their order by batch and pass. Time three passes.
Require bit-identical float32 input round trips including signed zero,
identical statuses and internal payloads across ingress choices, zero
emitted disagreements with the central reference, identical repeats,
and original main split-protocol coverage and internal bytes. Require
strictly fewer total socket bytes in each sparse mode than its raw
counterpart on each seed and profile. Report all declines in latency
or service. No inference about a remote network or fresh task quality.
