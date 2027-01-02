"""Fresh-process weight-only replay; accepts no source rules or task oracle."""
import argparse
from dataclasses import asdict
import gzip
import hashlib
import json
from pathlib import Path
import sys
import time

from .numeric import Weights, forward


def _save(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def consume(request_path, output):
    request_path, output = Path(request_path).resolve(), Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    calls = dict(numeric_attempted=0, numeric_completed=0,
                 native_attempted=0, native_completed=0)
    started = time.perf_counter()
    native, rows, source_hashes = [], 0, {}
    receipt = dict(status="started", calls=calls)
    try:
        raw = request_path.read_bytes()
        if len(raw) > 2_000_000:
            raise ValueError("cold request byte limit")
        request = json.loads(raw)
        keys = {"schema", "artifacts", "sequences", "native_builds", "runtime_sources"}
        if set(request) != keys or request["schema"] != "hepta.program-cell.cold-request.v1":
            raise ValueError("cold request schema")
        receipt["request_sha256"] = hashlib.sha256(raw).hexdigest()
        artifacts, sequences, directories = (request[key] for key in
                                             ("artifacts", "sequences", "native_builds"))
        if not 1 <= len(artifacts) <= 16 or not 1 <= len(sequences) <= 1024:
            raise ValueError("cold request dimensions")
        if len(directories) != len(artifacts) or sum(map(len, sequences)) > 100_000:
            raise ValueError("cold request lengths")
        use_native = any(directory is not None for directory in directories)
        if use_native and any(type(directory) is not str or not directory for directory in directories):
            raise ValueError("native directories must cover every artifact; no mixed fallback")
        runtime_names = {"numeric.py", "cold_consumer.py"}
        if use_native:
            runtime_names.add("object_tasks/hia_integer.py")
        if type(request["runtime_sources"]) is not dict or set(request["runtime_sources"]) != runtime_names:
            raise ValueError("exact runtime source allowlist required")
        source_hashes = {name: hashlib.sha256((Path(__file__).parent / name).read_bytes()).hexdigest()
                         for name in sorted(runtime_names)}
        receipt["runtime_sources"] = source_hashes
        if source_hashes != request["runtime_sources"]:
            raise ValueError("runtime source identity mismatch")
        weights, identities = [], []
        for artifact, directory in zip(artifacts, directories):
            if set(artifact) != {"file", "sha256"} or Path(artifact["file"]).name != artifact["file"]:
                raise ValueError("invalid numeric artifact name")
            data = (request_path.parent / artifact["file"]).read_bytes()
            actual = hashlib.sha256(data).hexdigest()
            if actual != artifact["sha256"]:
                raise ValueError("numeric artifact byte identity mismatch")
            value = Weights.from_bytes(data)
            if value.identity != actual:
                raise ValueError("canonical numeric artifact required")
            weights.append(value)
            identities.append(actual)
            if directory is None:
                native.append(None)
            else:
                from .object_tasks.hia_integer import NativeIntegerCell
                native.append(NativeIntegerCell(Path(directory)))
        receipt["artifact_sha256"] = identities
        with gzip.open(output / "TRAJECTORIES.jsonl.gz", "xt", encoding="utf-8") as stream:
            for sequence_index, events in enumerate(sequences):
                if not isinstance(events, list) or not events:
                    raise ValueError("nonempty event sequence required")
                for artifact_index, (value, cell) in enumerate(zip(weights, native)):
                    state = native_state = value.initial_state
                    for index, event in enumerate(events):
                        before = state
                        calls["numeric_attempted"] += 1
                        actual = forward(value, state, event)
                        calls["numeric_completed"] += 1
                        state = actual.state
                        result = None
                        if cell is not None:
                            calls["native_attempted"] += 1
                            result = cell.forward(value, native_state, event)
                            calls["native_completed"] += 1
                            native_state = result.state
                        row = dict(sequence_index=sequence_index, artifact_index=artifact_index,
                            index=index, event=event, state_before=before, actual=asdict(actual),
                            native=None if result is None else asdict(result))
                        stream.write(json.dumps(row, separators=(",", ":")) + "\n")
                        rows += 1
                    stream.flush()
        receipt["runtime_sources_after"] = {
            name: hashlib.sha256((Path(__file__).parent / name).read_bytes()).hexdigest()
            for name in sorted(runtime_names)}
        if receipt["runtime_sources_after"] != source_hashes:
            raise ValueError("runtime source changed during replay")
        receipt["status"] = "passed"
    except BaseException as error:
        receipt.update(status="failed", error_type=type(error).__name__, message=str(error))
        raise
    finally:
        receipt.update(rows=rows, wall_seconds=time.perf_counter() - started,
            native_ffi_attempts=[None if cell is None else cell.calls for cell in native],
            imported_task_modules=sorted(name for name in sys.modules if name.startswith(
                "tools.hcsn.program_cell_20261231.") and name.rsplit(".", 1)[-1] in
                {"compiler", "repair", "scenarios", "symbolic_reference", "qualify", "evaluation"}))
        _save(output / "RECEIPT.json", receipt)
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--request", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = consume(args.request, args.output)
    print(json.dumps({key: result[key] for key in ("status", "rows", "calls", "wall_seconds")}))
