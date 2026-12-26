# Base 170 numerical diagnostic: independent pre-execution review

Reviewer: `repo_audit`. The frozen source, protocol, stage archive and prior
header receipt were read. AST inspection and archive byte comparisons were
performed; the checkpoint was not opened or scanned, and no model, forward,
GPU or scientific program was executed by this review.

**Conclusion: no static blocker identified for the single authorized run.**

| Item | Bytes | SHA-256 |
| --- | ---: | --- |
| SOURCE.py | 12910 | b10e817d89f4af7c5aa1ae0ced6cd3cae9867a31d1945b1618a336e5bc7b56a2 |
| PROTOCOL.json | 2271 | 18ee5cc59a4aed381e0d32e6e08acbd50307142d8ada3a1d23b703c162d65f5f |
| STAGE.zip | 6471 | 35f23b48af3db69606aa9170e7a34301faeb9188ff0bb66f98f9ce6442e60a18 |

The contract is 169 F16 tensors containing 321,908,995 elements and one F32
`temperature` tensor of shape `[3]`, for 170 tensors and 321,908,998 elements.
At the fixed total extent 643,835,514 bytes, this implies a 17,504-byte JSON
header after its eight-byte length word. The implementation checks all
descriptors, contiguous offsets, exact dtype cardinalities and total extent
before reading any tensor payload.

## Numerical method

For binary16 exponent `e` and fraction `f`, the integer representing the value
in units of `2^-24` is `f` for subnormal/zero words, or `(1024+f)<<(e-1)` for
normal finite words, with the sign applied afterward. Exponent 31 is
classified separately as infinity or NaN. The proposed preflight compares
all 65,536 word decodes with the standard `struct` decoder and qualifies the
histogram operation before opening the model.

The histogram uses signed 64-bit counts; even the full 321,908,998-element
checkpoint fits safely within that count range. Weighted sums and sums of
squares explicitly convert each count to Python integers before multiplying,
so their accumulation is exact. Finite means, mean squares and variance use
`Fraction`; min/max and smallest nonzero magnitude are exact. RMS, standard
deviation and displayed ratios are descriptive F64 values, not new exact
certificates. Positive and negative zero are retained as distinct counts.
The three F32 values are exactly representable in Python's binary64 values
and are converted to exact fractions only after finite classification.

The finite count plus NaN and both infinity counts must partition every
tensor. Nonfinite values are reported, not silently treated as finite or
included in moments. An all-nonfinite tensor has explicit empty statistics.

## I/O and resource boundaries

The model is opened with `O_RDONLY|O_NOFOLLOW|O_NOATIME`. No permission-changing
fallback is present. One sequential stream updates both the whole-file SHA
and per-tensor SHA while gathering statistics; there is no second base hash
pass or whole-model copy. The one-megabyte chunks are even-sized under this
fixed protocol and the 12-byte temperature tensor is read in one chunk.

Descriptor and path identities must agree before/after, including inode,
size, owner, mode and modification/change times. The final whole SHA must
equal the already recorded checkpoint identity; a source mismatch fails the
audit rather than receiving the completed-source-bound status.

The source sets single-thread library environment variables, binds one CPU
from the inherited allowed affinity, and sets CPU, wall and output-size
limits. **The 256 MiB memory limit is supplied by the external durable H
process configuration**, not a Python address-space limit. The run receipt
must verify that external setting, the actual interpreter/NumPy version and
peak RSS. Only NumPy is imported; Torch presence is checked and rejected.

Normal Python failures preserve a failed RESULT; hard resource termination
can prevent that finally block. In either case the durable job/source/logs
must remain and no fresh-key retry is authorized. A missing RESULT after a
hard kill cannot be called a completed diagnostic.

## Required post-run checks

Check the retained job terminal, frozen source/protocol identities, one-pass
whole SHA/extent, all 170 descriptor totals and 169/1 dtype partition, finite
partitions and exact rational arithmetic, three F32 words, retained header
and selected tensor hashes from prior evidence, resource receipts and zero
model/GPU/gradient/write counters. These checks use saved result bytes only;
the reviewer must not rescan the checkpoint.

The diagnostic can establish finite numerical health and descriptive scale
statistics. It cannot locate semantic circuits, diagnose endpoint NDU loss,
prove generalization or demonstrate quality improvement.
