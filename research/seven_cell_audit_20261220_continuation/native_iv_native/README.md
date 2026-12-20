# Native HIA IV with separate instrument and drive

`temporal_iv_w_q8.hepta` is the generated source of a new 26-byte-row,
240-byte-result profile. HIA performs both moment accumulation and the wide
solution/quantization; `native_runtime.py` supplies owned byte buffers to the
actual Linux x86_64 `f0` symbol. See `CONTRACT.md` for the equations, limits and
complete byte layout. Nothing here changes the frozen OLS estimator, the
published W=U design evidence, or the completed noise study.

## Reviewable source pieces

| Files | Responsibility |
|---|---|
| `emitter_ops.py`, `iv_entry.py` | bounded decoding, all-row validation, no-write preflight, exact moments, result layout |
| `small_limbs.py` | scalar-times-small signed folds and exact clipped ratio search |
| `wide_products.py` | streaming full products and signed combinations |
| `generate_source.py` | assembly emission with the separately pinned Function emitter |
| `source_capsule.py`, `compiler_gate.py` | external byte pins, exact source imports, actual compiler-origin audit |
| `build.py` | Core verification, native B3 compilation, link and complete build receipts |
| `native_runtime.py`, `verify_native.py` | actual ABI call and fixed independently authored oracle comparison |

The generated assembly is mechanical output and exceeds 500 lines. Each Python
module is kept below 500 lines. The build must regenerate byte-identical HIA
from the published sources before compilation. Generator helpers execute from
the already verified in-memory capsule bytes in that build path.

## Publication and commands

The owner first publishes every file in `source_capsule.SOURCES`, reads back
the actual bytes, and freezes a flat source directory. An external JSON manifest
contains a full `publication_commit` and a `files` mapping of each filename to
`{sha256, bytes}`. The manifest hash is passed from outside the frozen directory.
The independent reference package and the successful build receipt have their
own external pins. A manifest commit field alone does not prove publication:
the owner verifies that step separately.

After explicit authorization, build in a new, absent output directory:

```bash
python -B /absolute/frozen/source/build.py \
  --manifest /absolute/frozen/SOURCE_MANIFEST.json \
  --source-pin SOURCE_MANIFEST_SHA256 \
  --compiler-root /absolute/fixed-compiler-checkout \
  --bootstrap /absolute/B3.image.bin \
  --emitter /absolute/pinned-diagonal-emitter/generate_source.py \
  --output /absolute/new-build-directory
```

The compiler revision, B3 bytes, driver bytes and emitter bytes are constants
in source. The build rejects a changed compiler worktree, stale import-cache
namespace or preloaded compiler package. After both assembly and compilation,
every actual loaded compiler module is checked against its blob at that Git
revision, including late imports. Those module bytes are retained. This fixes
the incomplete pre-assembly-only source list encountered during source preparation.

The build preserves its input manifest, published-source snapshot, generated
assembly, emitter and B3 snapshots, original compiler and linker logs, object,
shared library and final `BUILD_RESULT.json`. Compiler and linker phases retain
their own intent/outcome, actual return status, wall time and parent/child CPU
time. The compiler child source is checked against the same fixed Git revision
and the actual driver receipt. A missing terminal receipt leaves execution
unknown; it is never treated as a zero-cost successful build. These phase costs
are subsets of whole-build cost and must not be added to it a second time.
The measured build/qualification windows begin after CLI and output-directory
setup; the owner's external launch receipt supplies the complete process interval.
The owner independently verifies
and pins that receipt before authorizing fixed functional calls. Qualification
uses a new output directory and the separate reference capsule:

```bash
python -B /absolute/frozen/source/verify_native.py \
  --manifest /absolute/frozen/SOURCE_MANIFEST.json --source-pin SOURCE_MANIFEST_SHA256 \
  --reference-root /absolute/reference/source \
  --reference-manifest /absolute/reference/SOURCE_MANIFEST.json \
  --reference-pin REFERENCE_MANIFEST_SHA256 \
  --build /absolute/successful-build-directory \
  --build-result-pin BUILD_RESULT_SHA256 \
  --output /absolute/new-qualification-directory
```

Do not substitute the old 80-byte OLS library or a 22-byte-row prototype. The
external build/source pins and `libtemporal_iv_w_q8.so` identity bind this ABI.
The runtime API is `NativeInstrumentalVariables(library, sha256, trace_path)`
then `.call(source_bytes, workspace_bytes, output_bytes, label=...)`. It returns
the actual status, raw before/after records and a decoded candidate on status
240. Host decoding is not an independent numerical oracle.

`NATIVE_TRACE.jsonl` records the full three buffer payloads and all adjacent
canary bytes before and after each call. The checker records original fixed
observations, independent expected output, decisions, row/call accounting,
native-only time, whole-process time and source/build postchecks. Failures are
retained in their original output directory. No overwrite or outcome-based
choice of alternative fixtures is permitted.

The transport distinguishes call intent, attempted call, observed return,
returned status and validated ABI outcome. Python/FFI exceptions retain the
measured call interval and raw completion when the process remains alive.
Hard process loss can leave only an intent; its actual outcome remains unknown.
HOLD and rejected frames contribute zero candidate-fold rows. Completed valid
input rows and candidate-fold rows are separately counted. A rejected frame
may have validated a prefix, whose precise work is not exposed by the ABI; its
measured call time remains in the total. The call interval includes ctypes
transport and immediate return bookkeeping; it is not a pure CPU-cycle counter.

At source preparation time, no IV native build or functional call has occurred.
Static Core acceptance is distinct from a successful native build, and a build
is distinct from passing the fixed qualification. Completed evidence belongs
in a separately named result directory with explicit pins; it must not be
inferred from the existence of these source files.
