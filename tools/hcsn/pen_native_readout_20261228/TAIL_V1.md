# Optional Pen score calibration v1

This small Rust module is an independent research receiver component. It has
no dependencies, I/O, training, rollout or model conversion. It operates on ten
finite native binary32 logits from a single Pen phase prediction. It returns
a separate array of ten binary64 scores. Keep the raw prediction for diagnostics,
including its class and spike count. Do not feed the output back as new logits.

## Exactly 40 bytes of optional metadata

| Offset | Length | Value |
| --- | ---: | --- |
| 0 | 4 | ASCII `HTC1` |
| 4 | 1 | 10 classes |
| 5 | 1 | 3rd largest, counting multiplicities |
| 6 | 1 | 1 logit unit as the penalty cap |
| 7 | 1 | Type code 1 for binary32 input and binary64 output |
| 8 | 32 | SHA-256 of the full native model, decoded into bytes in digest order |

Bytes 0 through 7 are constants, encoded in hex as `485443310a030101`.
No padding, extensions or other parameter combinations are defined in v1.
The original 10,664-byte model is unchanged. The descriptor is separate.
A descriptor and its target model together occupy 10,704 bytes before framing.
Deploying the component itself, metadata framing, permission records, storage
and transport carry separate costs. The model identifier alone confers no
permissions and says nothing about the revision, task, score quality or origin.

## Host contract

First acquire an allowed immutable version and an independently trusted
expected digest. Load those same bytes with the existing model loader that
verifies the digest. Bind the optional policy using the verified length and
digest. Keep the resulting policy and reader together for the entire request.
On version change, reload and rebind as a pair. Preserve old pairs while old
readers are in use. Cache keys for derived results should cover the actual
revision, raw model identity and full policy identity. Do not use policy bytes
as the source of the expected digest. A caller receiving an error cannot
report a calibrated result. Whether a raw result is separately allowed is a
host decision.

```rust,ignore
let policy = TailV1::bind(policy_bytes, loaded_bytes.len(), verified_sha256)?;
let calibrated = policy.apply(prediction.logits)?;
```

The module does not inspect reader internals, calculate a model digest, infer
which reader produced a row, or install hooks in any application. The host
must pair each row with the correct bound instance and apply exactly once.
Changing a policy does not mutate the model. A policy is an optional
postprocessing artifact that requires its own explicit status.

## Arithmetic

Widen all ten finite native scores to binary64 before any subtraction. Let
`c` be the third largest score with duplicate values counted. For each class
compute `score - clamp(c - score, 0, 1)` in that order. Leave the class order
unchanged. The maximum and every tie for the maximum remain unchanged.
No known label is an input. No parameters are learned.

The ten results take 80 bytes if serialized as ten consecutive little-endian
binary64 words. Their native inputs take 40 bytes. This code performs the
operation locally, without needing to send scores anywhere. Narrowing can
lose information even when a particular observed dataset happens to allow it.
The tests include such a counterexample. Preserve standard IEEE arithmetic
with nearest-even rounding and gradual underflow. Avoid fast-math modes.

## Synthetic checks

Run in a temporary copy of these files with Rust 2024 edition support.

```sh
rustc --edition=2024 --test tail_v1.rs -o tail-tests
./tail-tests
```

The tests use only synthetic inputs and include exhaustive comparison of
all 59,049 ordered ten-component rows on a three-level alphabet. They check
the version, binding, precision, ties and finite input semantics. They do
not verify production deployment, authorization or predictive benefit.
