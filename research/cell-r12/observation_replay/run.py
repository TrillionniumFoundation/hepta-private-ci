"""CPU-only qualification; default is the frozen full experiment, --sanity is small."""
import argparse
import collections
import gzip
import hashlib
import json
import platform
import sqlite3
import subprocess
import tempfile
import time
from pathlib import Path

from experiment import HERE, MODES, Operations, Scalar, build, generate, packed, replay
from checks import qualify


def main():
    if not __debug__:
        raise SystemExit("Do not use -O for this verifier")
    parser = argparse.ArgumentParser()
    parser.add_argument("--sanity", action="store_true")
    parser.add_argument("--out", default="observation-results")
    args = parser.parse_args()
    output = Path(args.out).resolve()
    output.mkdir(parents=True, exist_ok=True)
    sources = {}
    for line in (HERE / "FREEZE.sha256").read_text().splitlines():
        expected, name = line.split()
        assert hashlib.sha256((HERE / name).read_bytes()).hexdigest() == expected, name
        sources[name] = expected
    start_wall, start_cpu = time.perf_counter(), time.process_time()
    size, count = (32, 2) if args.sanity else (256, 64)
    result = dict(schema="hepta.observation-visible.v1", sanity=args.sanity, sources=sources,
                  streams=count, points_per_stream=size, modes={}, comparisons={})
    measurements = dict(python=platform.python_version(), machine=platform.machine(),
        system=platform.system(), sqlite=sqlite3.sqlite_version,
        linker=subprocess.check_output(["ld", "--version"], text=True).splitlines()[0], runs=[])
    trajectories = {}
    with tempfile.TemporaryDirectory() as temporary:
        functions = build(Path(temporary))
        result["checks"] = qualify(functions)
        result["native_boundary_samples"] = 8192
        for name in ("native.json", "choose6.hepta", "credit_add.hepta"):
            (output / name).write_bytes((Path(temporary) / name).read_bytes())
        for mode in MODES:
            backends = {}
            for backend in ("native", "scalar"):
                operations = Operations(functions) if backend == "native" else Scalar()
                wall, cpu = time.perf_counter(), time.process_time()
                counts, items, actions = collections.Counter(), [], []
                log = gzip.open(output / f"{mode}.jsonl.gz", "wt") if backend == "native" else None
                try:
                    for series in range(count):
                        emit = (lambda row: log.write(packed(row) + "\n")) if log else None
                        value, rows = replay(generate(series, size), series, mode, operations, emit)
                        counts.update(value["totals"])
                        items.append(value)
                        actions.extend(row["action"] for row in rows)
                finally:
                    if log:
                        log.close()
                backends[backend] = dict(totals=dict(counts), series=items, actions=actions)
                measurements["runs"].append(dict(mode=mode, backend=backend,
                    cpu_seconds=time.process_time()-cpu, wall_seconds=time.perf_counter()-wall,
                    operation_calls=operations.calls, includes_log_write=backend == "native"))
            assert backends["native"] == backends["scalar"], mode
            value = backends["native"]
            trajectories[mode] = value.pop("actions")
            result["modes"][mode] = value
        first = trajectories[MODES[0]]
        result["comparisons"] = {mode: sum(a != b for a, b in zip(first, actions, strict=True))
                                  for mode, actions in trajectories.items()}
    for name, expected in sources.items():
        assert hashlib.sha256((HERE / name).read_bytes()).hexdigest() == expected
    measurements.update(total_cpu_seconds=time.process_time()-start_cpu,
                        total_wall_seconds=time.perf_counter()-start_wall,
                        trace_bytes={p.name: p.stat().st_size for p in output.glob("*.jsonl.gz")})
    (output / "results.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    (output / "measurements.json").write_text(json.dumps(measurements, indent=2) + "\n")
    print(json.dumps(dict(sanity=args.sanity, verified=True, output=str(output),
        decisions_changed=result["comparisons"], cpu_seconds=measurements["total_cpu_seconds"])))


if __name__ == "__main__":
    main()
