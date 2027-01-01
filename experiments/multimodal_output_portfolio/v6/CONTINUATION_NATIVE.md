# V6 native continuation fixture

This is the numerical Rust adapter from `878806c25d90`, with the retained
two-row engineering fixture from `943aa1c69dbf`. It evaluates the four
standardized linear continuation heads, with the STOP value fixed at zero.
It is not a model runtime, an authorization check, or a new efficacy result.

Run from this directory with Rust 1.96 and Python 3. No model installation,
network access, or archived executable is needed.

```sh
fixture=$(mktemp -d)
rustc --edition=2024 continuation_native.rs -o "$fixture/continuation-native"
python3 - "$fixture/continuation-native" <<'PY'
import json
import math
from pathlib import Path
import sys

from continuation_differential import compare_native

root = Path("continuation_evidence/20261104/fixture")
head = json.loads((root / "continuation.json").read_text())
features = [row["features"] for row in json.loads((root / "paired_records.json").read_text())]
expected = []
for row in features:
    z = [(x - mean) / scale for x, mean, scale in zip(row, head["mean"], head["scale"], strict=True)]
    expected.append([math.fsum(w[j] * x for w, x in zip(head["weight"][:-1], z, strict=True))
                     + head["weight"][-1][j] for j in range(4)])
print(compare_native(sys.argv[1], head, features, expected))
PY
```

The expected request SHA-256 is
`a3fe7240066cda2c262d30f5ebd932a79a2cccc29ff81525ecd157e45e551c1c`.
The command compares against scalar Python arithmetic, not a new Torch run.
