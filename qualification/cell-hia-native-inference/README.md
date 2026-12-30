# HIA native Q24 linear inference

This package implements an exact bounded integer dot product in HIA and calls
its emitted x86-64 machine code. It closes the numerical inference portion of
a small frozen linear head. Python assembles, marshals, and independently checks
the result; it does not substitute a Python prediction for the native choice.
Formal results are supplied by a separately frozen execution report.

The byte load/store, signed-word, range, and magnitude helpers are copied from
[`score_q24.hepta` at f63b4feb](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f63b4feb/qualification/cell-hia-local-credit/score_q24.hepta).
Its signed half-even rounding helper is adapted to round the final accumulator
once. Products are not individually rounded. The new dot-product body and frame
semantics are specific to this package; the old score body computed a different
quantity for local learning.

## Numerical contract

Let `Q=2^24`, with signed stored integers `w_i`, `x_i`:

```
1 <= n <= 256
abs(w_i) <= 8Q; abs(x_i) <= 4Q
A = sum_i w_i*x_i                    # exact signed i64, Q48
L = round_nearest_ties_even(A/Q)      # signed Q24
choice = 1 if A > 0 else 0           # exact tie goes to class 0
```

Each product has magnitude at most `32Q^2=2^53`. Every partial sum has magnitude
at most `n*2^53 <= 2^61`, so checked signed i64 multiplication, addition, absolute
value, and final rounding fit throughout the admitted domain. Rejected inputs
are range-tested before arithmetic. The kernel scans without writes and stores
results only after every coordinate has passed validation.

The represented real logit is exactly `A/Q^2`. Rounding it for display contributes
at most `1/(2Q)` real error, but the decision uses `A` itself. Thus a positive
`A=1` yields class 1 even though the rounded Q24 logit is zero. Deciding from `L`
would discard this legitimate tiny margin.

## Borrowed byte frame

The frame is little-endian, exactly `64+16*n` bytes, at most 4,160 bytes.

| Offset | Type and meaning |
|---|---|
| 0 | Eight literal bytes `HIFQ24V1` |
| 8 | u64 version, exactly 1 |
| 16 | u64 width, 1–256 |
| 24 | u64 reserved, zero |
| 32 | Output signed i64 exact Q48 accumulator |
| 40 | Output signed i64 rounded Q24 logit |
| 48 | Output u64 binary choice |
| 56 | u64 reserved, zero |
| 64 + 16i | Input signed i64 weight followed by signed i64 feature |

Input/output locations are disjoint. The output placeholders are unrestricted.
Core returns u32 0 on success or 1 on invalid input. The borrowed-buffer wrapper
returns u64 with ABI status in the high 32 bits and Core status in the low 32.
A rejected frame must remain byte-identical. The caller owns the live exclusive
buffer throughout the call. The harness checks adjacent canaries and oversized
length rejection; it does not test arbitrary addresses or general memory safety.

## Feature quantization and decision margin

The retained parameters already define `theta_i=w_i/Q`. For an original binary64
feature interpreted exactly as a rational `x_i`, let `xhat_i=RNE(Q*x_i)/Q`.
Bias 1 is exactly representable. With `z=sum theta_i*x_i` and
`zhat=sum theta_i*xhat_i=A/Q^2`, the triangle inequality gives

```
abs(zhat-z) <= B = sum abs(theta_i)*abs(xhat_i-x_i)
B <= sum abs(theta_i)/(2Q) <= 4n/Q
```

If `abs(z)>B`, its sign is preserved. The runner computes the tighter row-specific
`B` exactly and checks this implication; an insufficient margin is reported
without claiming that the sign must change. This bound concerns feature
quantization with fixed represented parameters, not changes in training, model
family, semantic representation, or task distribution.

## Reproduce

Requires Python 3 with NumPy, Linux x86-64, GNU ld, and a clean checkout of Hepta
commit `1f42d962952a9ab76ac9d09be453d074e587b7fb`. Run commands from this directory.
All output paths below must be new. Freeze reviewed sources before formal use:

```bash
python -B qualify.py --protocol-only --output /absolute/new-freeze
```

After publishing those sources and retaining the publication identity:

```bash
python -B qualify.py \
  --frozen-manifest /absolute/new-freeze/PROTOCOL_MANIFEST.json \
  --hepta-root /absolute/Hepta-1f42d962 \
  --retained-archive /absolute/raw_head_learning_run.tar.gz \
  --output /absolute/new-formal-run
```

A separate development smoke is available with `--development-smoke`,
`--hepta-root`, and `--output`. It performs sixteen native calls on eight manual
fixtures. It does not read the 4,096 retained rows. See [PROTOCOL.md](PROTOCOL.md)
for the fixed formal corpus, expected counts, input identities, and failure rules.

The 4,096-row regression uses the previous experiment's frozen candidate and old
confirmation observations. It measures implementation preservation, not new
holdout success or additional learning. The package does not connect agentd,
adopt a parameter bundle, implement a native encoder/GRU/optimizer, prove a
selfhost compiler, measure GPU speed or energy, or establish RSI. Those claims
require their own executions and evidence.
