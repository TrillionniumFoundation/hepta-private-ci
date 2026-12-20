# Column-scaled affine export: actual result and reproduction

The five frozen source/protocol files remain byte-identical. Their pre-execution
wording records the original freeze; the completed evidence is `RESULT_V1.jsonl`.
The 12 JSONL records retain every original result value, including all 40 rejections.

## Recorded first execution

- Original result SHA-256: `03d5e6e9ab55f5b49e979ca9c4ed3d7d3b99afd371a29ac548e0759b167ca7c0`.
- Freeze SHA-256: `b10ec13dfac073748fe8c79bf25c056c434ca619c66111130d6d86630a1b29b4`.
- UTC interval: 2026-12-20 08:12:22.570914 to 08:12:26.934309.
- PASS: 10 cases, 2,140 rows, 2,140 calls per dot/clip/logits phase: 6,420 calls.
- All 40 rejection cases made zero native calls; all frozen identities were unchanged.
- Wall 4.363437537 s; process CPU 4.289660042 s. These are qualification timings.
- Python 3.12.16, NumPy 2.3.5, Linux x86-64/glibc 2.41; all three thread limits were 1.
- No training, confirmation labels, new native build, identity artifact construction,
  production manifest, owner/issuer change or production owner clip execution.

## Scope and tradeoffs

This is direct-head, exact-rational binary64 interpretation on a declared coordinate
box. It requires column L1 at most 4 and chooses an exact dyadic scale; unsupported
inputs or coefficients are rejected. The column reference can lie within [-1,1]
while quantization crosses a clip boundary: the mirror fixture observed one positive
and one negative crossing. The proof uses hard-tanh's Lipschitz property.
The original 11x2 post-warmup head and its 2,093 fixed points match the identity study.
Both outputs have bound 61793404108039/72057594037927936 and observed rational maximum
34288433544455/72057594037927936. Identity used 38448290481745/72057594037927936 and
28533358478929/72057594037927936 respectively. The smaller column artifact and work
therefore come with larger error here: 336 to 84 bytes, 143 to 26 dense terms per row,
while the original head needs 22. These counts exclude bias, adapter/export and I/O;
they are not wall-time, energy or total-workflow claims. The n=1,b=32 case instead
costs 1,056 column terms versus 33 identity terms and 32 source terms. No selector exists.
All cases total 147,276 column versus 128,310 source dense terms. Maximum supported
shape 512x32 produced 34,968 artifact bytes; this does not relax the L1 restriction.
BLAS error is an observation, not a universal machine bound. The unbounded original
task distribution is not covered. Disk load/rederivation occurred in the same process;
expected identity and production custody/admission remain separate requirements.

## Reconstruct the original result exactly

```python
import hashlib, json
from pathlib import Path
r = [json.loads(line) for line in Path("RESULT_V1.jsonl").read_text().splitlines()]
extra = {"record", "original_result_sha256", "cases_count", "input_rows", "total_native_calls", "rejections_count"}
d = {k: v for k, v in r[0].items() if k not in extra}
d["cases"] = [{k: v for k, v in x.items() if k != "record"} for x in r[1:-1]]
d["rejections"] = r[-1]["cases"]
raw = (json.dumps(d, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
assert hashlib.sha256(raw).hexdigest() == r[0]["original_result_sha256"]
```

## Optional functional replay from the full evidence materials

Retain the original rows, model/manifest files, logs, root review/readback receipts,
freeze, four immutable inputs, four identity dependency files, pinned repository
dependencies and the three exact native libraries/sources. Verify their manifest
sizes and SHA values first. Set the following variables to their absolute directories;
`output_dir` must be fresh and outside all immutable source/input/dependency paths.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python3 "$source_dir/check.py" \
  --repository "$repository_dir" --inputs "$inputs_dir" --identity-source "$identity_dir" \
  --native-sources "$native_sources_dir" --libraries "$libraries_dir" \
  --freeze "$freeze_file" --output "$output_dir"
```

The frozen checker applies 120 CPU seconds, 768 MiB address-space and no-core limits.
No replay was run for publication or result compaction. Keep any new failure output.
