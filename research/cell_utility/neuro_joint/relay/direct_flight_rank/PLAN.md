# Can short exact changes pay for distribution between processes?

Use only the exact common-base setting of the [delta experiment](../direct_flight_delta/PROOF.md).
This study is synthetic, with no inventory queries or new labels.
First prove a tighter representation bound for changed-direction
masks, then verify actual serialization and transport on eight local
processes, including one root and seven peers. Do not extrapolate
to an asynchronous service, external network, token incentive or
security guarantee.

## Codebook

There are C(128,n) × 7^n distinct masks on n changed directions.
Rank positions in colex order and values in base seven. Keep a
two-byte sequence, a one-byte descriptor and a two-byte receipt.
Give each n one descriptor, then allocate the remaining 127 in
ascending n order. When possible spend just enough extra tags to
reduce that n's worst-case body length by one byte, never allowing
an increased body length at a larger n. Prove the precise scope
of this optimality. Verify all lengths and extremal ranks plus
round trips for all singleton and two-direction masks. Include
dense, truncated, oversized, stale and duplicate frame checks.

## Actual synthetic transport

Generate 576 barriers in 12 dates matching the earlier synthetic
random walk. Use a fixed program, dedicated reliable local streams,
one expected sequence, immutable per-day truth and independent local
reports. Each endpoint only consults its own schedule at runtime.
Validate every installed table against the old publication and
verify each directional byte count against the expected codec.
Serialize and account for setup, both receipt directions, all
empty messages and close. Include connection creation, process
launch, setup, data loop and post-close instrumentation timing
separately. Instruments are local test channels and cannot provide
information to an active decision. Compare the original full
observation protocol, fixed ten-bit personalized deltas and
enumerative personalized deltas. Run HIA and C on both delta
formats with the same projected tables. Measure a host-integer
control. Reverse order and require identical non-clock results.
Report median and tail latency, per-endpoint process CPU,
framing CPU and the transfer-rate crossover when time and
communication costs disagree. Reuse the tested native images.
Do not claim latency wins from the byte proof alone.
