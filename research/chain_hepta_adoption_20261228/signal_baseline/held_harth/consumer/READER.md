# Standalone consumer for f144-dsads-f0-v1

Build in this directory using a C++20 compiler on a little-endian host.

```sh
g++ -std=c++20 -O3 -ffp-contract=off -fno-fast-math -Wall -Wextra -Werror reader.cc -o reader
OPENBLAS_NUM_THREADS=1 python3 -IB smoke.py
```

The test uses NumPy and 133 synthetic windows. It checks float32 normalized
bytes, scores and classifications for the direct and radix-five transforms.

Pass either direct or radix, the 22,184-byte model and a local file of
1 to 2,280 preselected float32 windows (125 rows by 9 columns, row major).
The caller binds input and model to an approved receipt before invoking the
consumer. Signal selection precedes the consumer. The program normalizes,
extracts 144 features and evaluates the same folded affine readout for both
profiles. Output is binary stdout, all N by 19 float64 scores then N by
125 by 9 normalized float32 samples. Retain these data only in the authorized
local process. Standard error reports one elapsed nanosecond count for
root generation through scoring. Process start, I/O and final decisions
require a separate parent clock. The consumer has no labels or release
authority. See ../export/EXPORT.md for the original experiment protocol.
