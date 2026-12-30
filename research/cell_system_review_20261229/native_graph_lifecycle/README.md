# Fixed-gain consumer lifecycle repair

Date: 2026-12-29. Numeric evidence remains the exact retained scalar Core,
object and ELF. This change concerns the Python consumer's loader lifetime.

## Observed defect and repair

At commit `6450d24c1247c6700f459b786112974ce244162e`,
`NativeFixedGain.close()` only removed its temporary directory. A successfully
opened CDLL handle was not explicitly released. If symbol lookup failed after
loading, construction also left the handle and private snapshot without the
consumer's cleanup path.

The revised consumer records the handle immediately after loading and uses one
reentrant lock for numerical calls and close. Close clears the callable first,
moves the handle out of the instance, releases it exactly once, and removes the
snapshot in a finally block. Constructor failures and FFI exceptions take that
same close path. An in-flight native call finishes before unloading. The scalar
domain, quotient witnesses, numeric image and all original proof bytes are
unchanged.

The original wrapper is preserved in `history/initial/native_fixed_gain.py`.
Earlier local and Colab results continue to bind that original wrapper; they
are not relabelled as runs of the repaired source.

## Actual new verification

Run from the repository root:

```sh
python3 -B tools/hcsn/cell_graph_20261229/qualify_lifecycle.py \
  --output /tmp/hepta-fixed-gain-lifecycle-new
```

The output directory must be new. The qualifier runs the eight original
numerical/graph tests and five new lifecycle tests, recording full source
identities and the raw unittest transcript. It counts only successful calls
through the real public native step in the parent process.

The retained `local_run_v1` executed **13 tests, zero failures/errors/skips,
14,084 returned native calls**. The eight original invalid-domain/quotient
probes still abort in separate child processes. Those are not counted as
returned calls.

The new tests check actual `/proc/self/maps` removal after normal close and
post-load symbol failure, exactly one real unload across repeated closes,
snapshot removal on loader failure, cleanup on an FFI exception, and a real
native call that blocks close until it finishes. No numerical fallback or
replacement ELF is used. The observed test wall time was 2.608745004 seconds;
stage/CPU observations are recorded in `local_run_v1/RESULT.json`.

This repairs the specific resource lifetime defect. It adds no runtime slot
adoption, production Cell owner, independent numeric proof or RSI claim.
