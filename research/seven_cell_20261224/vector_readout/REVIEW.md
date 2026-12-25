# Vector readout implementation review

Reviewed on 2026-12-25 against base `68d5180` by the architecture-audit agent.
The reviewer authored the Python adapter/tests and separately reviewed the HIA
source written by the parent agent. This is not an external independent review.

## Reviewed contract

- One call evaluates a row-major feature matrix against every head. Weights
  contain a final bias coordinate per head; outputs are row-major Q24 scores.
- Shape admission precedes size arithmetic. Exact source lengths and sufficient
  output capacity are checked before source traversal or output writes.
- Every weight and input is validated before the first store, including the last
  coordinate and weights for an empty batch. Rejections preserve output bytes.
- With `Q=2^24`, `d<=64`, `|w|,|bias|<=8Q`, and `|x|<=Q`, every intermediate obeys
  `|acc| <= 8(d+1)Q^2 <= 520Q^2 < 2^58`. Signed i64 arithmetic therefore fits this
  admitted domain. Clipping precedes nearest rounding, with ties to even.
- The adapter allocates real disjoint buffers, checks unchanged sources and
  guards, checks full output preservation on rejection, and preserves unused
  output tails. It does not advertise lengths beyond allocated storage.

## Executed validation

Command: `python -B test_adapter.py /tmp/c484-vector/readout.so -v`.
Observed result: **11 tests passed**, exit 0, test-runner time **0.395 seconds**.
Full transcript: `/tmp/c484-vector/test.log` (execution-local path).

| Coverage | Executed cases |
| --- | --- |
| Exact numerical parity | 96 seeded matrices versus Fraction and Python-int oracles |
| Rounding and clipping | Halfway, neighboring units, odd/even quotient, both clips |
| Complete feature use | Coordinate 64 and the final head affect real outputs |
| Largest admitted shape | 1024 rows × 64 features × 16 heads, extreme accumulators |
| Shape admission | Zero/oversized dimensions and u64 maximum scalars |
| Buffer lengths | Exact source lengths and short output rejection |
| Failure atomicity | First/final weight or input out of range; output unchanged |
| Empty batch | Weights still checked; entire destination unchanged |
| Successful boundary | Unaligned seven-byte tail unchanged |
| Wrapper rejection | Real alias, null pointer, allocated 1 MiB + 1 extent |
| Host admission | Ragged, bool, float, out-of-domain, and wrong image pin |

The guarded adapter also checked source bytes and both destination guards on
every raw call. Native wrapper rejection tests compare all allocated buffers.

## Pinned execution inputs

- HIA source SHA-256: `15793b1c52bef6d0e3549762d77f84870635c170da4fc0b58f4e237eddea3f17`
- Native image SHA-256: `0cd05109aa5f86e6d9f06eafa7787146c69262e6b2dd3965b29274a434e0d202`
- Adapter SHA-256: `9a4c2cec11317df9245d1211aa2d8493fac965ba78abe02c73918795217d219e`
- Tests SHA-256: `748e0050c6d0c5812b4b8945413c4727953a94570773dc050a96b640cbe4c3b2`
- Transcript SHA-256: `7cc5a8fa2dd784e864c1d523378457de62f7e0b991a9ef6fb9b1928b9588c1ac`

## Limits

This validates the finite numerical profile and supplied native image on the
current host. It does not prove universal compiler correctness, arbitrary native
pointer safety, GPU parity, a performance advantage, or end-to-end task utility.
The adapter includes Python packing/copies; its timings are not kernel-only.
The model is an affine readout with clipping, not a trained shared stem or a
stateful seven-role scheduler. Model/source/generation ownership and activation
remain host responsibilities. Loading this research port does not activate a
production model. No product integration, Rust workspace gate, cross-process
recovery experiment, or RSI claim is established by these eleven tests.
