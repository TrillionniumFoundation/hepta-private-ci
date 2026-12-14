"""Run the frozen panels; --generate writes this new experiment's records only."""
import argparse
import collections
import datetime
import gzip
import hashlib
import json
import platform
import sqlite3
import subprocess
import tempfile
import time
from pathlib import Path

from native import HERE, Operations, build
from owner import packed
from replay import MODES, window
from test_owner import Oracle, run_tests

PANELS = ("route", "hour49", "hour97", "hour193")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_panel(data, panel, mode, operations):
    counts, trace, output = collections.Counter(), hashlib.sha256(), []
    for group, name, windows in data:
        series = collections.Counter()
        choices = []
        for generation, (n, raw, _, _) in enumerate(windows, 1):
            scope = packed([panel, group, name, generation])
            result, actions = window(operations, scope, generation, n, bytes.fromhex(raw), mode,
                                     keep_trace=True)
            series.update(result["counts"])
            choices.extend(actions[n:])
            trace.update(packed(result).encode())
        counts.update(series)
        output.append(dict(group=group, series=name, counts=dict(series), actions=bytes(choices).hex()))
    return dict(counts=dict(counts), series=output, transcript_sha256=trace.hexdigest())


def main():
    if not __debug__:
        raise SystemExit("Run without -O; assertions are part of this research verifier")
    parser = argparse.ArgumentParser()
    parser.add_argument("--generate", action="store_true")
    args = parser.parse_args()
    circuit = HERE.parents[1] / "cell-r11/circuit"
    frozen = circuit.parent / "native_stream/results.json"
    assert sha(frozen) == "83865b994dd3bdbac60de9e8cf967e902fde98146ba74b4a7bdb84c9a921dda2"
    manifest = json.loads(frozen.read_bytes())
    measurements = dict(started_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                        python=platform.python_version(), machine=platform.machine(),
                        system=platform.system(), sqlite=sqlite3.sqlite_version,
                        linker=subprocess.check_output(["ld", "--version"], text=True).splitlines()[0],
                        scope="whole panel replay: SQLite, JSON, HIA calls, scoring and final recount; no model fitting",
                        runs=[])
    result = dict(schema="hepta.cell.causal-feedback.v1", baseline_commit=
                  "3442fe7b416365b0ed565705ebe89cb3679832d3", panels={}, sources={})
    for file in ("native.py", "owner.py", "replay.py", "test_owner.py", "run.py", "PROTOCOL.md"):
        result["sources"][file] = sha(HERE / file)
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        functions = build(root)
        result["checks"] = run_tests(functions, root)
        result["native_boundary_samples"] = 8192
        result["native_manifest"] = json.loads((root / "native.json").read_bytes())
        for index, panel in enumerate(PANELS):
            path = circuit / (panel + ".json.gz")
            assert sha(path) == manifest["panels"][panel]["inputs"][path.name]
            data = json.loads(gzip.decompress(path.read_bytes()))
            outputs = {}
            for j, mode in enumerate(MODES):
                backends = ("native", "scalar") if (index + j) % 2 == 0 else ("scalar", "native")
                compared = {}
                for backend in backends:
                    operations = Operations(functions) if backend == "native" else Oracle()
                    wall, cpu = time.perf_counter(), time.process_time()
                    compared[backend] = run_panel(data, panel, mode, operations)
                    measurements["runs"].append(dict(panel=panel, mode=mode, backend=backend,
                        wall_seconds=time.perf_counter() - wall, cpu_seconds=time.process_time() - cpu,
                        operation_calls=operations.calls))
                    print(panel, mode, backend, compared[backend]["counts"], flush=True)
                assert compared["native"] == compared["scalar"], (panel, mode)
                outputs[mode] = compared["native"]
            differences = {}
            for mode in MODES[1:]:
                different = sum(sum(a != b for a, b in zip(bytes.fromhex(x["actions"]),
                    bytes.fromhex(y["actions"]), strict=True))
                    for x, y in zip(outputs["immediate"]["series"], outputs[mode]["series"], strict=True))
                differences[mode] = different
            # Detailed per-series counts and hashes remain reproducible without giant action tables.
            for item in outputs.values():
                for row in item["series"]:
                    row["actions_sha256"] = hashlib.sha256(bytes.fromhex(row.pop("actions"))).hexdigest()
            result["panels"][panel] = dict(input_sha256=sha(path), modes=outputs,
                                           decisions_changed_vs_immediate=differences)
        for file, expected in result["sources"].items():
            assert sha(HERE / file) == expected, "source changed during qualification"
        serialized = (json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
        if args.generate:
            (HERE / "results.json").write_bytes(serialized)
            (HERE / "measurements.json").write_text(json.dumps(measurements, indent=2) + "\n")
        else:
            assert serialized == (HERE / "results.json").read_bytes()
        for file in ("choose6.hepta", "credit_add.hepta", "native.json"):
            if args.generate:
                (HERE / file).write_bytes((root / file).read_bytes())
            assert (HERE / file).read_bytes() == (root / file).read_bytes()
    print("All native/scalar outputs and causal checks agree.", flush=True)


if __name__ == "__main__":
    main()
