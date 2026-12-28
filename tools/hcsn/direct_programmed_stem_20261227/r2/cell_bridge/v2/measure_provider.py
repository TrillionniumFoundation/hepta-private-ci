"""Measure the actual local provider process without changing its semantic result.

Peak RSS is the Linux process high-water mark. Traced heap is Python's measured
tracemalloc peak and is explicitly not a claim to count every native allocation.
These observations belong to this execution and must be persisted for readback.
"""

import contextlib
import importlib
import io
import json
import resource
import sys
import time
import tracemalloc


def main():
    tracemalloc.start()
    started = time.perf_counter_ns()
    captured = io.StringIO()
    with contextlib.redirect_stdout(captured):
        provider = importlib.import_module(
            "tools.hcsn.direct_programmed_stem_20261227.r2.provider")
        code = provider.main()
    elapsed_micros = max(1, (time.perf_counter_ns() - started) // 1000)
    _, traced_peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    raw = captured.getvalue()
    if len(raw.encode()) > 48 * 1024:
        raise ValueError("provider output exceeds measurement wrapper bound")
    result = json.loads(raw)
    if code:
        print(raw, end="")
        return code
    if sys.platform != "linux":
        raise ValueError("RSS unit qualification is Linux-specific")
    result["_measurement"] = {
        "schema": "hcsn.local-provider-observation.v1",
        "latency_micros": elapsed_micros,
        "observed_memory_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
        "python_traced_heap_peak_bytes": traced_peak,
        "native_allocation_coverage_complete": False,
    }
    print(json.dumps(result, sort_keys=True, separators=(",", ":")), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
