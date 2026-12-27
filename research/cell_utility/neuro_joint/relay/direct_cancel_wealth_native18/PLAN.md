# Implement the local paid-feedback rule in HIA and C

Use the four-endpoint Q18 probabilities and Q24 weights from
direct_cancel_wealth18. Implement two native calls with the
same ABI on little-endian x86-64. The first receives a sentinel
in place of the unavailable outcome, emits the three quantized
probabilities and leaves weights unchanged. The second receives
the matching case, weights and paid label, recomputes the forecast
and emits the updated masses. Do not use the second operation
to simulate forecasting without the first. Reject invalid lengths,
weights, distributions, labels and rate before writing anything.

Check both rates on every receiver, group and order at the
previous commitment, compare every prediction and transition
to the integer and rational check, and test count boundaries
and malformed inputs separately. No additional key transfer
or observation policy is proposed. Training and feedback are
the earlier read-only archive replay.

Time the complete native pair and its separate halves using
a C loop with retained independent pairs and verified outputs,
after one preparation pass that verifies sequential weight
dependency. Charge both native calls per observed case. Include
optimized C with identical checks and a direct copy reference,
distinguish driver, compiler, setup, validation and kernel time.
Rotate and reverse order after warmup, recording wall and CPU
time per operation over at least six paired repetitions. This
tests local integer cost only. It cannot measure distributed
latency or training speed of a foundation model.